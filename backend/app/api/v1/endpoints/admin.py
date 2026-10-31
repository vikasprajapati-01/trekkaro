import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.trek import Trek
from app.models.trek_batch import TrekBatch
from app.models.review import Review
from app.models.booking import Booking
from app.schemas.trek import (
    TrekCreate, TrekUpdate, TrekOut, BatchCreate, BatchUpdate, BatchOut,
)
from app.api.v1.endpoints.auth import require_admin
from app.models.user import User
from app.schemas.booking import AdminBookingOut

router = APIRouter(dependencies=[Depends(require_admin)])


@router.get("/treks", response_model=list[TrekOut])
async def admin_list_treks(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Trek))
    return result.scalars().all()

@router.get("/treks/{trek_id}/batches", response_model=list[BatchOut])
async def admin_list_batches(trek_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(TrekBatch).where(TrekBatch.trek_id == trek_id).order_by(TrekBatch.start_date)
    )
    return result.scalars().all()


@router.post("/treks", response_model=TrekOut, status_code=201)
async def create_trek(data: TrekCreate, db: AsyncSession = Depends(get_db)):
    trek = Trek(**data.model_dump())
    db.add(trek)
    await db.commit()
    await db.refresh(trek)
    return trek


@router.put("/treks/{trek_id}", response_model=TrekOut)
async def update_trek(trek_id: uuid.UUID, data: TrekUpdate, db: AsyncSession = Depends(get_db)):
    trek = await db.get(Trek, trek_id)
    if not trek:
        raise HTTPException(404, "Trek not found")
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(trek, field, value)
    await db.commit()
    await db.refresh(trek)
    return trek


@router.delete("/treks/{trek_id}", status_code=204)
async def delete_trek(trek_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    trek = await db.get(Trek, trek_id)
    if not trek:
        raise HTTPException(404, "Trek not found")
    batch_count = await db.scalar(select(func.count()).select_from(TrekBatch).where(TrekBatch.trek_id == trek_id))
    if batch_count:
        raise HTTPException(400, "Delete this trek's batches first")
    await db.delete(trek)
    await db.commit()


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
    batch = await db.get(TrekBatch, batch_id)
    if not batch:
        raise HTTPException(404, "Batch not found")

    changes = data.model_dump(exclude_unset=True)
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
    batch = await db.get(TrekBatch, batch_id)
    if not batch:
        raise HTTPException(404, "Batch not found")
    booking_count = await db.scalar(select(func.count()).select_from(Booking).where(Booking.batch_id == batch_id))
    if booking_count:
        raise HTTPException(400, "This batch has bookings and cannot be deleted")
    await db.delete(batch)
    await db.commit()


@router.get("/bookings", response_model=list[AdminBookingOut])
async def admin_list_bookings(status: str | None = None, db: AsyncSession = Depends(get_db)):
    query = (
        select(Booking, User, TrekBatch, Trek)
        .join(User, Booking.user_id == User.id)
        .join(TrekBatch, Booking.batch_id == TrekBatch.id)
        .join(Trek, TrekBatch.trek_id == Trek.id)
        .order_by(Booking.created_at.desc())
    )
    # abandoned checkouts (pending) are hidden unless you ask for them
    query = query.where(Booking.status == status) if status else query.where(Booking.status != "pending")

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
            status=b.status,
            payment_status=b.payment_status,
            amount_paid=float(b.amount_paid),
            refund_amount=float(b.refund_amount),
            created_at=b.created_at,
        )
        for b, u, batch, t in result.all()
    ]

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