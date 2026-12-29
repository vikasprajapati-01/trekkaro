from unittest.mock import patch
import re
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete, select, text
from sqlalchemy.exc import DBAPIError

from app.core.oauth import oauth
from app.core.security import otp_digest
from app.main import app
from app.ml.rag import embedder, generator
from app.models.user import User
from app.services import email, razorpay_service
from tests.providers import unexpected


def test_sdk_calls_blocked_by_default():
    for operation in (
        embedder.client.models.embed_content,
        generator.client.models.generate_content,
        email.resend.Emails.send,
        razorpay_service.client.order.create,
        razorpay_service.client.order.payments,
        razorpay_service.client.payment.fetch,
        razorpay_service.client.payment.fetch_multiple_refund,
        razorpay_service.client.utility.verify_webhook_signature,
        razorpay_service.client.payment.refund,
        razorpay_service.client.utility.verify_payment_signature,
        oauth.google.authorize_redirect,
        oauth.google.authorize_access_token,
    ):
        assert operation is unexpected
        with pytest.raises(pytest.fail.Exception, match="Unexpected provider"):
            operation()


async def test_registration_resend_failure_rolls_back_and_retry_commits(independent_sessions):
    address = f"registration-{uuid4().hex}@example.com"
    payload = {"email": address, "name": "Registration", "password": "TestPass123!"}
    lookup = select(User).where(User.email == address)
    # Use the normal request-scoped get_db. A shared test session would mask
    # whether closing a failed request really rolls back the flushed row.
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            with patch.object(email.resend.Emails, "send", side_effect=RuntimeError("offline")):
                response = await client.post("/api/v1/auth/register", json=payload)
            assert response.status_code == 503
            async with independent_sessions() as observer:
                assert await observer.scalar(lookup) is None

            with patch.object(email.resend.Emails, "send") as send:
                response = await client.post("/api/v1/auth/register", json=payload)
            assert response.status_code == 201
            send.assert_called_once()
            message = send.call_args.args[0]
            assert message["to"] == [address]
            async with independent_sessions() as observer:
                user = await observer.scalar(lookup)
                assert user is not None and not user.email_verified
                code = re.search(r"<strong>([0-9]{6})</strong>", message["html"])[1]
                assert user.otp_code == otp_digest(address, code)
                assert user.otp_code not in message["html"]
    finally:
        async with independent_sessions.begin() as cleanup:
            await cleanup.execute(delete(User).where(User.email == address))


async def test_independent_transaction_visibility(independent_sessions):
    address = f"transaction-{uuid4().hex}@example.com"
    lookup = select(User.id).where(User.email == address)
    try:
        async with independent_sessions() as writer, independent_sessions() as reader:
            pid = text("SELECT pg_backend_pid()")
            assert await writer.scalar(pid) != await reader.scalar(pid)
            user = User(email=address, name="Visibility")
            writer.add(user)
            await writer.flush()
            assert await reader.scalar(lookup) is None
            await writer.commit()
            assert await reader.scalar(lookup) == user.id
            lock = lookup.with_for_update(nowait=True)
            assert await writer.scalar(lock) == user.id
            with pytest.raises(DBAPIError) as conflict:
                await reader.scalar(lock)
            assert conflict.value.orig.sqlstate == "55P03"  # lock_not_available
            await reader.rollback()
            await writer.commit()
            assert await reader.scalar(lock) == user.id
    finally:
        async with independent_sessions.begin() as cleanup:
            await cleanup.execute(delete(User).where(User.email == address))


async def test_password_reset_delivery_and_generic_response(client, normal_user):
    endpoint = "/api/v1/auth/forgot-password"
    body = {"email": normal_user.email}
    with patch.object(email.resend.Emails, "send") as send:
        sent = await client.post(endpoint, json=body)
        send.assert_called_once()
        message = send.call_args.args[0]
        assert message["to"] == [normal_user.email]
        assert "https://frontend.example.invalid/reset-password#token=" in message["html"]
        assert "?token=" not in message["html"]
        send.side_effect = RuntimeError("offline")
        failed = await client.post(endpoint, json=body)
        assert send.call_count == 2
        unknown = await client.post(endpoint, json={"email": "unknown@example.com"})
        assert send.call_count == 2
    assert sent.status_code == failed.status_code == unknown.status_code == 200
    assert sent.json() == failed.json() == unknown.json()
