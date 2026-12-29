import pytest
from unittest.mock import Mock
from httpx import AsyncClient
from tests.helpers import auth


@pytest.fixture
def embedding(monkeypatch):
    embed = Mock(return_value=[1.0] + [0.0] * 767)
    monkeypatch.setattr("app.ml.rag.seed.embed_text", embed)
    return embed


async def test_admin_create_trek(client: AsyncClient, admin_token, embedding):
    res = await client.post("/api/v1/admin/treks", headers=auth(admin_token), json={
        "name": "Admin Trek", "description": "desc", "difficulty": "Easy",
        "altitude": 1000, "duration_days": 3, "season": "Summer", "region": "Goa"
    })
    assert res.status_code == 201
    assert res.json()["name"] == "Admin Trek"
    embedding.assert_not_called()
    assert res.json()["embedding_status"] == "pending"


async def test_non_admin_blocked(client: AsyncClient, user_token):
    res = await client.get("/api/v1/admin/treks", headers=auth(user_token))
    assert res.status_code == 403


async def test_no_token_blocked(client: AsyncClient):
    res = await client.get("/api/v1/admin/treks")
    assert res.status_code == 401


async def test_admin_create_and_delete_batch(client: AsyncClient, admin_token, test_trek):
    res = await client.post(f"/api/v1/admin/treks/{test_trek.id}/batches",
        headers=auth(admin_token), json={
            "start_date": "2027-09-01", "end_date": "2027-09-07",
            "price": 3000, "seats_total": 8
        })
    assert res.status_code == 201
    batch_id = res.json()["id"]

    res = await client.delete(f"/api/v1/admin/batches/{batch_id}", headers=auth(admin_token))
    assert res.status_code == 204


async def test_delete_trek_blocked_while_batch_exists(client: AsyncClient, admin_token, test_trek, test_batch):
    res = await client.delete(f"/api/v1/admin/treks/{test_trek.id}", headers=auth(admin_token))
    assert res.status_code == 400


async def test_partial_trek_update(client: AsyncClient, admin_token, test_trek, embedding):
    res = await client.put(f"/api/v1/admin/treks/{test_trek.id}",
        headers=auth(admin_token), json={"season": "Winter"})
    assert res.status_code == 200
    assert res.json()["season"] == "Winter"
    embedding.assert_not_called()
    assert res.json()["embedding_status"] == "pending"
    assert res.json()["name"] == "Everest Base Camp"   # unchanged


async def test_seats_total_change_syncs_available(client: AsyncClient, admin_token, test_trek, test_batch):
    res = await client.put(f"/api/v1/admin/batches/{test_batch.id}",
        headers=auth(admin_token), json={"seats_total": 15})
    assert res.status_code == 200
    data = res.json()
    assert data["seats_total"] == 15
    assert data["seats_available"] == 15   # was 10, +5 delta
