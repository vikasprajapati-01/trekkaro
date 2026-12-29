import asyncio
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from fastapi import HTTPException, Request, Response
from httpx import ASGITransport, AsyncClient
from redis.asyncio import Redis
from redis.exceptions import ConnectionError

from app.core import cache
from app.core.config import settings
from app.core.limiter import ChatRateLimit, LoginRateLimit, RegisterRateLimit, client_address
from app.main import app


@pytest.mark.parametrize("limiter,limit", [(LoginRateLimit, 5), (RegisterRateLimit, 3)])
async def test_fixed_window_threshold_expiry_and_retry_after(test_engine, monkeypatch, limiter, limit):
    host = f"test-{uuid4().hex}"
    request = Request({"type": "http", "client": (host, 1234), "headers": []})
    key = f"ratelimit:{limiter.name}:{host}"
    async with Redis.from_url(settings.redis_url) as redis:
        monkeypatch.setattr(cache, "_redis", redis)
        try:
            for _ in range(limit):
                await limiter(request, Response())
            assert await redis.get(key) == str(limit).encode()
            assert 0 < await redis.ttl(key) <= 60
            with pytest.raises(HTTPException) as caught:
                await limiter(request, Response())
            assert caught.value.status_code == 429
            assert 0 < int(caught.value.headers["Retry-After"]) <= 60
            # Shorten only this key's TTL; let Redis perform real expiration.
            await redis.pexpire(key, 10)
            await asyncio.sleep(0.05)
            await limiter(request, Response())
            assert await redis.get(key) == b"1"
            assert await redis.ttl(key) > 0
        finally:
            await redis.delete(key)


async def test_limiter_fails_open_on_redis_outage(monkeypatch):
    redis = AsyncMock()
    redis.eval.side_effect = ConnectionError("offline")
    monkeypatch.setattr(cache, "_redis", redis)
    request = Request({"type": "http", "client": ("test-outage", 1234), "headers": []})
    await LoginRateLimit(request, Response())
    redis.eval.assert_awaited_once()


@pytest.mark.parametrize("path,limit", [("login", 5), ("register", 3)])
async def test_lifespan_and_http_retry_header(independent_sessions, path, limit):
    host = f"test-{uuid4().hex}"
    transport = ASGITransport(app=app, client=(host, 5000))
    async with app.router.lifespan_context(app):
        redis = cache.get_redis()
        assert redis is not None and await redis.ping()
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            # Invalid bodies exercise routing and limiting without sending email.
            for _ in range(limit):
                response = await client.post(f"/api/v1/auth/{path}", json={})
                assert response.status_code == 422
            blocked = await client.post(f"/api/v1/auth/{path}", json={})
            assert blocked.status_code == 429
            assert 0 < int(blocked.headers["Retry-After"]) <= 60
            await redis.delete(f"ratelimit:{path}:{host}")
    assert cache.get_redis() is None


def test_forwarded_address_requires_trusted_proxy(monkeypatch):
    monkeypatch.setattr(settings, "proxy_shared_secret", "test-only")

    def address(secret, ip):
        request = Request({"type": "http", "client": ("proxy", 80), "headers": [
            (b"x-forwarded-for", b"192.0.2.1"), (b"x-trek-proxy-key", secret),
            (b"x-trek-client-ip", ip),
        ]})
        return client_address(request)

    assert address(b"", b"192.0.2.2") == "proxy"
    assert address(b"wrong", b"192.0.2.2") == "proxy"
    assert address(b"test-only", b"invalid") == "proxy"
    assert address(b"test-only", b"192.0.2.2") == "192.0.2.2"
    assert address(b"test-only", b"192.0.2.3") == "192.0.2.3"


async def test_chat_requires_working_budget_guard(monkeypatch):
    broken = AsyncMock()
    broken.eval.side_effect = ConnectionError("offline")
    request = Request({"type": "http", "client": ("test", 1), "headers": []})
    for redis in (None, broken):
        monkeypatch.setattr(cache, "_redis", redis)
        with pytest.raises(HTTPException) as exc:
            await ChatRateLimit(request, Response())
        assert exc.value.status_code == 503
