import uuid
import hashlib
import datetime
from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.booking_rules import departure_datetime, now_ist, refund_quote
from app.db.session import get_db
from app.models.booking import Booking
from app.models.participant import Participant
from app.models.trek import Trek
from app.models.trek_batch import TrekBatch
from app.models.user import User
from app.schemas.booking import (
    BookingCreate, OrderOut, FreeBookingOut, PaymentVerifyIn, BookingOut, BookingDetailOut,
)
from app.services import booking_service, razorpay_service
from app.api.v1.endpoints.auth import get_current_user

router = APIRouter()


def _detail(booking: Booking, batch: TrekBatch, trek: Trek, participants=None) -> BookingDetailOut:
    quote = refund_quote(booking.amount_paid, batch.start_date) if booking.status == "booked" else None
    return BookingDetailOut(
        **BookingOut.model_validate(booking).model_dump(),
        trek_id=trek.id,
        trek_name=trek.name,
        start_date=batch.start_date,
        end_date=batch.end_date,
        guide_name=batch.guide_name,
        participants=participants or [],
        can_cancel=quote is not None,
        cancel_refund_amount=float(quote[0]) if quote else None,
        cancel_refund_percent=quote[1] if quote else None,
    )


async def _load_detail(booking: Booking, db: AsyncSession) -> BookingDetailOut:
    batch = await db.get(TrekBatch, booking.batch_id)
    trek = await db.get(Trek, batch.trek_id)
    names = await db.execute(select(Participant.name).where(Participant.booking_id == booking.id))
    return _detail(booking, batch, trek, list(names.scalars().all()))


def checkout_order(booking: Booking, digest: str) -> OrderOut | FreeBookingOut:
    if booking.checkout_digest != digest:
        raise HTTPException(409, "Checkout key was used with different details")
    if booking.payment_status == "free" and booking.status == "booked":
        return FreeBookingOut(booking_id=booking.id)
    if booking.checkout_expires_at and booking.checkout_expires_at <= datetime.datetime.utcnow():
        raise HTTPException(409, "Checkout expired")
    if booking.status != "pending" or not booking.razorpay_order_id or booking.payment_status != "unpaid":
        raise HTTPException(409, "Check the existing booking before starting another payment")
    return OrderOut(
        booking_id=booking.id, razorpay_order_id=booking.razorpay_order_id,
        razorpay_key_id=settings.razorpay_key_id, amount=float(booking.total_amount),
        amount_paise=razorpay_service.to_paise(booking.total_amount),
    )


