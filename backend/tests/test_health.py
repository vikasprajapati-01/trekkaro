from unittest.mock import AsyncMock, patch
import logging

from sqlalchemy.exc import SQLAlchemyError
from app.core import cache


async def test_ready_without_redis(client, caplog):
    with caplog.at_level(logging.INFO, logger="uvicorn.error"):
        response = await client.get("/ready?token=should-not-leak")
    assert response.status_code == 200
    assert response.json()["cache"] == "degraded"
    assert response.headers["x-request-id"] in caplog.text
    assert "should-not-leak" not in caplog.text


async def test_database_outage_keeps_liveness(client, db, monkeypatch):
    monkeypatch.setattr(cache, "_redis", AsyncMock())
    with patch.object(db, "scalar", side_effect=SQLAlchemyError("private")):
        result = await client.get("/ready")
        assert result.status_code == 503 and "private" not in result.text
        assert result.json()["cache"] == "ok"
        assert (await client.get("/health")).json() == {"status": "ok"}
