"""Synthetic evidence selection and HTTP contracts."""
import pytest
from unittest.mock import patch, MagicMock
from httpx import AsyncClient

from app.ml.rag.generator import _generate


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


def test_empty_input_avoids_generation():
    assert _generate([], "Describe this trail") is None


@pytest.mark.parametrize("choice", ["", "9", "invented", "-1"])
def test_invalid_selection(choice):
    with patch("app.ml.rag.generator.client") as provider:
        provider.models.generate_content.return_value.text = choice
        with pytest.raises(ValueError):
            _generate([_make_trek()], "Describe the trail")


def test_model_may_decline_or_select_only_supplied_sources():
    trek = _make_trek()
    with patch("app.ml.rag.generator.client") as provider:
        provider.models.generate_content.return_value.text = "NONE"
        assert _generate([trek], "Describe this") is None
        provider.models.generate_content.return_value.text = "0"
        assert _generate([trek], "Describe this") is trek


# Unit: embedder build_trek_content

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


# Integration: POST /api/v1/chat/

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

    async def test_selected_context(self, client, user_token, test_trek, test_batch):
        headers = {"Authorization": f"Bearer {user_token}"}
        body = {"trek_id": str(test_trek.id), "question": "How long and how much?"}
        response = await client.post("/api/v1/chat/", headers=headers, json=body)
        assert response.status_code == 200
        assert response.json()["sources"][0]["id"] == body["trek_id"]
        assert "5000" in response.json()["answer"] and "14 days" in response.json()["answer"]
        for invalid in ({"trek_id": "bad"}, {"question": " "}, {"question": "a" * 401}):
            response = await client.post("/api/v1/chat/", headers=headers, json=body | invalid)
            assert response.status_code == 422

    async def test_provider_failure_is_not_an_answer(self, client, user_token, test_trek):
        with patch("app.ml.rag.generator.client") as provider:
            provider.models.generate_content.side_effect = TimeoutError()
            response = await client.post("/api/v1/chat/", headers={"Authorization": f"Bearer {user_token}"},
                                         json={"trek_id": str(test_trek.id), "question": "Describe this trail"})
            assert response.status_code == 503
            assert provider.models.generate_content.call_count == 1

    async def test_embedding_failure(self, client, user_token):
        with patch("app.ml.rag.retriever.embed_query", side_effect=TimeoutError()):
            response = await client.post("/api/v1/chat/", headers={"Authorization": f"Bearer {user_token}"},
                                         json={"question": "Describe a valley"})
            assert response.status_code == 503

    async def test_comparison_does_not_hide_second_schedule(self, db, client, user_token, test_trek, test_batch):
        from app.models.trek import Trek
        from app.models.trek_batch import TrekBatch

        other = Trek(name="Other trek", region="Nepal", duration_days=4, description="Ridge", difficulty="Easy")
        db.add(other)
        await db.flush()
        for index in range(21):
            db.add(TrekBatch(trek_id=test_trek.id, start_date=test_batch.start_date,
                             end_date=test_batch.end_date, price=5000, seats_total=2, seats_available=2))
        db.add(TrekBatch(trek_id=other.id, start_date=test_batch.end_date, end_date=test_batch.end_date,
                         price=3500, seats_total=2, seats_available=2))
        await db.flush()
        headers = {"Authorization": f"Bearer {user_token}"}
        body = {"trek_id": str(test_trek.id), "question": "What costs less than ₹6000?"}
        result = await client.post("/api/v1/chat/", headers=headers, json=body)
        assert "5000" in result.json()["answer"]
        result = await client.post("/api/v1/chat/", headers=headers, json=body | {"compare_with": other.name})
        assert "3500" in result.json()["answer"] and len(result.json()["sources"]) == 2