@router.post("/", response_model=OrderOut | FreeBookingOut, status_code=201)
async def create_booking(
    data: BookingCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    batch = await db.get(TrekBatch, data.batch_id, with_for_update=True, populate_existing=True)
    if not batch:
        raise HTTPException(404, "Batch not found")
    if departure_datetime(batch.start_date) <= now_ist():
        raise HTTPException(400, "This batch has already departed")
    if len(data.participant_names) > data.participant_count:
        raise HTTPException(400, "More names than participants")

    # Preserve digests for clients retrying orders created before quote validation.
    omitted = {field for field in ("expected_total_paise", "expected_start_date", "expected_end_date")
               if getattr(data, field) is None}
    digest = hashlib.sha256(data.model_dump_json(exclude=omitted).encode()).hexdigest()
    lookup = select(Booking).where(Booking.user_id == user.id, Booking.checkout_key == data.checkout_key)
    if data.checkout_key:
        existing = await db.scalar(lookup)
        if existing:
            return checkout_order(existing, digest)

    # quick check only; the real, race-proof check happens after payment
    if data.participant_count > batch.seats_available:
        left = batch.seats_available
        raise HTTPException(400, f"Only {left} seats left" if left else "This batch is sold out")

    total = Decimal(batch.price) * data.participant_count
    free = batch.approved_free and batch.price == 0
    if batch.price < 1 and not free:
        raise HTTPException(400, "This batch has no price set")
    if total > Decimal("99999999.99"):
        raise HTTPException(400, "Booking amount exceeds the supported maximum")
    if ((data.expected_total_paise is not None and data.expected_total_paise != int(total * 100))
            or (data.expected_start_date and data.expected_start_date != batch.start_date)
            or (data.expected_end_date and data.expected_end_date != batch.end_date)):
        raise HTTPException(409, "Price or dates changed. Reload to review the new details before booking.")

    booking = Booking(
        user_id=user.id,
        checkout_key=data.checkout_key,
        checkout_digest=digest,
        batch_id=batch.id,
        participant_count=data.participant_count,
        status="booked" if free else "pending",
        checkout_expires_at=None if free else (
            datetime.datetime.utcnow() + datetime.timedelta(minutes=settings.checkout_minutes)
        ),
        total_amount=total,
        amount_paid=0,
        payment_status="free" if free else "order_creating",
    )
    db.add(booking)
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        existing = await db.scalar(lookup) if data.checkout_key else None
        if existing:
            return checkout_order(existing, digest)
        raise

    for i in range(data.participant_count):
        name = data.participant_names[i] if i < len(data.participant_names) else None
        db.add(Participant(booking_id=booking.id, name=name or None))

    if free:
        batch.seats_available -= data.participant_count
        await db.commit()
        return FreeBookingOut(booking_id=booking.id)
    await db.commit()
    try:
        order = await razorpay_service.create_order(total, str(booking.id))
    except Exception:
        booking.payment_status = "order_unknown"
        await db.commit()
        raise HTTPException(502, "Order status unknown. Check your dashboard before retrying.")
    if (not order.get("id") or order.get("amount") != razorpay_service.to_paise(total)
            or order.get("currency") != "INR"):
        booking.payment_status = "reconciliation_required"
        await db.commit()
        raise HTTPException(502, "Payment order needs review")

    booking.razorpay_order_id = order["id"]
    booking.payment_status = "unpaid"
    await db.commit()
    return checkout_order(booking, digest)


@router.post("/{booking_id}/verify-payment", response_model=BookingOut)
async def verify_payment(
    booking_id: uuid.UUID,
    data: PaymentVerifyIn,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    booking = await db.scalar(select(Booking).where(Booking.id == booking_id, Booking.user_id == user.id))
    if not booking:
        raise HTTPException(404, "Booking not found")
    if data.razorpay_order_id != booking.razorpay_order_id or not razorpay_service.verify_signature(
        booking.razorpay_order_id, data.razorpay_payment_id, data.razorpay_signature
    ):
        raise HTTPException(400, "Payment verification failed")
    if booking.razorpay_payment_id == data.razorpay_payment_id:
        return booking
    try:
        payment = await razorpay_service.fetch_payment(data.razorpay_payment_id)
    except Exception:
        raise HTTPException(503, "Payment status unavailable. Check your booking before retrying.")
    if payment.get("id") != data.razorpay_payment_id:
        raise HTTPException(400, "Payment identifier mismatch")
    return await booking_service.apply_payment(db, booking_id, payment)


@router.get("/", response_model=list[BookingDetailOut])
async def my_bookings(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Booking, TrekBatch, Trek)
        .join(TrekBatch, Booking.batch_id == TrekBatch.id)
        .join(Trek, TrekBatch.trek_id == Trek.id)
        .where(Booking.user_id == user.id)
        .order_by(Booking.created_at.desc())
    )
    return [_detail(b, batch, trek) for b, batch, trek in result.all()]


@router.get("/{booking_id}", response_model=BookingDetailOut)
async def get_booking(
    booking_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Booking).where(Booking.id == booking_id, Booking.user_id == user.id)
    )
    booking = result.scalar_one_or_none()
    if not booking:
        raise HTTPException(404, "Booking not found")
    return await _load_detail(booking, db)


@router.post("/{booking_id}/cancel", response_model=BookingDetailOut)
async def cancel_booking(
    booking_id: uuid.UUID,
    expected_refund_percent: int | None = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    booking = await booking_service.cancel(db, booking_id, user.id, expected_refund_percent)
    return await _load_detail(booking, db)


@router.post("/{booking_id}/reconcile", response_model=BookingDetailOut)
async def reconcile_booking(
    booking_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    booking = await db.get(Booking, booking_id)
    if not booking or (booking.user_id != user.id and user.role != "admin"):
        raise HTTPException(404, "Booking not found")
    return await _load_detail(await booking_service.reconcile(db, booking), db)
