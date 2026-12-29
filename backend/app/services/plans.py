"""Load private plan details in two batched queries, regardless of page size."""
from collections import defaultdict
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.itinerary_stop import ItineraryStop
from app.models.planned_trek import PlannedTrek
from app.models.planned_trek_participant import PlannedTrekParticipant
from app.schemas.planned_trek import PlannedTrekOut, StopOut


async def plan_details(plans: Sequence[PlannedTrek], db: AsyncSession) -> list[PlannedTrekOut]:
    if not plans:
        return []
    ids = [plan.id for plan in plans]
    stops = defaultdict(list)
    names = defaultdict(list)
    rows = await db.scalars(
        select(ItineraryStop).where(ItineraryStop.planned_trek_id.in_(ids))
        .order_by(ItineraryStop.planned_trek_id, ItineraryStop.order, ItineraryStop.id)
    )
    for row in rows:
        stops[row.planned_trek_id].append(StopOut.model_validate(row))
    people = await db.execute(
        select(PlannedTrekParticipant.planned_trek_id, PlannedTrekParticipant.name)
        .where(PlannedTrekParticipant.planned_trek_id.in_(ids))
    )
    for plan_id, name in people:
        names[plan_id].append(name)
    return [
        PlannedTrekOut.model_validate(plan).model_copy(update={
            "stops": stops[plan.id], "participant_names": names[plan.id],
        }) for plan in plans
    ]
