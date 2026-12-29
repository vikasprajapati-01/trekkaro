"""Serialize inventory changes and keep provider I/O outside row locks."""
import datetime
import logging
import uuid
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.booking_rules import departure_datetime, now_ist, refund_quote
from app.models.booking import Booking
from app.core.observability import event
from app.models.trek_batch import TrekBatch
from app.services import razorpay_service as gateway

logger = logging.getLogger(__name__)
REFUND_PENDING = {"refund_requested", "refund_submitting", "refund_unknown", "refund_processing"}
REFUND_FINAL = {"refunded", "partially_refunded"}


async def lock_booking(db: AsyncSession, booking_id: uuid.UUID, owner: uuid.UUID | None = None) -> Booking:
    query = select(Booking).where(Booking.id == booking_id)
    if owner is not None:
        query = query.where(Booking.user_id == owner)
    row = await db.scalar(query.with_for_update().execution_options(populate_existing=True))
    if row is None:
        raise HTTPException(404, "Booking not found")
    return row


def request_refund(booking: Booking, amount: Decimal) -> None:
    if not booking.razorpay_payment_id or not 0 < amount <= booking.amount_paid:
        raise HTTPException(409, "Payment needs review before refund")
    booking.status = "cancelled"
    booking.cancelled_at = datetime.datetime.utcnow()
    booking.refund_amount = amount
    booking.refund_receipt = uuid.uuid4().hex
    booking.payment_status = "refund_requested"


def record_refund(booking: Booking, refund: dict) -> bool:
    if (
        not booking.refund_receipt
        or refund.get("receipt") != booking.refund_receipt
        or refund.get("payment_id") != booking.razorpay_payment_id
        or refund.get("amount") != gateway.to_paise(booking.refund_amount)
        or refund.get("currency") != "INR"
        or not refund.get("id")
        or booking.razorpay_refund_id not in (None, refund["id"])
    ):
        return False
    if booking.payment_status in REFUND_FINAL:
        return True
    booking.razorpay_refund_id = refund["id"]
    status = refund.get("status")
    if status == "processed":
        full = booking.refund_amount == booking.amount_paid
        booking.payment_status = "refunded" if full else "partially_refunded"
    elif status == "failed":
        booking.payment_status = "refund_failed"
    elif booking.payment_status != "refund_failed":
        booking.payment_status = "refund_processing"
    return True


async def submit_refund(db: AsyncSession, booking_id: uuid.UUID) -> Booking:
    booking = await lock_booking(db, booking_id)
    event("refund_submission", state=booking.payment_status)
    if booking.payment_status != "refund_requested":
        await db.commit()
        return booking
    # Commit a claim before sending money. A crash after this point must be
    # reconciled by receipt, never blindly retried.
    booking.payment_status = "refund_submitting"
    receipt = booking.refund_receipt
    await db.commit()
    try:
        result = await gateway.refund_payment(booking.razorpay_payment_id, booking.refund_amount, receipt)
    except Exception:
        logger.warning("Refund outcome unknown for booking %s", booking_id)
        result = None

    booking = await lock_booking(db, booking_id)
    if booking.refund_receipt == receipt and booking.payment_status == "refund_submitting":
        if not isinstance(result, dict) or not record_refund(booking, result):
            booking.payment_status = "refund_unknown"
    await db.commit()
    return booking


async def cancel(db: AsyncSession, booking_id: uuid.UUID, owner: uuid.UUID,
                 expected_refund_percent: int | None = None) -> Booking:
    booking = await lock_booking(db, booking_id, owner)
    if booking.status == "cancelled":
        await db.commit()
        return booking
    if booking.status != "booked" or booking.payment_status not in {"paid", "free"}:
        raise HTTPException(409, "Booking cannot be cancelled")
    batch = await db.get(TrekBatch, booking.batch_id, with_for_update=True, populate_existing=True)
    quote = refund_quote(booking.amount_paid, batch.start_date)
    if quote is None:
        raise HTTPException(400, "This trek has already departed")
    if (booking.payment_status == "paid" and expected_refund_percent is not None
            and quote[1] != expected_refund_percent):
        raise HTTPException(409, "Refund changed. Reload to review the new amount before cancelling.")
    if batch.seats_available + booking.participant_count > batch.seats_total:
        raise HTTPException(409, "Inventory requires review")
    batch.seats_available += booking.participant_count
    if booking.payment_status == "free":
        booking.status = "cancelled"
        booking.cancelled_at = datetime.datetime.utcnow()
        await db.commit()
        return booking
    request_refund(booking, quote[0])
    await db.commit()
    return await submit_refund(db, booking_id)


