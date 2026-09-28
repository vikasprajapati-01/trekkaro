import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import get_db
from app.models.trek import Trek
from app.schemas.trek import TrekOut

router = APIRouter()

@router.get("/", response_model=list[TrekOut])
async def list_treks(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Trek))
    return result.scalars().all()

@router.get("/{trek_id}", response_model=TrekOut)
async def get_trek(trek_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Trek).where(Trek.id == trek_id))
    trek = result.scalar_one_or_none()
    if trek is None:
        raise HTTPException(status_code=404, detail="Trek not found")
    return trek