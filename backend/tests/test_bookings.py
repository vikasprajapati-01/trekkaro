import unittest.mock as mock
from decimal import Decimal
from httpx import AsyncClient
from tests.helpers import auth


FAKE_ORDER = {
    "id": "order_test123",
    "amount": 500000,
    "currency": "INR",
}


async def test_create_booking(client: AsyncClient, user_token, test_trek, test_batch):
    with mock.patch("app.api.v1.endpoints.bookings.razorpay_service.create_order", return_value=dict(FAKE_ORDER, amount=1000000)):
        res = await client.post("/api/v1/bookings/", headers=auth(user_token), json={
            "batch_id": str(test_batch.id),
            "participant_count": 2,
            "participant_names": ["Alice", "Bob"],
        })
    assert res.status_code == 201
    data = res.json()
    assert data["razorpay_order_id"] == "order_test123"
    assert data["amount"] == 10000.0   # 2 × ₹5000


async def test_create_booking_too_many_names(client: AsyncClient, user_token, test_batch):
    with mock.patch("app.api.v1.endpoints.bookings.razorpay_service.create_order", return_value=FAKE_ORDER):
        res = await client.post("/api/v1/bookings/", headers=auth(user_token), json={
            "batch_id": str(test_batch.id),
            "participant_count": 2,
            "participant_names": ["Alice", "Bob", "Extra"],
        })
    assert res.status_code == 400


async def test_create_booking_sold_out(client: AsyncClient, user_token, db, test_batch):
    test_batch.seats_available = 0
    await db.flush()

    with mock.patch("app.api.v1.endpoints.bookings.razorpay_service.create_order", return_value=FAKE_ORDER):
        res = await client.post("/api/v1/bookings/", headers=auth(user_token), json={
            "batch_id": str(test_batch.id), "participant_count": 1, "participant_names": []
        })
    assert res.status_code == 400


async def test_verify_payment_bad_signature(client: AsyncClient, user_token, db, test_batch):
    with mock.patch("app.api.v1.endpoints.bookings.razorpay_service.create_order", return_value=FAKE_ORDER):
        res = await client.post("/api/v1/bookings/", headers=auth(user_token), json={
            "batch_id": str(test_batch.id), "participant_count": 1, "participant_names": []
        })
    booking_id = res.json()["booking_id"]

    with mock.patch("app.api.v1.endpoints.bookings.razorpay_service.verify_signature", return_value=False):
        res = await client.post(f"/api/v1/bookings/{booking_id}/verify-payment",
            headers=auth(user_token), json={
                "razorpay_order_id": "order_test123",
                "razorpay_payment_id": "pay_fake",
                "razorpay_signature": "badsig",
            })
    assert res.status_code == 400


async def test_booking_privacy(client: AsyncClient, db, test_batch):
    """User A cannot read User B's booking."""
    import uuid
    from app.models.user import User
    from app.core.security import hash_password

    user_b = User(
        id=uuid.uuid4(), email="userb@example.com",
        password_hash=hash_password("Pass123!"), name="User B",
        role="user", email_verified=True,
    )
    db.add(user_b)
    await db.flush()

    token_b = (await client.post("/api/v1/auth/login", json={
        "email": "userb@example.com", "password": "Pass123!"
    })).json()["access_token"]

    with mock.patch("app.api.v1.endpoints.bookings.razorpay_service.create_order", return_value=FAKE_ORDER):
        res = await client.post("/api/v1/bookings/", headers=auth(token_b), json={
            "batch_id": str(test_batch.id), "participant_count": 1, "participant_names": []
        })
    booking_id = res.json()["booking_id"]

    # Normal user (user_token fixture) tries to access User B's booking
    user_a = User(
        id=uuid.uuid4(), email="usera@example.com",
        password_hash=hash_password("Pass123!"), name="User A",
        role="user", email_verified=True,
    )
    db.add(user_a)
    await db.flush()
    token_a = (await client.post("/api/v1/auth/login", json={
        "email": "usera@example.com", "password": "Pass123!"
    })).json()["access_token"]

    res = await client.get(f"/api/v1/bookings/{booking_id}", headers=auth(token_a))
    assert res.status_code == 404


async def test_refund_rule():
    """Unit test for the refund logic — no DB or HTTP needed."""
    import datetime
    from app.core.booking_rules import refund_quote

    amount = Decimal("10000")
    future_date = datetime.date.today() + datetime.timedelta(days=30)
    refund, pct = refund_quote(amount, future_date)
    assert pct == 90
    assert refund == Decimal("9000.00")

    past_date = datetime.date.today() - datetime.timedelta(days=1)
    result = refund_quote(amount, past_date)
    assert result is None   # already departed, cannot cancel


def test_exact_refund_boundaries_and_rounding():
    from datetime import date, timedelta
    from app.core.booking_rules import departure_datetime, refund_quote

    start = date(2030, 2, 1)
    departure = departure_datetime(start)
    assert departure.isoformat() == "2030-02-01T06:00:00+05:30"
    threshold = departure - timedelta(hours=12)
    amount = Decimal("100.05")
    assert refund_quote(amount, start, threshold) == (Decimal("90.05"), 90)
    assert refund_quote(amount, start, threshold + timedelta(microseconds=1)) == (Decimal("80.04"), 80)
    assert refund_quote(amount, start, departure) is None
