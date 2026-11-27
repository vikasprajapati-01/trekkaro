import pytest
import uuid
import datetime
from decimal import Decimal
from httpx import AsyncClient
from tests.helpers import auth
from app.models.booking import Booking
from app.models.trek_batch import TrekBatch


async def test_wishlist_add_remove(client: AsyncClient, user_token, test_trek):
    tid = str(test_trek.id)

    res = await client.post(f"/api/v1/wishlist/{tid}", headers=auth(user_token))
    assert res.status_code == 201

    # idempotent second add
    res = await client.post(f"/api/v1/wishlist/{tid}", headers=auth(user_token))
    assert res.status_code in (200, 201)

    res = await client.get("/api/v1/wishlist/", headers=auth(user_token))
    assert any(w["trek_id"] == tid for w in res.json())

    res = await client.get(f"/api/v1/wishlist/status/{tid}", headers=auth(user_token))
    assert res.json()["wishlisted"] is True

    res = await client.delete(f"/api/v1/wishlist/{tid}", headers=auth(user_token))
    assert res.status_code in (200, 201)

    res = await client.get(f"/api/v1/wishlist/status/{tid}", headers=auth(user_token))
    assert res.json()["wishlisted"] is False


async def test_review_requires_completed_booking(client: AsyncClient, user_token, test_trek):
    res = await client.post(f"/api/v1/reviews/{test_trek.id}",
        headers=auth(user_token), json={"rating": 4, "text": "Great"})
    assert res.status_code == 403


async def test_review_full_flow(client: AsyncClient, db, normal_user, test_trek):
    """Create a past booking directly in DB, then verify review is allowed."""
    past_batch = TrekBatch(
        id=uuid.uuid4(), trek_id=test_trek.id,
        start_date=datetime.date(2024, 1, 1), end_date=datetime.date(2024, 1, 7),
        price=Decimal("5000"), seats_total=5, seats_available=5,
    )
    db.add(past_batch)
    await db.flush()

    booking = Booking(
        id=uuid.uuid4(), user_id=normal_user.id, batch_id=past_batch.id,
        participant_count=1, status="booked",
        total_amount=Decimal("5000"), amount_paid=Decimal("5000"),
        payment_status="paid",
    )
    db.add(booking)
    await db.flush()

    # get a token for normal_user
    from tests.helpers import get_token
    from httpx import AsyncClient as AC
    token = await get_token(
        # re-use the already-constructed client via fixture indirection
        # simplest: login directly
        client, normal_user.email, "Pass123!"
    )

    res = await client.get(f"/api/v1/reviews/{test_trek.id}/can-review", headers=auth(token))
    assert res.json()["can_review"] is True

    res = await client.post(f"/api/v1/reviews/{test_trek.id}",
        headers=auth(token), json={"rating": 5, "text": "Perfect trek!"})
    assert res.status_code == 201
    review_id = res.json()["id"]

    # duplicate review blocked
    res = await client.post(f"/api/v1/reviews/{test_trek.id}",
        headers=auth(token), json={"rating": 3})
    assert res.status_code == 409

    # public list shows it
    res = await client.get(f"/api/v1/reviews/{test_trek.id}")
    assert any(r["id"] == review_id for r in res.json())

    # summary
    res = await client.get(f"/api/v1/reviews/{test_trek.id}/summary")
    assert res.json()["count"] == 1
    assert res.json()["average_rating"] == 5.0