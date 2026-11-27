import pytest
from httpx import AsyncClient
from tests.helpers import auth


async def test_list_treks_public(client: AsyncClient, test_trek, test_batch):
    res = await client.get("/api/v1/treks/")
    assert res.status_code == 200
    ids = [t["id"] for t in res.json()]
    assert str(test_trek.id) in ids


async def test_trek_detail(client: AsyncClient, test_trek, test_batch):
    res = await client.get(f"/api/v1/treks/{test_trek.id}")
    assert res.status_code == 200
    data = res.json()
    assert data["name"] == "Everest Base Camp"
    assert len(data["batches"]) == 1
    assert data["batches"][0]["seats_available"] == 10


async def test_trek_detail_not_found(client: AsyncClient):
    import uuid
    res = await client.get(f"/api/v1/treks/{uuid.uuid4()}")
    assert res.status_code == 404


async def test_trek_hidden_when_no_upcoming_batch(client: AsyncClient, db, test_trek):
    """A trek with no future batches should not appear in the public list."""
    import datetime, uuid
    from decimal import Decimal
    from app.models.trek_batch import TrekBatch

    past_batch = TrekBatch(
        id=uuid.uuid4(),
        trek_id=test_trek.id,
        start_date=datetime.date(2020, 1, 1),
        end_date=datetime.date(2020, 1, 7),
        price=Decimal("1000"),
        seats_total=5,
        seats_available=5,
    )
    db.add(past_batch)
    await db.flush()

    res = await client.get("/api/v1/treks/")
    ids = [t["id"] for t in res.json()]
    # test_trek has no future batch now (test_batch fixture not used here)
    assert str(test_trek.id) not in ids