import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.user import User
from app.models.wishlist import Wishlist
from app.models.trek import Trek
from app.schemas.wishlist_review import WishlistTrekOut
from app.api.v1.endpoints.auth import get_current_user

router = APIRouter()


@router.post("/{trek_id}", status_code=201)
async def add_wishlist(
    trek_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    # 404 if trek doesn't exist
    trek = await db.get(Trek, trek_id)
    if trek is None:
        raise HTTPException(status_code=404, detail="Trek not found")

    # already wishlisted — return 200 silently (idempotent)
    existing = await db.execute(
        select(Wishlist).where(Wishlist.user_id == user.id, Wishlist.trek_id == trek_id)
    )
    if existing.scalar_one_or_none():
        return {"detail": "Already in wishlist"}

    db.add(Wishlist(user_id=user.id, trek_id=trek_id))
    await db.commit()
    return {"detail": "Added to wishlist"}


@router.delete("/{trek_id}", status_code=200)
async def remove_wishlist(
    trek_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Wishlist).where(Wishlist.user_id == user.id, Wishlist.trek_id == trek_id)
    )
    row = result.scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail="Not in wishlist")
    await db.delete(row)
    await db.commit()
    return {"detail": "Removed from wishlist"}


@router.get("/", response_model=list[WishlistTrekOut])
async def list_wishlist(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Wishlist.trek_id).where(Wishlist.user_id == user.id)
    )
    trek_ids = result.scalars().all()
    if not trek_ids:
        return []
    treks = await db.execute(select(Trek).where(Trek.id.in_(trek_ids)))
    rows = treks.scalars().all()
    return [
        WishlistTrekOut(trek_id=t.id, name=t.name, difficulty=t.difficulty,
                        region=t.region, season=t.season)
        for t in rows
    ]


@router.get("/status/{trek_id}")
async def wishlist_status(
    trek_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Wishlist).where(Wishlist.user_id == user.id, Wishlist.trek_id == trek_id)
    )
    return {"wishlisted": result.scalar_one_or_none() is not None}