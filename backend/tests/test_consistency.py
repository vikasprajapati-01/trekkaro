import asyncio
import datetime
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from fastapi import HTTPException
from redis.exceptions import ConnectionError
from sqlalchemy import delete, event, func, select, update
from sqlalchemy.exc import IntegrityError

from app.api.v1.endpoints.admin import admin_approve_planned_trek
from app.api.v1.endpoints.planned_treks import like_planned_trek, my_planned_treks
from app.core import cache
from app.core.booking_rules import departure_datetime, next_start_date
from app.main import app
from app.models.planned_trek import PlannedTrek
from app.models.itinerary_stop import ItineraryStop
from app.models.planned_trek_participant import PlannedTrekParticipant
from app.models.planned_trek_like import PlannedTrekLike
from app.models.trek import Trek
from app.models.trek_batch import TrekBatch
from app.models.user import User
from tests.helpers import auth
from tests.test_planned_treks import PLAN_BODY


def test_departure_cutoff_uses_ist():
    departure = departure_datetime(datetime.date(2030, 3, 5))
    assert next_start_date(departure - datetime.timedelta(seconds=1)) == departure.date()
    assert next_start_date(departure) == datetime.date(2030, 3, 6)


@pytest.mark.parametrize("changes", [{"seats_available": -1}, {"seats_available": 11}, {"price": -1}])
async def test_inventory_constraints(db, test_batch, changes):
    with pytest.raises(IntegrityError):
        async with db.begin_nested():
            await db.execute(update(TrekBatch).where(TrekBatch.id == test_batch.id).values(**changes))


async def test_live_inventory_and_filters_with_cached_metadata(client, db, test_batch, user_token):
    url = f"/api/v1/treks/{test_batch.trek_id}"
    async with app.router.lifespan_context(app):
        first = await client.get(url)
        assert first.json()["batches"][0]["seats_available"] == 10
        cached = await cache.cache_get(f"trek:metadata:{test_batch.trek_id}")
        assert "batches" not in cached
        test_batch.seats_available = 0
        await db.commit()
        assert (await client.get(url)).json()["batches"][0]["seats_available"] == 0
        assert (await client.get("/api/v1/treks/?available=true")).json() == []
        assert (await client.get("/api/v1/treks/recommended", headers=auth(user_token))).json() == []
        results = await client.get("/api/v1/treks/?q=ever&region=nep&difficulty=hard&min_price=4000")
        assert results.headers["X-Total-Count"] == "1"
        assert (await client.get("/api/v1/treks/?max_days=1")).json() == []
        await cache.cache_delete(f"trek:metadata:{test_batch.trek_id}")


async def test_catalogue_filters_and_counts_with_redis(client, db, test_batch):
    coorg = Trek(name="Coorg Trails", region="Western Ghats", difficulty="Moderate",
                 duration_days=4, description="Coffee estates")
    db.add(coorg)
    await db.flush()
    start = test_batch.start_date + datetime.timedelta(days=1)
    db.add(TrekBatch(trek_id=coorg.id, start_date=start, end_date=start + datetime.timedelta(days=4),
                     seats_total=3, seats_available=3, price=8000))
    await db.commit()

    async def search(params, names, total=None):
        result = await client.get("/api/v1/treks/", params=params)
        assert result.status_code == 200
        assert result.headers["X-Total-Count"] == str(len(names) if total is None else total)
        assert [row["name"] for row in result.json()] == names
        return result.json()

    everest = "Everest Base Camp"
    async with app.router.lifespan_context(app):
        await search({}, [coorg.name, everest])
        row, = await search({"q": "Coorg"}, [coorg.name])
        assert row["next_departure"] == start.isoformat()
        assert row["from_price"] == 8000 and row["available_seats"] == 3
        await search({"q": "NEPAL"}, [everest])
        await search({"q": "%"}, [])
        filters = dict(q=" coorg ", region="ghats", difficulty="moderate", min_price=8000, max_days=4)
        for key, value in filters.items():
            await search({key: value}, [coorg.name])
        await search({"max_price": 5000}, [everest])
        await search(dict(filters, max_price=8000, available=True), [coorg.name])
        await search(dict(filters, difficulty="hard"), [])
        await search({"sort": "duration"}, [coorg.name, everest])
        for sort in ("price", "departure"):
            await search({"sort": sort, "limit": 1}, [everest], total=2)
            await search({"sort": sort, "limit": 1, "offset": 1}, [coorg.name], total=2)
        await search({"q": "Coorg", "offset": 1}, [], total=1)
        test_batch.seats_available = 0
        await db.commit()
        await search({"available": True}, [coorg.name])
        await search({"q": "Coorg"}, [coorg.name])


