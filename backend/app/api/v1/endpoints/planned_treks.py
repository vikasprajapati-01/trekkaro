import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import delete, select, func
from app.services.plans import plan_details
from app.core.booking_rules import next_start_date
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.user import User
from app.models.planned_trek import PlannedTrek
from app.models.itinerary_stop import ItineraryStop
from app.models.planned_trek_participant import PlannedTrekParticipant
from app.models.planned_trek_like import PlannedTrekLike
from app.schemas.planned_trek import (
    PlannedTrekCreate, PlannedTrekUpdate, PlannedTrekOut, PublicPlannedTrek,
    StopCreate, StopUpdate, StopOut,
)
from app.api.v1.endpoints.auth import get_current_user

from fastapi.security import OAuth2PasswordBearer
from fastapi import Security

_optional_bearer = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)

async def get_optional_user(
    token: str | None = Security(_optional_bearer),
    db: AsyncSession = Depends(get_db),
) -> User | None:
    if not token:
        return None
    return await get_current_user(token, db)

router = APIRouter()

REQUIRED_FIELDS = [
    "name", "description", "region", "start_point", "end_point",
    "planned_start_date", "planned_end_date", "difficulty",
    "expected_cost", "participant_count",
]


async def _build_out(pt: PlannedTrek, db: AsyncSession) -> PlannedTrekOut:
    return (await plan_details([pt], db))[0]

