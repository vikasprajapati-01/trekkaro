"""Verified Razorpay snapshots share the browser's locked booking transition."""
import json

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.session import get_db
from app.models.booking import Booking, PaymentEvent
from app.services import booking_service, razorpay_service

router = APIRouter()
PAYMENTS = {"payment.captured", "payment.failed", "order.paid"}
REFUNDS = {"refund.created", "refund.processed", "refund.failed"}


@router.post("/razorpay")
async def receive_event(request: Request, db: AsyncSession = Depends(get_db)):
    if not settings.razorpay_webhook_secret:
        raise HTTPException(503, "Webhook is not configured")
    raw = await request.body()
    signature = request.headers.get("X-Razorpay-Signature", "")
    if not razorpay_service.verify_webhook(raw, signature):
        raise HTTPException(400, "Invalid event signature")
    event_id = request.headers.get("X-Razorpay-Event-Id", "")
    if not 1 <= len(event_id) <= 128:
        raise HTTPException(400, "Missing or invalid event identifier")
    try:
        event = json.loads(raw)
        kind = event["event"]
        if kind not in PAYMENTS | REFUNDS:
            return {"status": "ignored"}
        name = "payment" if kind in PAYMENTS else "refund"
        entity = event["payload"][name]["entity"]
        if not isinstance(entity["id"], str) or not entity["id"]:
            raise ValueError
        if kind in PAYMENTS:
            match = Booking.razorpay_order_id == entity["order_id"]
            reference = entity["order_id"]
        else:
            match = Booking.razorpay_payment_id == entity["payment_id"]
            reference = entity["payment_id"]
        if not isinstance(reference, str) or not reference:
            raise ValueError
        timestamp = event["created_at"]
        if not isinstance(timestamp, int) or timestamp <= 0:
            raise ValueError
    except (KeyError, TypeError, ValueError):
        raise HTTPException(400, "Malformed provider event")

    booking = await db.scalar(select(Booking).where(match).with_for_update())
    if not booking:
        # A delivery can race the order write. Allow the provider to retry.
        raise HTTPException(503, "Booking not available for reconciliation")
    inserted = await db.scalar(
        insert(PaymentEvent)
        .values(event_id=event_id, kind=kind, booking_id=booking.id)
        .on_conflict_do_nothing()
        .returning(PaymentEvent.event_id)
    )
    if not inserted:
        return {"status": "duplicate"}
    if kind in PAYMENTS:
        await booking_service.apply_payment(db, booking.id, entity, captured_at=timestamp)
    else:
        if not booking_service.record_refund(booking, entity):
            raise HTTPException(409, "Refund needs reconciliation")
        await db.commit()
    return {"status": "accepted"}