async def test_departure_cutoff_across_discovery_and_checkout(client, test_batch, user_token, monkeypatch):
    from app.api.v1.endpoints import bookings
    from app.core import booking_rules

    cutoff = departure_datetime(test_batch.start_date)
    now = cutoff - datetime.timedelta(seconds=1)
    monkeypatch.setattr(booking_rules, "now_ist", lambda: now)
    monkeypatch.setattr(bookings, "now_ist", lambda: now)
    order = AsyncMock(return_value={"id": "order_test", "amount": 500000, "currency": "INR"})
    monkeypatch.setattr(bookings.razorpay_service, "create_order", order)
    headers = auth(user_token)
    url = "/api/v1/treks/"
    detail = url + str(test_batch.trek_id)
    payload = {"batch_id": str(test_batch.id), "participant_count": 1}
    async with app.router.lifespan_context(app):
        assert (await client.get(detail)).json()["batches"][0]["id"] == payload["batch_id"]
        assert (await client.get(url + "recommended", headers=headers)).json()
        assert (await client.post("/api/v1/bookings/", headers=headers, json=payload)).status_code == 201
        # The end date is still two weeks away and the metadata cache is warm.
        now = cutoff
        assert (await client.get(detail)).json()["batches"] == []
        assert (await client.get(url)).json() == []
        assert (await client.get(url + "recommended", headers=headers)).json() == []
        rejected = await client.post("/api/v1/bookings/", headers=headers, json=payload)
        assert rejected.status_code == 400 and "departed" in rejected.json()["detail"]
        order.assert_awaited_once()
        await cache.cache_delete(f"trek:metadata:{test_batch.trek_id}")


async def test_catalogue_prefers_open_departures_over_sold_out_bargains(client, db, test_batch):
    earlier = test_batch.start_date - datetime.timedelta(days=2)
    db.add(TrekBatch(trek_id=test_batch.trek_id, start_date=earlier, end_date=earlier,
                     seats_total=2, seats_available=0, price=0, approved_free=True))
    await db.commit()
    result = await client.get("/api/v1/treks/?sort=price")
    row, = result.json()
    assert row["from_price"] == 5000 and row["available_seats"] == 10
    assert row["next_departure"] == test_batch.start_date.isoformat()
    unavailable, = (await client.get("/api/v1/treks/?max_price=0")).json()
    assert unavailable["available_seats"] == 0 and unavailable["from_price"] == 0
    assert (await client.get("/api/v1/treks/?max_price=0&available=true")).json() == []


async def test_redis_failure_does_not_hide_treks(monkeypatch, client, test_batch):
    offline = AsyncMock()
    for method in (offline.get, offline.set, offline.delete):
        method.side_effect = ConnectionError("offline")
    monkeypatch.setattr(cache, "_redis", offline)
    assert (await client.get(f"/api/v1/treks/{test_batch.trek_id}")).status_code == 200
    await cache.cache_delete("synthetic")
    offline.delete.assert_awaited_once()


async def test_batched_plan_loading_and_draft_cleanup(client, user_token, db, normal_user):
    headers = auth(user_token)
    base = "/api/v1/planned-treks"
    for number in range(5):
        body = dict(PLAN_BODY, visibility="public", name=f"Test {number}")
        response = await client.post(base + "/", json=body, headers=headers)
        url = f"{base}/{response.json()['id']}"
        await client.post(url + "/stops", json={"order": 1, "location": "Stop"}, headers=headers)
        await client.post(url + "/like", headers=headers)
    assert (await client.get(url + "/like", headers=headers)).json()["liked"]
    statements = []

    def count_selects(conn, cursor, sql, params, context, many):
        if sql.lstrip().upper().startswith("SELECT"):
            statements.append(sql)

    connection = (await db.connection()).sync_connection
    event.listen(connection, "before_cursor_execute", count_selects)
    try:
        # Replay the two per-plan SELECTs used by the historical loader.
        original = await db.scalars(select(PlannedTrek).where(PlannedTrek.user_id == normal_user.id))
        for plan in original:
            await db.scalars(select(ItineraryStop).where(ItineraryStop.planned_trek_id == plan.id)
                             .order_by(ItineraryStop.order))
            await db.scalars(select(PlannedTrekParticipant).where(
                PlannedTrekParticipant.planned_trek_id == plan.id))
        assert len(statements) == 11
        statements.clear()
        plans = await my_planned_treks(normal_user, db)
    finally:
        event.remove(connection, "before_cursor_execute", count_selects)
    assert len(plans) == 5 and len(statements) == 3
    assert all(len(p.stops) == 1 and len(p.participant_names) == 2 for p in plans)
    assert (await client.delete(url, headers=headers)).status_code == 204
    assert (await client.get(url, headers=headers)).status_code == 404


