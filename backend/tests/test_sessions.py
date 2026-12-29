import asyncio
import datetime
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
import jwt
from sqlalchemy import delete, select

from app.core.config import settings
from app.core.security import create_access_token, create_refresh_token, decode_token
from app.main import app
from app.models.refresh_token import RefreshToken
from app.models.user import User
from app.services.token import issue_tokens
from tests.helpers import auth

AUTH = "/api/v1/auth"


def test_tokens_have_distinct_identifiers():
    user = str(uuid4())
    tokens = [create_access_token(user, "user", 0) for _ in range(2)]
    tokens.extend(create_refresh_token(user, 0) for _ in range(2))
    assert len({decode_token(token)["jti"] for token in tokens}) == 4


async def test_concurrent_refresh_has_one_winner_and_logout_revokes_it(independent_sessions):
    user_id = uuid4()
    try:
        async with independent_sessions() as db:
            user = User(id=user_id, name="Rotation", email=f"{user_id}@example.com", email_verified=True)
            db.add(user)
            await db.flush()
            tokens = await issue_tokens(user, db)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            body = {"refresh_token": tokens.refresh_token}
            replies = await asyncio.gather(*[
                client.post(f"{AUTH}/refresh", json=body) for _ in range(2)
            ])
            assert sorted(response.status_code for response in replies) == [200, 401]
            winner = next(response.json() for response in replies if response.status_code == 200)
            assert winner["access_token"] != tokens.access_token
            assert winner["refresh_token"] != tokens.refresh_token
            async with independent_sessions() as observer:
                rows = await observer.scalars(
                    select(RefreshToken.revoked).where(RefreshToken.user_id == user_id)
                )
                assert sorted(rows) == [False, True]
            replacement = {"refresh_token": winner["refresh_token"]}
            for _ in range(2):
                assert (await client.post(f"{AUTH}/logout", json=replacement)).status_code == 204
            assert (await client.post(f"{AUTH}/refresh", json=replacement)).status_code == 401
    finally:
        async with independent_sessions.begin() as db:
            await db.execute(delete(RefreshToken).where(RefreshToken.user_id == user_id))
            await db.execute(delete(User).where(User.id == user_id))


@pytest.mark.parametrize("kind", ["access", "refresh"])
async def test_expired_token_rejected(kind, client, normal_user):
    payload = {"sub": str(normal_user.id), "type": kind,
               "exp": datetime.datetime.utcnow() - datetime.timedelta(minutes=1)}
    token = jwt.encode(payload, settings.secret_key, algorithm=settings.algorithm)
    if kind == "refresh":
        response = await client.post(f"{AUTH}/refresh", json={"refresh_token": token})
    else:
        response = await client.get(f"{AUTH}/me", headers=auth(token))
    assert response.status_code == 401
