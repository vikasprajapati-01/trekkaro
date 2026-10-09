import uuid
import datetime
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, exists
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.trek import Trek
from app.models.trek_batch import TrekBatch
from app.schemas.trek import TrekOut, TrekDetailOut, BatchOut

router = APIRouter()


@router.get("/", response_model=list[TrekOut])
async def list_treks(db: AsyncSession = Depends(get_db)):
    today = datetime.date.today()
    has_upcoming_batch = exists().where(TrekBatch.trek_id == Trek.id, TrekBatch.end_date >= today)
    result = await db.execute(select(Trek).where(has_upcoming_batch))
    return result.scalars().all()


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