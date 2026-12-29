import uuid
from app.core.booking_rules import now_ist
from sqlalchemy.dialects.postgresql import insert
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.user import User
from app.models.review import Review
from app.models.booking import Booking
from app.models.trek_batch import TrekBatch
from app.schemas.wishlist_review import ReviewCreate, ReviewOut
from app.api.v1.endpoints.auth import get_current_user

router = APIRouter()


async def _has_completed_booking(user_id: uuid.UUID, trek_id: uuid.UUID, db: AsyncSession) -> bool:
    """True if the user has a 'booked' booking on a batch of this trek whose end_date is past today."""
    today = now_ist().date()
    result = await db.execute(
        select(Booking)
        .join(TrekBatch, Booking.batch_id == TrekBatch.id)
        .where(
            Booking.user_id == user_id,
            TrekBatch.trek_id == trek_id,
            Booking.status == "booked",
            TrekBatch.end_date < today,
        )
        .limit(1)
    )
    return result.scalar_one_or_none() is not None


@router.post("/{trek_id}", response_model=ReviewOut, status_code=201)
async def create_review(
    trek_id: uuid.UUID,
    body: ReviewCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not await _has_completed_booking(user.id, trek_id, db):
        raise HTTPException(
            status_code=403,
            detail="You can only review a trek after completing it.",
        )

    review = await db.scalar(
        insert(Review).values(user_id=user.id, trek_id=trek_id, rating=body.rating, text=body.text)
        .on_conflict_do_nothing(index_elements=["user_id", "trek_id"]).returning(Review)
    )
    if review is None:
        raise HTTPException(409, "You have already reviewed this trek.")
    await db.commit()
    return review


@router.get("/{trek_id}", response_model=list[ReviewOut])
async def list_reviews(trek_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Review).where(Review.trek_id == trek_id).order_by(Review.created_at.desc())
    )
    return result.scalars().all()


@router.get("/{trek_id}/summary")
async def review_summary(trek_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(func.count(Review.id), func.avg(Review.rating)).where(Review.trek_id == trek_id)
    )
    count, avg = result.one()
    return {
        "count": count,
        "average_rating": round(float(avg), 1) if avg else None,
    }


@router.get("/{trek_id}/can-review")
async def can_review(
    trek_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    eligible = await _has_completed_booking(user.id, trek_id, db)
    if not eligible:
        return {"can_review": False, "reason": "no_completed_booking"}

    already = await db.execute(
        select(Review).where(Review.user_id == user.id, Review.trek_id == trek_id)
    )
    if already.scalar_one_or_none():
        return {"can_review": False, "reason": "already_reviewed"}

    return {"can_review": True, "reason": None}
