import uuid
import datetime
from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.booking_rules import departure_datetime, now_ist
from app.db.session import get_db
from app.models.booking import Booking
from app.models.participant import Participant
from app.models.trek import Trek
from app.models.trek_batch import TrekBatch
from app.models.user import User
from app.schemas.booking import (
    BookingCreate, OrderOut, PaymentVerifyIn, BookingOut, BookingDetailOut,
)
from app.services import razorpay_service
from app.api.v1.endpoints.auth import get_current_user

router = APIRouter()


@router.post("/", response_model=OrderOut, status_code=201)
async def create_booking(
    data: BookingCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    batch = await db.get(TrekBatch, data.batch_id)
    if not batch:
        raise HTTPException(404, "Batch not found")
    if departure_datetime(batch.start_date) <= now_ist():
        raise HTTPException(400, "This batch has already departed")
    if len(data.participant_names) > data.participant_count:
        raise HTTPException(400, "More names than participants")

    # quick check only; the real, race-proof check happens after payment
    if data.participant_count > batch.seats_available:
        left = batch.seats_available
        raise HTTPException(400, f"Only {left} seats left" if left else "This batch is sold out")

    total = Decimal(batch.price) * data.participant_count
    if total < 1:
        raise HTTPException(400, "This batch has no price set")

    booking = Booking(
        user_id=user.id,
        batch_id=batch.id,
        participant_count=data.participant_count,
        status="pending",
        total_amount=total,
        amount_paid=0,
        payment_status="unpaid",
    )
    db.add(booking)
    await db.flush()  # assigns booking.id without committing yet

    for i in range(data.participant_count):
        name = data.participant_names[i] if i < len(data.participant_names) else None
        db.add(Participant(booking_id=booking.id, name=name or None))

    try:
        order = await razorpay_service.create_order(total, str(booking.id))
    except Exception:
        raise HTTPException(502, "Payment provider unavailable, please try again")

    booking.razorpay_order_id = order["id"]
    await db.commit()

    return OrderOut(
        booking_id=booking.id,
        razorpay_order_id=order["id"],
        razorpay_key_id=settings.razorpay_key_id,
        amount=float(total),
        amount_paise=order["amount"],
    )


@router.post("/{booking_id}/verify-payment", response_model=BookingOut)
async def verify_payment(
    booking_id: uuid.UUID,
    data: PaymentVerifyIn,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    # FOR UPDATE locks this row, so two simultaneous verify calls can't both take seats
    result = await db.execute(
        select(Booking)
        .where(Booking.id == booking_id, Booking.user_id == user.id)
        .with_for_update()
    )
    booking = result.scalar_one_or_none()
    if not booking:
        raise HTTPException(404, "Booking not found")

    if booking.status == "booked":
        return booking  # already confirmed (double submit / page refresh)
    if booking.status != "pending":
        raise HTTPException(400, f"Booking is {booking.status}")

    if (
        data.razorpay_order_id != booking.razorpay_order_id
        or not razorpay_service.verify_signature(
            data.razorpay_order_id, data.razorpay_payment_id, data.razorpay_signature
        )
    ):
        raise HTTPException(400, "Payment verification failed")

    # Atomic seat deduction: UPDATE ... WHERE seats_available >= :count
    seat_update = await db.execute(
        update(TrekBatch)
        .where(
            TrekBatch.id == booking.batch_id,
            TrekBatch.seats_available >= booking.participant_count,
        )
        .values(seats_available=TrekBatch.seats_available - booking.participant_count)
    )

    if seat_update.rowcount == 0:
        # Someone else took the last seats while this user was paying: refund automatically
        booking.razorpay_payment_id = data.razorpay_payment_id
        booking.amount_paid = booking.total_amount
        booking.status = "cancelled"
        booking.cancelled_at = datetime.datetime.utcnow()
        try:
            await razorpay_service.refund_payment(data.razorpay_payment_id, booking.total_amount)
            booking.payment_status = "refunded"
            booking.refund_amount = booking.total_amount
            message = "Seats sold out while you were paying. Your payment has been refunded."
        except Exception:
            booking.payment_status = "refund_failed"
            message = "Seats sold out while you were paying, and the automatic refund failed. Please contact support."
        await db.commit()
        raise HTTPException(409, message)

    booking.status = "booked"
    booking.payment_status = "paid"
    booking.amount_paid = booking.total_amount
    booking.razorpay_payment_id = data.razorpay_payment_id
    await db.commit()
    await db.refresh(booking)
    return booking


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

    batch = await db.get(TrekBatch, booking.batch_id)
    trek = await db.get(Trek, batch.trek_id)
    names = await db.execute(select(Participant.name).where(Participant.booking_id == booking.id))

    return BookingDetailOut(
        **BookingOut.model_validate(booking).model_dump(),
        trek_id=trek.id,
        trek_name=trek.name,
        start_date=batch.start_date,
        end_date=batch.end_date,
        guide_name=batch.guide_name,
        participants=list(names.scalars().all()),
    )