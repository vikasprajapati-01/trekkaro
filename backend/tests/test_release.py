import datetime

import jwt
import pytest
from pydantic import ValidationError

from app.core.config import Settings, settings
from tests.helpers import auth


def test_production_settings_require_real_origins_and_nonempty_values():
    values = settings.model_dump() | {
        "app_env": "production", "frontend_url": "https://trek.example.org",
        "google_redirect_uri": "https://api.example.org/api/v1/auth/google/callback",
        "database_url": "postgresql://db.example.org/service", "redis_url": "redis://cache.example.org",
        "email_from": "app@example.org",
    }
    for key, value in values.items():
        if value == "dummy":
            values[key] = "synthetic"
    assert Settings(**values).app_env == "production"
    for key, value in (("frontend_url", "http://localhost:3000"), ("secret_key", "short"),
                       ("google_redirect_uri", ""), ("razorpay_webhook_secret", ""),
                       ("email_from", "app@example.invalid"), ("algorithm", "none")):
        with pytest.raises(ValidationError):
            Settings(**(values | {key: value}))


async def test_validation_redacts_submitted_values(client):
    response = await client.post("/api/v1/auth/register", json={
        "name": "Invalid", "email": "invalid", "password": "abc123",
    })
    assert response.status_code == 422
    assert "abc123" not in response.text
    assert all("input" not in field for field in response.json()["detail"])
    assert response.headers["Cache-Control"] == "private, no-store"


async def test_legacy_access_claims_and_required_expiry(client, normal_user):
    claims = {"sub": str(normal_user.id), "type": "access", "role": "user"}
    token = jwt.encode(claims, settings.secret_key, algorithm="HS256")
    assert (await client.get("/api/v1/auth/me", headers=auth(token))).status_code == 401
    claims["exp"] = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(minutes=1)
    token = jwt.encode(claims, settings.secret_key, algorithm="HS256")
    assert (await client.get("/api/v1/auth/me", headers=auth(token))).status_code == 200


async def test_public_review_omits_account_identifier(db, normal_user, test_trek, client):
    from app.models.review import Review

    db.add(Review(user_id=normal_user.id, trek_id=test_trek.id, rating=4))
    await db.commit()
    response = await client.get(f"/api/v1/reviews/{test_trek.id}")
    assert response.status_code == 200
    assert response.json()[0]["rating"] == 4
    assert str(normal_user.id) not in response.text
