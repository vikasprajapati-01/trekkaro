import pytest
from httpx import AsyncClient
from tests.helpers import auth


pytestmark = pytest.mark.asyncio


async def test_register_and_login_flow(client: AsyncClient, db):
    """Register → verify OTP → login."""
    import unittest.mock as mock

    email = "newuser@example.com"

    # Delivery and rollback are covered separately with a mocked Resend SDK.
    with mock.patch("app.api.v1.endpoints.auth.send_otp_email") as send:
        res = await client.post("/api/v1/auth/register", json={
            "email": email, "password": "Pass123!", "name": "New User"
        })
    assert res.status_code == 201

    # Duplicate registration
    with mock.patch("app.api.v1.endpoints.auth.send_otp_email"):
        res2 = await client.post("/api/v1/auth/register", json={
            "email": email, "password": "Pass123!", "name": "Dup"
        })
    assert res2.status_code == 400

    # Login before verifying OTP
    res = await client.post("/api/v1/auth/login", json={"email": email, "password": "Pass123!"})
    assert res.status_code == 403

    # Only the email recipient should see the actual code.
    from sqlalchemy import select
    from app.models.user import User
    result = await db.execute(select(User).where(User.email == email))
    user = result.scalar_one()
    otp = send.await_args.args[1]
    assert user.otp_code != otp

    res = await client.post("/api/v1/auth/verify-otp", json={"email": email, "otp": otp})
    assert res.status_code == 200

    # Wrong OTP
    res = await client.post("/api/v1/auth/verify-otp", json={"email": email, "otp": "000000"})
    assert res.status_code == 400

    # Login after verification
    res = await client.post("/api/v1/auth/login", json={"email": email, "password": "Pass123!"})
    assert res.status_code == 200
    assert "access_token" in res.json()


async def test_login_wrong_password(client: AsyncClient, normal_user):
    res = await client.post("/api/v1/auth/login", json={
        "email": normal_user.email, "password": "wrongpassword"
    })
    assert res.status_code == 401


async def test_me(client: AsyncClient, user_token, normal_user):
    res = await client.get("/api/v1/auth/me", headers=auth(user_token))
    assert res.status_code == 200
    data = res.json()
    assert data["email"] == normal_user.email
    assert data["role"] == "user"


async def test_me_no_token(client: AsyncClient):
    res = await client.get("/api/v1/auth/me")
    assert res.status_code == 401


async def test_refresh_rotation(client: AsyncClient, normal_user):
    # Login to get a refresh token
    res = await client.post("/api/v1/auth/login", json={
        "email": normal_user.email, "password": "Pass123!"
    })
    tokens = res.json()
    refresh = tokens["refresh_token"]

    # Use refresh token
    res = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh})
    assert res.status_code == 200
    new_tokens = res.json()
    assert new_tokens["access_token"] != tokens["access_token"]

    # Reuse old refresh token — must fail (rotation)
    res = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh})
    assert res.status_code == 401
