import uuid
from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.user import User
from app.models.planned_trek import PlannedTrek
from app.models.itinerary_stop import ItineraryStop
from app.models.planned_trek_participant import PlannedTrekParticipant
from app.models.planned_trek_like import PlannedTrekLike
from app.schemas.planned_trek import (
    PlannedTrekCreate, PlannedTrekUpdate, PlannedTrekOut, StopCreate, StopUpdate, StopOut,
)
from app.api.v1.endpoints.auth import get_current_user

from fastapi.security import OAuth2PasswordBearer
from fastapi import Security
from jose import JWTError
from app.core.security import decode_token

_optional_bearer = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)

async def get_optional_user(
    token: str | None = Security(_optional_bearer),
    db: AsyncSession = Depends(get_db),
) -> User | None:
    if not token:
        return None
    try:
        payload = decode_token(token)
        user_id = payload.get("sub")
        if not user_id:
            return None
        return await db.get(User, uuid.UUID(user_id))
    except (JWTError, ValueError):
        return None

router = APIRouter()

REQUIRED_FIELDS = [
    "name", "description", "region", "start_point", "end_point",
    "planned_start_date", "planned_end_date", "difficulty",
    "expected_cost", "participant_count",
]


async def _get_stops(planned_trek_id: uuid.UUID, db: AsyncSession) -> list[ItineraryStop]:
    result = await db.execute(
        select(ItineraryStop)
        .where(ItineraryStop.planned_trek_id == planned_trek_id)
        .order_by(ItineraryStop.order)
    )
    return result.scalars().all()


async def _get_participants(planned_trek_id: uuid.UUID, db: AsyncSession) -> list[str | None]:
    result = await db.execute(
        select(PlannedTrekParticipant)
        .where(PlannedTrekParticipant.planned_trek_id == planned_trek_id)
    )
    return [p.name for p in result.scalars().all()]


async def _build_out(pt: PlannedTrek, db: AsyncSession) -> PlannedTrekOut:
    stops = await _get_stops(pt.id, db)
    names = await _get_participants(pt.id, db)
    return PlannedTrekOut(
        **{c.name: getattr(pt, c.name) for c in pt.__table__.columns},
        stops=[StopOut.model_validate(s) for s in stops],
        participant_names=names,
    )


# ── User CRUD ──────────────────────────────────────────────────────────────

