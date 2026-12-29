from unittest.mock import AsyncMock, patch
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi.responses import RedirectResponse

from app.core import cache
from app.core.oauth import oauth
from app.core.security import hash_token
from app.main import app

BASE = "/api/v1/auth/google"
VERIFIER = "a" * 64
PROFILE = {"sub": "google-subject", "email": "google@example.com", "email_verified": True}


@pytest.fixture
async def google_client(client):
    async def start(request, redirect_uri, state):
        return RedirectResponse(f"https://identity.invalid/?state={state}")

    with patch.object(oauth.google, "authorize_redirect", start):
        async with app.router.lifespan_context(app):
            yield client


async def begin(client):
    response = await client.get(f"{BASE}/login", params={"challenge": hash_token(VERIFIER)})
    return parse_qs(urlsplit(response.headers["location"]).query)["state"][0]


async def callback(client, profile):
    state = await begin(client)
    authorize = AsyncMock(return_value={"userinfo": profile})
    with patch.object(oauth.google, "authorize_access_token", authorize):
        response = await client.get(f"{BASE}/callback", params={"state": state, "code": "sample"})
        authorize.assert_awaited_once()
    return response.headers["location"]


async def test_exchange_bound_to_browser_and_single_use(google_client):
    url = await callback(google_client, PROFILE)
    assert url.startswith("https://frontend.example.invalid/api/auth/set-session?")
    query = parse_qs(urlsplit(url).query)
    assert set(query) == {"code"}
    code = query["code"][0]
    key = f"oauth:{hash_token(code)}:{hash_token(VERIFIER)}"
    assert 0 < await cache.get_redis().ttl(key) <= 60
    body = {"code": code, "verifier": VERIFIER}
    post = google_client.post
    wrong = await post(f"{BASE}/exchange", json=dict(body, verifier="b" * 64))
    assert wrong.status_code == 401
    success = await post(f"{BASE}/exchange", json=body)
    assert success.status_code == 200
    assert {"access_token", "refresh_token"} <= success.json().keys()
    assert (await post(f"{BASE}/exchange", json=body)).status_code == 401


async def test_mismatched_state_never_calls_google(google_client):
    await begin(google_client)
    response = await google_client.get(f"{BASE}/callback?state=wrong")
    assert response.headers["location"].endswith("/login?error=google_auth_failed")


async def test_reject_unverified_profile_and_implicit_link(google_client, normal_user):
    unverified = await callback(google_client, dict(PROFILE, email_verified=False))
    assert unverified.endswith("/login?error=google_auth_failed")
    conflict = await callback(google_client, dict(PROFILE, email=normal_user.email))
    assert conflict.endswith("/login?error=use_existing_login")
    assert normal_user.google_id is None