async def apply_payment(
    db: AsyncSession, booking_id: uuid.UUID, payment: dict, *, captured_at: int | None = None,
) -> Booking:
    """Apply a provider-verified snapshot. The caller authenticates its source."""
    booking = await lock_booking(db, booking_id)
    payment_id = payment.get("id")
    if not payment_id or not booking.razorpay_order_id or payment.get("order_id") != booking.razorpay_order_id:
        raise HTTPException(400, "Payment order mismatch")
    if booking.razorpay_payment_id:
        if booking.razorpay_payment_id != payment_id and payment.get("status") == "captured":
            raise HTTPException(409, "Another payment was recorded for this booking")
        if (booking.payment_status != "capture_time_unknown" or captured_at is None
                or payment.get("status") != "captured" or payment.get("id") != booking.razorpay_payment_id):
            await db.commit()
            return booking
    if booking.status != "pending":
        raise HTTPException(409, "Booking is no longer pending")
    if payment.get("status") != "captured" or payment.get("captured") is not True:
        if payment.get("status") == "failed":
            booking.payment_status = "payment_failed"
        await db.commit()
        return booking
    amount = payment.get("amount")
    if (
        type(amount) is not int or not 0 < amount <= 9_999_999_999
        or payment.get("currency") != "INR"
        or payment.get("amount_refunded", 0) != 0
    ):
        booking.payment_status = "reconciliation_required"
        await db.commit()
        return booking

    booking.razorpay_payment_id = payment_id
    booking.amount_paid = Decimal(amount) / 100
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(409, "Payment already recorded")
    batch = await db.get(TrekBatch, booking.batch_id, with_for_update=True, populate_existing=True)
    expired = False
    if booking.checkout_expires_at:
        deadline = booking.checkout_expires_at.replace(tzinfo=datetime.timezone.utc).timestamp()
        if captured_at is not None:
            expired = captured_at >= deadline
        elif datetime.datetime.utcnow() >= booking.checkout_expires_at:
            # A fetch only tells us when the payment was created. If it started
            # on time, wait for the signed capture event before deciding.
            if (payment.get("created_at", 0) < deadline
                    and departure_datetime(batch.start_date) > now_ist()
                    and booking.amount_paid == booking.total_amount):
                booking.payment_status = "capture_time_unknown"
                await db.commit()
                return booking
            expired = True
    if departure_datetime(batch.start_date) <= now_ist() or expired or booking.amount_paid != booking.total_amount:
        request_refund(booking, booking.amount_paid)
    else:
        seats = await db.execute(
            update(TrekBatch)
            .where(TrekBatch.id == batch.id, TrekBatch.seats_available >= booking.participant_count)
            .values(seats_available=TrekBatch.seats_available - booking.participant_count)
        )
        if seats.rowcount:
            booking.status = "booked"
            booking.payment_status = "paid"
        else:
            request_refund(booking, booking.total_amount)
    await db.commit()
    if booking.payment_status == "refund_requested":
        return await submit_refund(db, booking_id)
    return booking


async def reconcile(db: AsyncSession, booking: Booking) -> Booking:
    event("payment_check", state=booking.payment_status)
    if booking.payment_status == "refund_requested":
        return await submit_refund(db, booking.id)
    if booking.payment_status in REFUND_PENDING | {"refund_failed"} and booking.refund_receipt:
        try:
            refunds = await gateway.payment_refunds(booking.razorpay_payment_id)
        except Exception:
            raise HTTPException(503, "Unable to check refund status. Please try again.")
        current = await lock_booking(db, booking.id)
        for refund in refunds:
            if record_refund(current, refund):
                break
        await db.commit()
        return current
    if booking.status == "pending" and booking.razorpay_order_id and not booking.razorpay_payment_id:
        try:
            payments = await gateway.order_payments(booking.razorpay_order_id)
        except Exception:
            raise HTTPException(503, "Unable to check payment status. Please try again.")
        captures = [p for p in payments if p.get("status") == "captured"]
        if len(captures) == 1:
            return await apply_payment(db, booking.id, captures[0])
        if len(captures) > 1:
            raise HTTPException(409, "Multiple payments need review")
        if payments and all(p.get("status") == "failed" for p in payments):
            return await apply_payment(db, booking.id, payments[0])
    return booking


async def retry_failed_refund(db: AsyncSession, booking_id: uuid.UUID) -> Booking:
    # Recheck the previous receipt outside the lock before issuing a new one.
    booking = await db.get(Booking, booking_id)
    if not booking:
        raise HTTPException(404, "Booking not found")
    receipt = booking.refund_receipt
    if booking.payment_status != "refund_failed" or not receipt or not booking.razorpay_refund_id:
        raise HTTPException(409, "Only a confirmed failed refund can be retried")
    try:
        refunds = await gateway.payment_refunds(booking.razorpay_payment_id)
    except Exception:
        raise HTTPException(503, "Cannot verify previous refund")
    current = await lock_booking(db, booking_id)
    if current.refund_receipt != receipt or current.payment_status != "refund_failed":
        raise HTTPException(409, "Refund status changed")
    previous = next((row for row in refunds if row.get("id") == current.razorpay_refund_id), None)
    if not previous or previous.get("status") != "failed" or not record_refund(current, previous):
        raise HTTPException(409, "Previous failure not confirmed")
    if any(row.get("status") != "failed" for row in refunds):
        raise HTTPException(409, "Another refund requires review")
    current.razorpay_refund_id = None
    current.refund_receipt = uuid.uuid4().hex
    current.payment_status = "refund_requested"
    await db.commit()
    return await submit_refund(db, booking_id)