@router.post("/", response_model=PlannedTrekOut, status_code=201)
async def create_planned_trek(
    body: PlannedTrekCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if body.planned_end_date < body.planned_start_date:
        raise HTTPException(400, "end_date cannot be before start_date")
    if body.visibility not in ("private", "public"):
        raise HTTPException(400, "visibility must be 'private' or 'public'")

    pt = PlannedTrek(
        user_id=user.id,
        name=body.name,
        description=body.description,
        region=body.region,
        start_point=body.start_point,
        end_point=body.end_point,
        planned_start_date=body.planned_start_date,
        planned_end_date=body.planned_end_date,
        difficulty=body.difficulty,
        expected_cost=Decimal(str(body.expected_cost)),
        participant_count=body.participant_count,
        notes=body.notes,
        visibility=body.visibility,
        status="draft",
        likes_count=0,
    )
    db.add(pt)
    await db.flush()  # get pt.id before adding children

    for name in body.participant_names:
        db.add(PlannedTrekParticipant(planned_trek_id=pt.id, name=name))

    await db.commit()
    await db.refresh(pt)
    return await _build_out(pt, db)


@router.get("/my", response_model=list[PlannedTrekOut])
async def my_planned_treks(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(PlannedTrek)
        .where(PlannedTrek.user_id == user.id)
        .order_by(PlannedTrek.planned_start_date)
    )
    return [await _build_out(pt, db) for pt in result.scalars().all()]


@router.get("/public", response_model=list[PlannedTrekOut])
async def public_planned_treks(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(PlannedTrek)
        .where(PlannedTrek.visibility == "public", PlannedTrek.status != "rejected")
        .order_by(PlannedTrek.likes_count.desc())
    )
    return [await _build_out(pt, db) for pt in result.scalars().all()]


@router.get("/{planned_trek_id}", response_model=PlannedTrekOut)
async def get_planned_trek(
    planned_trek_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    # user: User | None = Depends(get_current_user),
    user: User | None = Depends(get_optional_user),
):
    pt = await db.get(PlannedTrek, planned_trek_id)
    if pt is None:
        raise HTTPException(404, "Planned trek not found")
    # private treks visible only to owner
    if pt.visibility == "private" and (user is None or pt.user_id != user.id):
        raise HTTPException(404, "Planned trek not found")
    return await _build_out(pt, db)


@router.put("/{planned_trek_id}", response_model=PlannedTrekOut)
async def update_planned_trek(
    planned_trek_id: uuid.UUID,
    body: PlannedTrekUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    pt = await db.get(PlannedTrek, planned_trek_id)
    if pt is None or pt.user_id != user.id:
        raise HTTPException(404, "Planned trek not found")
    if pt.status != "draft":
        raise HTTPException(400, "Only draft planned treks can be edited")

    for field, value in body.model_dump(exclude_unset=True).items():
        if field == "expected_cost" and value is not None:
            value = Decimal(str(value))
        setattr(pt, field, value)

    if pt.planned_end_date < pt.planned_start_date:
        raise HTTPException(400, "end_date cannot be before start_date")
    await db.commit()
    await db.refresh(pt)
    return await _build_out(pt, db)


@router.delete("/{planned_trek_id}", status_code=204)
async def delete_planned_trek(
    planned_trek_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    pt = await db.get(PlannedTrek, planned_trek_id)
    if pt is None or pt.user_id != user.id:
        raise HTTPException(404, "Planned trek not found")
    if pt.status != "draft":
        raise HTTPException(400, "Only draft planned treks can be deleted")
    await db.delete(pt)
    await db.commit()


@router.post("/{planned_trek_id}/submit", response_model=PlannedTrekOut)
async def submit_planned_trek(
    planned_trek_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    pt = await db.get(PlannedTrek, planned_trek_id)
    if pt is None or pt.user_id != user.id:
        raise HTTPException(404, "Planned trek not found")
    if pt.status != "draft":
        raise HTTPException(400, "Only draft planned treks can be submitted")

    # check all required fields are non-empty
    for field in REQUIRED_FIELDS:
        val = getattr(pt, field)
        if val is None or val == "":
            raise HTTPException(400, f"Field '{field}' is required before submitting")

    pt.status = "submitted"
    await db.commit()
    await db.refresh(pt)
    return await _build_out(pt, db)


# ── Itinerary stops ────────────────────────────────────────────────────────

@router.post("/{planned_trek_id}/stops", response_model=StopOut, status_code=201)
async def add_stop(
    planned_trek_id: uuid.UUID,
    body: StopCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    pt = await db.get(PlannedTrek, planned_trek_id)
    if pt is None or pt.user_id != user.id:
        raise HTTPException(404, "Planned trek not found")
    if pt.status != "draft":
        raise HTTPException(400, "Cannot edit stops after submitting")
    stop = ItineraryStop(
        planned_trek_id=planned_trek_id,
        order=body.order,
        location=body.location,
        notes=body.notes,
        planned_date=body.planned_date,
    )
    db.add(stop)
    await db.commit()
    await db.refresh(stop)
    return stop


@router.put("/{planned_trek_id}/stops/{stop_id}", response_model=StopOut)
async def update_stop(
    planned_trek_id: uuid.UUID,
    stop_id: uuid.UUID,
    body: StopUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    pt = await db.get(PlannedTrek, planned_trek_id)
    if pt is None or pt.user_id != user.id:
        raise HTTPException(404, "Planned trek not found")
    if pt.status != "draft":
        raise HTTPException(400, "Cannot edit stops after submitting")
    stop = await db.get(ItineraryStop, stop_id)
    if stop is None or stop.planned_trek_id != planned_trek_id:
        raise HTTPException(404, "Stop not found")
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(stop, field, value)
    await db.commit()
    await db.refresh(stop)
    return stop


@router.delete("/{planned_trek_id}/stops/{stop_id}", status_code=204)
async def delete_stop(
    planned_trek_id: uuid.UUID,
    stop_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    pt = await db.get(PlannedTrek, planned_trek_id)
    if pt is None or pt.user_id != user.id:
        raise HTTPException(404, "Planned trek not found")
    if pt.status != "draft":
        raise HTTPException(400, "Cannot delete stops after submitting")
    stop = await db.get(ItineraryStop, stop_id)
    if stop is None or stop.planned_trek_id != planned_trek_id:
        raise HTTPException(404, "Stop not found")
    await db.delete(stop)
    await db.commit()


# ── Likes ──────────────────────────────────────────────────────────────────

@router.post("/{planned_trek_id}/like", status_code=201)
async def like_planned_trek(
    planned_trek_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    pt = await db.get(PlannedTrek, planned_trek_id)
    if pt is None or pt.visibility != "public":
        raise HTTPException(404, "Planned trek not found")

    existing = await db.execute(
        select(PlannedTrekLike).where(
            PlannedTrekLike.user_id == user.id,
            PlannedTrekLike.planned_trek_id == planned_trek_id,
        )
    )
    if existing.scalar_one_or_none():
        return {"detail": "Already liked"}

    db.add(PlannedTrekLike(user_id=user.id, planned_trek_id=planned_trek_id))
    pt.likes_count += 1
    await db.commit()
    return {"detail": "Liked"}


@router.delete("/{planned_trek_id}/like", status_code=200)
async def unlike_planned_trek(
    planned_trek_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    pt = await db.get(PlannedTrek, planned_trek_id)
    if pt is None:
        raise HTTPException(404, "Planned trek not found")

    result = await db.execute(
        select(PlannedTrekLike).where(
            PlannedTrekLike.user_id == user.id,
            PlannedTrekLike.planned_trek_id == planned_trek_id,
        )
    )
    row = result.scalar_one_or_none()
    if row is None:
        raise HTTPException(404, "Not liked")

    await db.delete(row)
    pt.likes_count = max(0, pt.likes_count - 1)
    await db.commit()
    return {"detail": "Unliked"}