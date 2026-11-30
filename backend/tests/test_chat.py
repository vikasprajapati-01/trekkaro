"""
Phase 7 tests: RAG chat endpoint + generator retry logic.

Unit tests mock the Gemini client so no real API calls are made.
Integration tests use the existing AsyncClient + savepoint fixtures.
"""

import pytest
from unittest.mock import patch, MagicMock, AsyncMock
from httpx import AsyncClient

from app.ml.rag.generator import _generate
from google.genai.errors import ServerError


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_trek(name="Everest Base Camp", region="Himalaya", difficulty="Hard",
               altitude=5364, duration_days=14, season="Autumn",
               description="Classic trek", tags=None):
    t = MagicMock()
    t.name = name
    t.region = region
    t.difficulty = difficulty
    t.altitude = altitude
    t.duration_days = duration_days
    t.season = season
    t.description = description
    t.tags = tags or ""
    return t


def _make_server_error(code: int) -> ServerError:
    """Create a real ServerError instance (must inherit BaseException to be raisable)."""
    try:
        return ServerError(f"Service unavailable", code)
    except Exception:
        pass
    try:
        return ServerError(code)
    except Exception:
        pass
    class FakeServerError(ServerError):
        def __init__(self, c):
            self.code = c
            self.message = f"Error {c}"
    return FakeServerError(code)


# ---------------------------------------------------------------------------
# Unit: generator retry + fallback logic
# ---------------------------------------------------------------------------

class TestGeneratorRetry:

    def test_returns_answer_on_first_success(self):
        treks = [_make_trek()]
        mock_response = MagicMock()
        mock_response.text = "The trek is 14 days long."

        with patch("app.ml.rag.generator.client") as mock_client:
            mock_client.models.generate_content.return_value = mock_response
            result = _generate(treks, "How long is EBC?")

        assert result == "The trek is 14 days long."
        assert mock_client.models.generate_content.call_count == 1

    def test_retries_once_on_503_then_succeeds(self):
        treks = [_make_trek()]
        mock_response = MagicMock()
        mock_response.text = "14 days."
        err_503 = _make_server_error(503)

        with patch("app.ml.rag.generator.client") as mock_client:
            with patch("app.ml.rag.generator.time.sleep"):
                mock_client.models.generate_content.side_effect = [err_503, mock_response]
                result = _generate(treks, "How long?")

        assert result == "14 days."
        assert mock_client.models.generate_content.call_count == 2

    def test_falls_back_to_second_model_after_503_exhausted(self):
        treks = [_make_trek()]
        mock_response = MagicMock()
        mock_response.text = "Fallback answer."
        err_503 = _make_server_error(503)

        def side_effect(*args, **kwargs):
            model = kwargs.get("model", "")
            if "3.8" in model:
                raise err_503
            return mock_response

        with patch("app.ml.rag.generator.client") as mock_client:
            with patch("app.ml.rag.generator.time.sleep"):
                mock_client.models.generate_content.side_effect = side_effect
                result = _generate(treks, "question")

        assert result == "Fallback answer."

    def test_returns_busy_message_when_all_models_503(self):
        treks = [_make_trek()]
        err_503 = _make_server_error(503)

        with patch("app.ml.rag.generator.client") as mock_client:
            with patch("app.ml.rag.generator.time.sleep"):
                mock_client.models.generate_content.side_effect = err_503
                result = _generate(treks, "question")

        assert "demand" in result.lower() or "try again" in result.lower()

    def test_empty_treks_list_still_calls_model(self):
        mock_response = MagicMock()
        mock_response.text = "I don't have enough information."

        with patch("app.ml.rag.generator.client") as mock_client:
            mock_client.models.generate_content.return_value = mock_response
            result = _generate([], "Which trek is best?")

        assert isinstance(result, str)
        assert len(result) > 0


# ---------------------------------------------------------------------------
# Unit: embedder build_trek_content
# ---------------------------------------------------------------------------

class TestBuildTrekContent:

    def test_all_fields_included(self):
        from app.ml.rag.embedder import build_trek_content
        trek = _make_trek(
            name="Coorg Trails", region="Western Ghats", difficulty="Moderate",
            altitude=1200, duration_days=4, season="Winter",
            description="Coffee estate trail", tags="coorg,easy",
        )
        content = build_trek_content(trek)
        assert "Coorg Trails" in content
        assert "Western Ghats" in content
        assert "Moderate" in content
        assert "1200m" in content
        assert "4 days" in content
        assert "Winter" in content
        assert "Coffee estate trail" in content
        assert "coorg" in content
        assert "easy" in content

    def test_empty_optional_fields_no_double_pipes(self):
        from app.ml.rag.embedder import build_trek_content
        trek = _make_trek(description="", tags="", season="", region="")
        content = build_trek_content(trek)
        assert " |  | " not in content


# ---------------------------------------------------------------------------
# Integration: POST /api/v1/chat/
# ---------------------------------------------------------------------------

class TestChatEndpoint:

    async def test_chat_requires_auth(self, client: AsyncClient):
        resp = await client.post("/api/v1/chat/", json={"question": "Any treks?"})
        assert resp.status_code == 401

    async def test_chat_missing_body_returns_422(self, client: AsyncClient, user_token: str):
        resp = await client.post(
            "/api/v1/chat/",
            headers={"Authorization": f"Bearer {user_token}"},
            json={},
        )
        assert resp.status_code == 422

    async def test_chat_returns_answer(self, client: AsyncClient, user_token: str):
        mock_response = MagicMock()
        mock_response.text = "Everest Base Camp is a classic trek."

        with patch("app.ml.rag.retriever.embed_query", return_value=[0.0] * 768):
            with patch("app.ml.rag.generator.client") as mock_client:
                mock_client.models.generate_content.return_value = mock_response
                resp = await client.post(
                    "/api/v1/chat/",
                    headers={"Authorization": f"Bearer {user_token}"},
                    json={"question": "Tell me about Everest"},
                )

        assert resp.status_code == 200
        data = resp.json()
        assert "answer" in data
        assert len(data["answer"]) > 0

    async def test_chat_503_returns_200_with_busy_message(self, client: AsyncClient, user_token: str):
        err_503 = _make_server_error(503)

        with patch("app.ml.rag.retriever.embed_query", return_value=[0.0] * 768):
            with patch("app.ml.rag.generator.client") as mock_client:
                with patch("app.ml.rag.generator.time.sleep"):
                    mock_client.models.generate_content.side_effect = err_503
                    resp = await client.post(
                        "/api/v1/chat/",
                        headers={"Authorization": f"Bearer {user_token}"},
                        json={"question": "Any treks?"},
                    )

        assert resp.status_code == 200
        answer = resp.json()["answer"]
        assert "demand" in answer.lower() or "try again" in answer.lower()