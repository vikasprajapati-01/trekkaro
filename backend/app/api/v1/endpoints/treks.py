import uuid
from typing import Literal
from app.core.booking_rules import next_start_date
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import select, exists, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.trek import Trek
from app.models.trek_batch import TrekBatch
from app.models.booking import Booking
from app.models.wishlist import Wishlist
from app.models.review import Review
from app.models.user import User
from app.schemas.trek import TrekOut, TrekDetailOut, BatchOut, CatalogueTrek
from app.api.v1.endpoints.auth import get_current_user
from app.ml.recommender.ranking import recommend
from app.schemas.trek import Recommendation
from app.core.cache import cache_get, cache_set

router = APIRouter()

def upcoming_batches():
    return (TrekBatch.trek_id == Trek.id) & (TrekBatch.start_date >= next_start_date())


def bookable_batches():
    return (
        upcoming_batches() & (TrekBatch.seats_available > 0)
        & ((TrekBatch.price >= 1) | TrekBatch.approved_free)
    )


@router.get("/", response_model=list[CatalogueTrek])
async def list_treks(
    response: Response,
    q: str = Query("", max_length=100),
    region: str = Query("", max_length=80),
    difficulty: str = Query("", max_length=40),
    min_price: float | None = Query(None, ge=0),
    max_price: float | None = Query(None, ge=0),
    max_days: int | None = Query(None, ge=1),
    available: bool = False,
    sort: Literal["name", "duration", "price", "departure"] = "name",
    offset: int = Query(0, ge=0),
    limit: int = Query(24, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    if min_price is not None and max_price is not None and min_price > max_price:
        raise HTTPException(422, "Minimum price exceeds maximum price")
    batches = bookable_batches() if available else upcoming_batches() & ((TrekBatch.price >= 1) | TrekBatch.approved_free)
    if min_price is not None:
        batches &= TrekBatch.price >= min_price
    if max_price is not None:
        batches &= TrekBatch.price <= max_price
    # Keep sold-out treks discoverable, but advertise open dates and prices when possible.
    def minimum_open(column):
        return func.coalesce(func.min(column).filter(TrekBatch.seats_available > 0), func.min(column))

    next_departure = minimum_open(TrekBatch.start_date)
    from_price = minimum_open(TrekBatch.price)
    query = select(
        Trek, next_departure, from_price, func.sum(TrekBatch.seats_available)
    ).join(TrekBatch, batches).group_by(Trek.id)
    if q.strip():
        query = query.where(Trek.name.icontains(q.strip(), autoescape=True)
                            | Trek.region.icontains(q.strip(), autoescape=True))
    if region.strip():
        query = query.where(Trek.region.icontains(region.strip(), autoescape=True))
    if difficulty:
        query = query.where(func.lower(Trek.difficulty) == difficulty.lower())
    if max_days is not None:
        query = query.where(Trek.duration_days <= max_days)
    order = {"name": Trek.name, "duration": Trek.duration_days,
             "price": from_price, "departure": next_departure}
    response.headers["X-Total-Count"] = str(await db.scalar(select(func.count()).select_from(query.subquery())))
    page = query.order_by(order[sort], Trek.id).offset(offset).limit(limit)
    return [
        CatalogueTrek(**TrekOut.model_validate(trek).model_dump(), next_departure=start,
                      from_price=price, available_seats=seats)
        for trek, start, price, seats in (await db.execute(page)).all()
    ]


@router.get("/recommended", response_model=list[Recommendation])
async def get_recommendations(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    eligible = set(await db.scalars(select(Trek.id).where(exists().where(bookable_batches()))))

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
        select(Review.trek_id, Review.rating).where(Review.user_id == user.id)
    )
    ratings = dict(reviewed_result.all())

    history = booked_ids | wishlisted_ids | set(ratings)
    all_treks = await db.scalars(select(Trek).where(Trek.id.in_(eligible | history)).order_by(Trek.id))
    candidates = [
        {
            "id": t.id,
            "difficulty": t.difficulty,
            "season": t.season or "",
            "region": t.region,
            "altitude": t.altitude,
            "eligible": t.id in eligible,
            "duration_days": t.duration_days,
            "booking_count": booking_counts.get(t.id, 0),
            "_orm": t,
        }
        for t in all_treks
    ]

    ranked = recommend(candidates, booked_ids, wishlisted_ids, ratings)
    return [Recommendation(**TrekOut.model_validate(r["_orm"]).model_dump(), reason=r["reason"]) for r in ranked]


@router.get("/{trek_id}", response_model=TrekDetailOut)
async def get_trek(trek_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    cache_key = f"trek:metadata:{trek_id}"
    metadata = await cache_get(cache_key)
    if metadata is None:
        trek = await db.get(Trek, trek_id)
        if trek is None:
            raise HTTPException(404, "Trek not found")
        metadata = TrekOut.model_validate(trek).model_dump(mode="json")
        await cache_set(cache_key, metadata, ttl_seconds=300)

    batches = await db.scalars(
        select(TrekBatch)
        .where(TrekBatch.trek_id == trek_id, TrekBatch.start_date >= next_start_date())
        .order_by(TrekBatch.start_date, TrekBatch.id)
    )
    return TrekDetailOut(**metadata, batches=[BatchOut.model_validate(b) for b in batches])
