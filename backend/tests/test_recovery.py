import datetime
from unittest.mock import patch

import pytest

from app.core.security import create_reset_token, otp_digest
from app.services.token import issue_tokens
from tests.helpers import auth

AUTH = "/api/v1/auth"


async def test_verification_attempt_limit_cooldown_expiry_and_resend(client, db, normal_user):
    user = normal_user
    user.email_verified = False
    user.otp_sent_at = datetime.datetime.utcnow()
    user.otp_expires_at = user.otp_sent_at + datetime.timedelta(minutes=10)
    user.otp_code = otp_digest(user.email, "123456")
    await db.commit()
    body = {"email": user.email}

    async def verify(code):
        return await client.post(f"{AUTH}/verify-otp", json=dict(body, otp=code))

    for _ in range(5):
        assert (await verify("000000")).status_code == 400
    assert (await verify("123456")).status_code == 400

    with patch("app.api.v1.endpoints.auth.send_otp_email") as send:
        await client.post(f"{AUTH}/resend-otp", json=body)
        send.assert_not_awaited()
        user.otp_sent_at -= datetime.timedelta(minutes=11)
        user.otp_expires_at -= datetime.timedelta(minutes=11)
        await db.commit()
        assert "expired" in (await verify("123456")).json()["detail"]
        assert (await client.post(f"{AUTH}/resend-otp", json=body)).status_code == 200
        send.assert_awaited_once()
        new_code = send.await_args.args[1]
        assert user.otp_code == otp_digest(user.email, new_code)
        assert (await verify(new_code)).status_code == 200
        assert (await verify(new_code)).status_code == 400


async def test_single_use_reset_revokes_access_and_refresh(client, db, normal_user):
    tokens = await issue_tokens(normal_user, db)
    reset = create_reset_token(normal_user.id, normal_user.session_version)
    body = {"token": reset, "new_password": "Replacement123!"}
    with patch("itsdangerous.timed.TimestampSigner.get_timestamp", return_value=4_000_000_000):
        assert (await client.post(f"{AUTH}/reset-password", json=body)).status_code == 400
    assert (await client.post(f"{AUTH}/reset-password", json=body)).status_code == 200
    assert (await client.post(f"{AUTH}/reset-password", json=body)).status_code == 400
    assert (await client.get(f"{AUTH}/me", headers=auth(tokens.access_token))).status_code == 401
    refresh = await client.post(f"{AUTH}/refresh", json={"refresh_token": tokens.refresh_token})
    assert refresh.status_code == 401


@pytest.mark.parametrize("password", ["short", " " * 12, "é" * 37])
async def test_new_password_validation(client, password):
    register = {"email": "new@example.com", "name": "New", "password": password}
    reset = {"token": "invalid", "new_password": password}
    assert (await client.post(f"{AUTH}/register", json=register)).status_code == 422
    assert (await client.post(f"{AUTH}/reset-password", json=reset)).status_code == 422
