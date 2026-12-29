import datetime
import uuid
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func, and_
from sqlalchemy.ext.asyncio import AsyncSession

from sqlalchemy import delete
from app.models.wishlist import Wishlist
from app.models.trek_embedding import TrekEmbedding
from app.db.session import get_db
from app.models.trek import Trek
from app.models.trek_batch import TrekBatch
from app.models.review import Review
from app.models.booking import Booking
from app.services import booking_service
from app.schemas.booking import BookingOut
from app.schemas.trek import (
    TrekCreate, TrekUpdate, AdminTrek, BatchCreate, BatchUpdate, BatchOut,
)
from app.api.v1.endpoints.auth import require_admin
from app.models.user import User
from app.schemas.booking import AdminBookingOut, EXPIRABLE_PAYMENTS
from app.models.planned_trek import PlannedTrek
from app.core.booking_rules import next_start_date
from app.models.itinerary_stop import ItineraryStop
from app.schemas.planned_trek import AdminPlannedTrekOut
from app.core.cache import cache_delete

router = APIRouter(dependencies=[Depends(require_admin)])


@router.get("/treks", response_model=list[AdminTrek])
async def admin_list_treks(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Trek))
    return result.scalars().all()

@router.get("/treks/{trek_id}/batches", response_model=list[BatchOut])
async def admin_list_batches(trek_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(TrekBatch).where(TrekBatch.trek_id == trek_id).order_by(TrekBatch.start_date)
    )
    return result.scalars().all()


@router.post("/treks", response_model=AdminTrek, status_code=201)
async def create_trek(data: TrekCreate, db: AsyncSession = Depends(get_db)):
    trek = Trek(**data.model_dump())
    db.add(trek)
    await db.commit()
    await db.refresh(trek)
    return trek


@router.put("/treks/{trek_id}", response_model=AdminTrek)
async def update_trek(trek_id: uuid.UUID, data: TrekUpdate, db: AsyncSession = Depends(get_db)):
    trek = await db.get(Trek, trek_id, with_for_update=True)
    if not trek:
        raise HTTPException(404, "Trek not found")
    for field, value in data.model_dump(exclude_unset=True).items():
        if value is None and field not in {"season", "altitude", "tags"}:
            raise HTTPException(422, "Required field is missing")
        setattr(trek, field, value)
    trek.embedding_status = "pending"
    trek.embedding_claim = None
    await db.commit()
    await cache_delete(f"trek:metadata:{trek_id}")
    await db.refresh(trek)
    return trek