@router.post("/", response_model=PlannedTrekOut, status_code=201)
async def create_planned_trek(
    body: PlannedTrekCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if len(body.participant_names) > body.participant_count:
        raise HTTPException(422, "Participant names exceed the group size")
    if body.planned_end_date < body.planned_start_date:
        raise HTTPException(400, "end_date cannot be before start_date")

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
        expected_cost=body.expected_cost,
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
    return await plan_details(result.scalars().all(), db)


@router.get("/public", response_model=list[PublicPlannedTrek])
async def public_planned_treks(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(PlannedTrek)
        .where(PlannedTrek.visibility == "public", PlannedTrek.status != "rejected")
        .order_by(PlannedTrek.likes_count.desc())
    )
    return result.scalars().all()


def is_public(plan: PlannedTrek | None) -> bool:
    return plan is not None and plan.visibility == "public" and plan.status != "rejected"


@router.get("/{planned_trek_id}", response_model=PlannedTrekOut | PublicPlannedTrek)
async def get_planned_trek(
    planned_trek_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User | None = Depends(get_optional_user),
):
    pt = await db.get(PlannedTrek, planned_trek_id)
    if pt and user and pt.user_id == user.id:
        return await _build_out(pt, db)
    if not is_public(pt):
        raise HTTPException(404, "Planned trek not found")
    return PublicPlannedTrek.model_validate(pt)


@router.put("/{planned_trek_id}", response_model=PlannedTrekOut)
async def update_planned_trek(
    planned_trek_id: uuid.UUID,
    body: PlannedTrekUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    pt = await db.get(PlannedTrek, planned_trek_id, with_for_update=True, populate_existing=True)
    if pt is None or pt.user_id != user.id:
        raise HTTPException(404, "Planned trek not found")
    if pt.status != "draft":
        raise HTTPException(400, "Only draft planned treks can be edited")

    changes = body.model_dump(exclude_unset=True)
    names = changes.pop("participant_names", None)
    if any(value is None and field != "notes" for field, value in changes.items()):
        raise HTTPException(422, "Only notes can be cleared")
    for field, value in changes.items():
        setattr(pt, field, value)

    if pt.planned_end_date < pt.planned_start_date:
        raise HTTPException(400, "end_date cannot be before start_date")
    if names is not None:
        await db.execute(delete(PlannedTrekParticipant).where(PlannedTrekParticipant.planned_trek_id == pt.id))
        db.add_all([PlannedTrekParticipant(planned_trek_id=pt.id, name=name) for name in names])
    count = await db.scalar(select(func.count()).select_from(PlannedTrekParticipant)
                            .where(PlannedTrekParticipant.planned_trek_id == pt.id))
    if count > pt.participant_count:
        raise HTTPException(422, "Participant names exceed the group size")
    await db.commit()
    await db.refresh(pt)
    return await _build_out(pt, db)


@router.delete("/{planned_trek_id}", status_code=204)
async def delete_planned_trek(
    planned_trek_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    pt = await db.get(PlannedTrek, planned_trek_id, with_for_update=True, populate_existing=True)
    if pt is None or pt.user_id != user.id:
        raise HTTPException(404, "Planned trek not found")
    if pt.status != "draft":
        raise HTTPException(400, "Only draft planned treks can be deleted")
    for child in (ItineraryStop, PlannedTrekParticipant, PlannedTrekLike):
        await db.execute(delete(child).where(child.planned_trek_id == pt.id))
    await db.delete(pt)
    await db.commit()


@router.post("/{planned_trek_id}/submit", response_model=PlannedTrekOut)
async def submit_planned_trek(
    planned_trek_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    pt = await db.get(PlannedTrek, planned_trek_id, with_for_update=True, populate_existing=True)
    if pt is None or pt.user_id != user.id:
        raise HTTPException(404, "Planned trek not found")
    if pt.status != "draft":
        raise HTTPException(400, "Only draft planned treks can be submitted")

    if pt.planned_start_date < next_start_date():
        raise HTTPException(400, "Choose a departure that has not passed 06:00 IST.")
    if 0 < pt.expected_cost < 1 or (pt.expected_cost == 0 and user.role != "user"):
        raise HTTPException(400, "Enter at least ₹1. Only community users can request a free trek.")

    for field in REQUIRED_FIELDS:
        val = getattr(pt, field)
        if val is None or val == "":
            raise HTTPException(400, f"Field '{field}' is required before submitting")

    pt.status = "submitted"
    await db.commit()
    await db.refresh(pt)
    return await _build_out(pt, db)



@router.post("/{planned_trek_id}/stops", response_model=StopOut, status_code=201)
async def add_stop(
    planned_trek_id: uuid.UUID,
    body: StopCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    pt = await db.get(PlannedTrek, planned_trek_id, with_for_update=True, populate_existing=True)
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
    stops = list(await db.scalars(select(ItineraryStop).where(
        ItineraryStop.planned_trek_id == pt.id
    ).order_by(ItineraryStop.order, ItineraryStop.id)))
    stops.insert(stop.order - 1, stop)
    for index, item in enumerate(stops, 1):
        item.order = index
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
    pt = await db.get(PlannedTrek, planned_trek_id, with_for_update=True, populate_existing=True)
    if pt is None or pt.user_id != user.id:
        raise HTTPException(404, "Planned trek not found")
    if pt.status != "draft":
        raise HTTPException(400, "Cannot edit stops after submitting")
    stop = await db.get(ItineraryStop, stop_id)
    if stop is None or stop.planned_trek_id != planned_trek_id:
        raise HTTPException(404, "Stop not found")
    changes = body.model_dump(exclude_unset=True)
    if any(changes.get(key, 1) is None for key in ("location", "order")):
        raise HTTPException(422, "Location and order are required")
    if "order" in changes:
        stops = list(await db.scalars(select(ItineraryStop).where(
            ItineraryStop.planned_trek_id == pt.id
        ).order_by(ItineraryStop.order, ItineraryStop.id)))
        stops.remove(stop)
        stops.insert(changes.pop("order") - 1, stop)
        for index, item in enumerate(stops, 1):
            item.order = index
    for field, value in changes.items():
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
    pt = await db.get(PlannedTrek, planned_trek_id, with_for_update=True, populate_existing=True)
    if pt is None or pt.user_id != user.id:
        raise HTTPException(404, "Planned trek not found")
    if pt.status != "draft":
        raise HTTPException(400, "Cannot delete stops after submitting")
    stop = await db.get(ItineraryStop, stop_id)
    if stop is None or stop.planned_trek_id != planned_trek_id:
        raise HTTPException(404, "Stop not found")
    await db.delete(stop)
    remaining = await db.scalars(select(ItineraryStop).where(
        ItineraryStop.planned_trek_id == pt.id
    ).order_by(ItineraryStop.order, ItineraryStop.id))
    for index, item in enumerate(remaining, 1):
        item.order = index
    await db.commit()



@router.get("/{planned_trek_id}/like")
async def like_status(
    planned_trek_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    pt = await db.get(PlannedTrek, planned_trek_id)
    if not is_public(pt):
        raise HTTPException(404, "Planned trek not found")
    liked = await db.scalar(select(PlannedTrekLike.id).where(
        PlannedTrekLike.planned_trek_id == pt.id, PlannedTrekLike.user_id == user.id,
    ))
    return {"liked": liked is not None, "likes_count": pt.likes_count}


@router.post("/{planned_trek_id}/like", status_code=201)
async def like_planned_trek(
    planned_trek_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    pt = await db.get(PlannedTrek, planned_trek_id, with_for_update=True, populate_existing=True)
    if not is_public(pt):
        raise HTTPException(404, "Planned trek not found")

    existing = await db.execute(
        select(PlannedTrekLike).where(
            PlannedTrekLike.user_id == user.id,
            PlannedTrekLike.planned_trek_id == planned_trek_id,
        )
    )
    if existing.scalar_one_or_none():
        return {"liked": True, "likes_count": pt.likes_count}

    db.add(PlannedTrekLike(user_id=user.id, planned_trek_id=planned_trek_id))
    pt.likes_count += 1
    await db.commit()
    return {"liked": True, "likes_count": pt.likes_count}


@router.delete("/{planned_trek_id}/like", status_code=200)
async def unlike_planned_trek(
    planned_trek_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    pt = await db.get(PlannedTrek, planned_trek_id, with_for_update=True, populate_existing=True)
    if not is_public(pt):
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
    return {"liked": False, "likes_count": pt.likes_count}