async def test_concurrent_likes_and_duplicate_approval(independent_sessions):
    people = [User(id=uuid4(), name="Hiker", email=f"{uuid4()}@example.com") for _ in range(3)]
    start = datetime.date.today() + datetime.timedelta(days=30)
    plan = PlannedTrek(id=uuid4(), user_id=people[0].id, visibility="public", status="submitted",
                       name="Trail", description="Test", region="Hills", difficulty="Easy",
                       expected_cost=250, start_point="A", end_point="B", participant_count=3,
                       planned_start_date=start, planned_end_date=start)

    async def like(person):
        async with independent_sessions() as db:
            await like_planned_trek(plan.id, person, db)

    async def approve():
        async with independent_sessions() as db:
            try:
                return await admin_approve_planned_trek(plan.id, db=db)
            except HTTPException as exc:
                assert exc.status_code == 400
                return None

    try:
        async with independent_sessions.begin() as db:
            db.add_all(people)
            await db.flush()
            db.add(plan)
        await asyncio.gather(*(like(person) for person in [*people, people[0]]))
        results = await asyncio.gather(approve(), approve())
        assert results.count(None) == 1
        async with independent_sessions() as db:
            assert (await db.get(PlannedTrek, plan.id)).likes_count == 3
            assert await db.scalar(select(func.count()).select_from(Trek).where(
                Trek.source_planned_trek_id == plan.id)) == 1
    finally:
        async with independent_sessions.begin() as db:
            treks = select(Trek.id).where(Trek.source_planned_trek_id == plan.id)
            await db.execute(delete(TrekBatch).where(TrekBatch.trek_id.in_(treks)))
            await db.execute(delete(Trek).where(Trek.source_planned_trek_id == plan.id))
            await db.execute(delete(PlannedTrekLike).where(PlannedTrekLike.planned_trek_id == plan.id))
            await db.execute(delete(PlannedTrek).where(PlannedTrek.id == plan.id))
            await db.execute(delete(User).where(User.id.in_([p.id for p in people])))


async def test_participants_and_stop_reordering(client, user_token):
    headers = auth(user_token)
    created = await client.post("/api/v1/planned-treks/", json=PLAN_BODY, headers=headers)
    url = "/api/v1/planned-treks/" + created.json()["id"]
    updated = await client.put(url, json={"participant_names": ["New"]}, headers=headers)
    assert updated.json()["participant_names"] == ["New"]
    for n in range(1, 4):
        added = await client.post(url + "/stops", headers=headers, json={
            "location": f"Stop {n}", "order": n, "notes": f"Note {n}",
        })
    response = await client.put(url + "/stops/" + added.json()["id"], headers=headers, json={"order": 1})
    assert response.status_code == 200
    stops = (await client.get(url, headers=headers)).json()["stops"]
    assert [s["order"] for s in stops] == [1, 2, 3]
    assert [s["notes"] for s in stops] == ["Note 3", "Note 1", "Note 2"]
    await client.delete(url + "/stops/" + stops[1]["id"], headers=headers)
    stops = (await client.get(url, headers=headers)).json()["stops"]
    assert [s["order"] for s in stops] == [1, 2]


async def test_invalid_plan_date_is_rejected_before_flush(client, user_token):
    headers = auth(user_token)
    plan = await client.post("/api/v1/planned-treks/", headers=headers, json=PLAN_BODY)
    response = await client.put("/api/v1/planned-treks/" + plan.json()["id"], headers=headers,
                                json={"planned_end_date": "2020-01-01"})
    assert response.status_code == 400