@router.delete("/treks/{trek_id}", status_code=204)
async def delete_trek(trek_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    trek = await db.get(Trek, trek_id, with_for_update=True)
    if not trek:
        raise HTTPException(404, "Trek not found")
    batch_count = await db.scalar(select(func.count()).select_from(TrekBatch).where(TrekBatch.trek_id == trek_id))
    if batch_count:
        raise HTTPException(400, "Delete this trek's batches first")
    for model in (Wishlist, Review):
        if await db.scalar(select(model.id).where(model.trek_id == trek_id).limit(1)):
            raise HTTPException(409, "This trek has community activity and cannot be deleted")
    await db.execute(delete(TrekEmbedding).where(TrekEmbedding.trek_id == trek_id))
    await db.delete(trek)
    await db.commit()
    await cache_delete(f"trek:metadata:{trek_id}")


@router.post("/treks/{trek_id}/batches", response_model=BatchOut, status_code=201)
async def create_batch(trek_id: uuid.UUID, data: BatchCreate, db: AsyncSession = Depends(get_db)):
    if not await db.get(Trek, trek_id):
        raise HTTPException(404, "Trek not found")
    if data.end_date < data.start_date:
        raise HTTPException(400, "end_date cannot be before start_date")
    batch = TrekBatch(
        trek_id=trek_id,
        start_date=data.start_date,
        end_date=data.end_date,
        price=data.price,
        seats_total=data.seats_total,
        seats_available=data.seats_total,
        guide_name=data.guide_name,
    )
    db.add(batch)
    await db.commit()
    await db.refresh(batch)
    return batch


@router.put("/batches/{batch_id}", response_model=BatchOut)
async def update_batch(batch_id: uuid.UUID, data: BatchUpdate, db: AsyncSession = Depends(get_db)):
    # Recompute from the current row after concurrent sales or cancellations.
    batch = await db.get(TrekBatch, batch_id, with_for_update=True, populate_existing=True)
    if not batch:
        raise HTTPException(404, "Batch not found")

    changes = data.model_dump(exclude_unset=True)
    if any(value is None and field != "guide_name" for field, value in changes.items()):
        raise HTTPException(422, "Only the guide name can be cleared")
    if any(field in changes and changes[field] != getattr(batch, field)
           for field in ("start_date", "end_date")):
        if await db.scalar(select(Booking.id).where(Booking.batch_id == batch_id).limit(1)):
            raise HTTPException(409, "This batch has booking history. Create a separate departure for new dates.")
    if "price" in changes:
        batch.approved_free = False
    if "seats_total" in changes:
        new_available = batch.seats_available + (changes["seats_total"] - batch.seats_total)
        if new_available < 0:
            raise HTTPException(400, "Cannot reduce seats below the number already booked")
        batch.seats_available = new_available
    for field, value in changes.items():
        setattr(batch, field, value)

    if batch.end_date < batch.start_date:
        raise HTTPException(400, "end_date cannot be before start_date")
    await db.commit()
    await db.refresh(batch)
    return batch


@router.delete("/batches/{batch_id}", status_code=204)
async def delete_batch(batch_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    batch = await db.get(TrekBatch, batch_id, with_for_update=True)
    if not batch:
        raise HTTPException(404, "Batch not found")
    booking_count = await db.scalar(select(func.count()).select_from(Booking).where(Booking.batch_id == batch_id))
    if booking_count:
        raise HTTPException(400, "This batch has bookings and cannot be deleted")
    await db.delete(batch)
    await db.commit()


@router.get("/bookings", response_model=list[AdminBookingOut])
async def admin_list_bookings(
    status: Literal["pending", "expired", "booked", "cancelled"] | None = None,
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=101),
    db: AsyncSession = Depends(get_db),
):
    expired = and_(Booking.status == "pending", Booking.payment_status.in_(EXPIRABLE_PAYMENTS),
                   Booking.checkout_expires_at.is_not(None),
                   Booking.checkout_expires_at <= datetime.datetime.utcnow())
    query = (
        select(Booking, User, TrekBatch, Trek, expired.label("expired"))
        .join(User, Booking.user_id == User.id)
        .join(TrekBatch, Booking.batch_id == TrekBatch.id)
        .join(Trek, TrekBatch.trek_id == Trek.id)
        .order_by(Booking.created_at.desc(), Booking.id).offset(offset).limit(limit)
    )
    if status == "expired":
        query = query.where(expired)
    elif status == "pending":
        query = query.where(Booking.status == "pending", ~expired)
    elif status:
        query = query.where(Booking.status == status)

    result = await db.execute(query)
    return [
        AdminBookingOut(
            id=b.id,
            user_name=u.name,
            user_email=u.email,
            trek_name=t.name,
            start_date=batch.start_date,
            end_date=batch.end_date,
            participant_count=b.participant_count,
            status="expired" if is_expired else b.status,
            payment_status=b.payment_status,
            amount_paid=float(b.amount_paid),
            refund_amount=float(b.refund_amount),
            created_at=b.created_at,
        )
        for b, u, batch, t, is_expired in result.all()
    ]

@router.post("/bookings/{booking_id}/retry-refund", response_model=BookingOut)
async def retry_refund(booking_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    return await booking_service.retry_failed_refund(db, booking_id)


@router.delete("/reviews/{review_id}", status_code=204)
async def admin_delete_review(
    review_id: uuid.UUID,
    _: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    review = await db.get(Review, review_id)
    if review is None:
        raise HTTPException(status_code=404, detail="Review not found")
    await db.delete(review)
    await db.commit()


@router.get("/planned-treks", response_model=list[AdminPlannedTrekOut])
async def admin_list_planned_treks(db: AsyncSession = Depends(get_db)):
    """Expose only material used to decide publication, never private group records."""
    result = await db.execute(
        select(PlannedTrek.id, PlannedTrek.name, PlannedTrek.region, PlannedTrek.difficulty,
               PlannedTrek.description, PlannedTrek.planned_start_date, PlannedTrek.planned_end_date,
               PlannedTrek.expected_cost, PlannedTrek.participant_count,
               func.count(ItineraryStop.id).label("stop_count"))
        .outerjoin(ItineraryStop, ItineraryStop.planned_trek_id == PlannedTrek.id)
        .where(PlannedTrek.status == "submitted")
        .group_by(PlannedTrek.id)
        .order_by(PlannedTrek.id)
    )
    return result.mappings().all()


@router.post("/planned-treks/{planned_trek_id}/approve", status_code=201)
async def admin_approve_planned_trek(
    planned_trek_id: uuid.UUID,
    approve_free: bool = False,
    db: AsyncSession = Depends(get_db),
):
    pt = await db.get(PlannedTrek, planned_trek_id, with_for_update=True)
    if pt is None:
        raise HTTPException(404, "Planned trek not found")
    if pt.status != "submitted":
        raise HTTPException(400, "Only submitted planned treks can be approved")
    if pt.planned_start_date < next_start_date():
        raise HTTPException(400, "Departure has passed. Reject this plan and request new dates.")

    free = pt.expected_cost == 0
    if free != approve_free or (not free and pt.expected_cost < 1):
        raise HTTPException(400, "Confirm a zero-cost request explicitly or set a price of at least ₹1")
    if free and await db.scalar(select(User.role).where(User.id == pt.user_id)) != "user":
        raise HTTPException(400, "Only community user requests can be approved as free")

    # Create the official Trek
    new_trek = Trek(
        source_planned_trek_id=pt.id,
        name=pt.name,
        description=pt.description,
        difficulty=pt.difficulty,
        altitude=None,
        duration_days=(pt.planned_end_date - pt.planned_start_date).days + 1,
        season=None,
        region=pt.region,
        tags=None,
    )
    db.add(new_trek)
    await db.flush()

    # Create the batch using planned trek's cost and participant count
    new_batch = TrekBatch(
        trek_id=new_trek.id,
        start_date=pt.planned_start_date,
        end_date=pt.planned_end_date,
        price=pt.expected_cost,
        approved_free=free,
        seats_total=pt.participant_count,
        seats_available=pt.participant_count,
        guide_name=None,
    )
    db.add(new_batch)

    pt.status = "approved"
    await db.commit()
    await db.refresh(new_trek)
    return {"detail": "Approved", "trek_id": str(new_trek.id), "batch_id": str(new_batch.id)}


@router.post("/planned-treks/{planned_trek_id}/reject", status_code=200)
async def admin_reject_planned_trek(
    planned_trek_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
):
    pt = await db.get(PlannedTrek, planned_trek_id, with_for_update=True)
    if pt is None:
        raise HTTPException(404, "Planned trek not found")
    if pt.status != "submitted":
        raise HTTPException(400, "Only submitted planned treks can be rejected")
    pt.status = "rejected"
    await db.commit()
    return {"detail": "Rejected"}
