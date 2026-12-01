import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

import asyncio
from app.models.trek_embedding import TrekEmbedding
from app.ml.rag.embedder import embed_text, build_trek_content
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
from app.models.planned_trek import PlannedTrek
from app.models.itinerary_stop import ItineraryStop
from app.models.planned_trek_participant import PlannedTrekParticipant
from app.schemas.planned_trek import AdminPlannedTrekOut, StopOut
from app.core.cache import cache_delete, cache_delete_pattern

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
    content = build_trek_content(trek)
    embedding = await asyncio.to_thread(embed_text, content)
    db.add(TrekEmbedding(trek_id=trek.id, content=content, embedding=embedding))
    await db.commit()
    await cache_delete_pattern("treks:*")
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
    content = build_trek_content(trek)
    embedding = await asyncio.to_thread(embed_text, content)
    existing_emb = await db.execute(
        select(TrekEmbedding).where(TrekEmbedding.trek_id == trek.id)
    )
    row = existing_emb.scalar_one_or_none()
    if row:
        row.content = content
        row.embedding = embedding
    else:
        db.add(TrekEmbedding(trek_id=trek.id, content=content, embedding=embedding))
    await db.commit()
    await cache_delete(f"trek:{trek_id}")
    await cache_delete_pattern("treks:*") 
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
    await cache_delete(f"trek:{trek_id}")
    await cache_delete_pattern("treks:*")  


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


@router.get("/planned-treks", response_model=list[AdminPlannedTrekOut])
async def admin_list_planned_treks(db: AsyncSession = Depends(get_db)):
    """List all submitted planned treks waiting for review."""
    result = await db.execute(
        select(PlannedTrek)
        .where(PlannedTrek.status == "submitted")
        .order_by(PlannedTrek.id)
    )
    treks = result.scalars().all()
    out = []
    for pt in treks:
        stops_res = await db.execute(
            select(ItineraryStop).where(ItineraryStop.planned_trek_id == pt.id).order_by(ItineraryStop.order)
        )
        parts_res = await db.execute(
            select(PlannedTrekParticipant).where(PlannedTrekParticipant.planned_trek_id == pt.id)
        )
        out.append(AdminPlannedTrekOut(
            **{c.name: getattr(pt, c.name) for c in pt.__table__.columns},
            stops=[StopOut.model_validate(s) for s in stops_res.scalars().all()],
            participant_names=[p.name for p in parts_res.scalars().all()],
        ))
    return out


@router.post("/planned-treks/{planned_trek_id}/approve", status_code=201)
async def admin_approve_planned_trek(
    planned_trek_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
):
    pt = await db.get(PlannedTrek, planned_trek_id)
    if pt is None:
        raise HTTPException(404, "Planned trek not found")
    if pt.status != "submitted":
        raise HTTPException(400, "Only submitted planned treks can be approved")

    # Create the official Trek
    new_trek = Trek(
        source_planned_trek_id=pt.id,
        name=pt.name,
        description=pt.description,
        difficulty=pt.difficulty,
        altitude=0,            # planned treks don't have altitude; admin can edit later
        duration_days=(pt.planned_end_date - pt.planned_start_date).days or 1,
        season="",             # admin can edit later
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
    pt = await db.get(PlannedTrek, planned_trek_id)
    if pt is None:
        raise HTTPException(404, "Planned trek not found")
    if pt.status != "submitted":
        raise HTTPException(400, "Only submitted planned treks can be rejected")
    pt.status = "rejected"
    await db.commit()
    return {"detail": "Rejected"}