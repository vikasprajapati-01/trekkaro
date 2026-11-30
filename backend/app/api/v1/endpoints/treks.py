import uuid
import datetime
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, exists, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.trek import Trek
from app.models.trek_batch import TrekBatch
from app.models.booking import Booking
from app.models.wishlist import Wishlist
from app.models.review import Review
from app.models.user import User
from app.schemas.trek import TrekOut, TrekDetailOut, BatchOut
from app.api.v1.endpoints.auth import get_current_user
from app.ml.recommender.engine import rank_treks

router = APIRouter()


@router.get("/", response_model=list[TrekOut])
async def list_treks(db: AsyncSession = Depends(get_db)):
    today = datetime.date.today()
    has_upcoming_batch = exists().where(TrekBatch.trek_id == Trek.id, TrekBatch.end_date >= today)
    result = await db.execute(select(Trek).where(has_upcoming_batch))
    return result.scalars().all()

@router.get("/recommended", response_model=list[TrekOut])
async def get_recommendations(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    # 1. All treks
    all_treks_result = await db.execute(select(Trek))
    all_treks = all_treks_result.scalars().all()

    # 2. Booking count per trek (cold-start popularity fallback)
    booking_counts_result = await db.execute(
        select(TrekBatch.trek_id, func.count(Booking.id).label("cnt"))
        .join(Booking, Booking.batch_id == TrekBatch.id)
        .where(Booking.status == "booked")
        .group_by(TrekBatch.trek_id)
    )
    booking_counts: dict[uuid.UUID, int] = {
        row.trek_id: row.cnt for row in booking_counts_result
    }

    # 3. User history
    booked_result = await db.execute(
        select(TrekBatch.trek_id)
        .join(Booking, Booking.batch_id == TrekBatch.id)
        .where(Booking.user_id == user.id, Booking.status == "booked")
    )
    booked_ids = set(booked_result.scalars().all())

    wishlisted_result = await db.execute(
        select(Wishlist.trek_id).where(Wishlist.user_id == user.id)
    )
    wishlisted_ids = set(wishlisted_result.scalars().all())

    reviewed_result = await db.execute(
        select(Review.trek_id).where(Review.user_id == user.id)
    )
    reviewed_ids = set(reviewed_result.scalars().all())

    # 4. Build candidates and rank
    candidates = [
        {
            "id": t.id,
            "difficulty": t.difficulty,
            "season": t.season,
            "region": t.region,
            "altitude": t.altitude,
            "duration_days": t.duration_days,
            "booking_count": booking_counts.get(t.id, 0),
            "_orm": t,
        }
        for t in all_treks
    ]

    ranked = rank_treks(candidates, booked_ids, wishlisted_ids, reviewed_ids)
    return [TrekOut.model_validate(r["_orm"]) for r in ranked]


@router.get("/{trek_id}", response_model=TrekDetailOut)
async def get_trek(trek_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    trek = await db.get(Trek, trek_id)
    if trek is None:
        raise HTTPException(status_code=404, detail="Trek not found")

    today = datetime.date.today()
    result = await db.execute(
        select(TrekBatch)
        .where(TrekBatch.trek_id == trek_id, TrekBatch.end_date >= today)
        .order_by(TrekBatch.start_date)
    )
    batches = [BatchOut.model_validate(b) for b in result.scalars().all()]
    return TrekDetailOut(**TrekOut.model_validate(trek).model_dump(), batches=batches)