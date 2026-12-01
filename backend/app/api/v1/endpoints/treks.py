import uuid
import json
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
from app.core.cache import cache_get, cache_set

router = APIRouter()

TREKS_LIST_KEY = "treks:list"
TREK_DETAIL_KEY = "trek:{trek_id}"


@router.get("/", response_model=list[TrekOut])
async def list_treks(db: AsyncSession = Depends(get_db)):
    cached = await cache_get(TREKS_LIST_KEY)
    if cached is not None:
        return cached

    today = datetime.date.today()
    has_upcoming_batch = exists().where(TrekBatch.trek_id == Trek.id, TrekBatch.end_date >= today)
    result = await db.execute(select(Trek).where(has_upcoming_batch))
    treks = result.scalars().all()
    data = [TrekOut.model_validate(t).model_dump(mode="json") for t in treks]
    await cache_set(TREKS_LIST_KEY, data, ttl_seconds=300)   # 5 min
    return treks


@router.get("/recommended", response_model=list[TrekOut])
async def get_recommendations(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    all_treks_result = await db.execute(select(Trek))
    all_treks = all_treks_result.scalars().all()

    booking_counts_result = await db.execute(
        select(TrekBatch.trek_id, func.count(Booking.id).label("cnt"))
        .join(Booking, Booking.batch_id == TrekBatch.id)
        .where(Booking.status == "booked")
        .group_by(TrekBatch.trek_id)
    )
    booking_counts: dict[uuid.UUID, int] = {
        row.trek_id: row.cnt for row in booking_counts_result
    }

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
    cache_key = TREK_DETAIL_KEY.format(trek_id=trek_id)
    cached = await cache_get(cache_key)
    if cached is not None:
        return cached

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
    detail = TrekDetailOut(**TrekOut.model_validate(trek).model_dump(), batches=batches)
    await cache_set(cache_key, detail.model_dump(mode="json"), ttl_seconds=600)  # 10 min
    return detail