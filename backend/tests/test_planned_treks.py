import pytest
import uuid
from httpx import AsyncClient
from tests.helpers import auth

PLAN_BODY = {
    "name": "Kerala Trail",
    "description": "Backwaters and hills",
    "region": "Kerala",
    "start_point": "Munnar",
    "end_point": "Thekkady",
    "planned_start_date": "2027-04-01",
    "planned_end_date": "2027-04-05",
    "difficulty": "Easy",
    "expected_cost": 6000,
    "participant_count": 2,
    "notes": None,
    "visibility": "private",
    "participant_names": ["Ravi", None],
}


async def test_create_and_list_my_plans(client: AsyncClient, user_token):
    res = await client.post("/api/v1/planned-treks/", headers=auth(user_token), json=PLAN_BODY)
    assert res.status_code == 201
    data = res.json()
    assert data["status"] == "draft"
    assert data["likes_count"] == 0
    assert data["participant_names"] == ["Ravi", None]

    res = await client.get("/api/v1/planned-treks/my", headers=auth(user_token))
    assert any(p["name"] == "Kerala Trail" for p in res.json())


async def test_add_and_delete_stop(client: AsyncClient, user_token):
    res = await client.post("/api/v1/planned-treks/", headers=auth(user_token), json=PLAN_BODY)
    pid = res.json()["id"]

    res = await client.post(f"/api/v1/planned-treks/{pid}/stops", headers=auth(user_token), json={
        "order": 1, "location": "Eravikulam NP", "notes": None, "planned_date": None
    })
    assert res.status_code == 201
    stop_id = res.json()["id"]

    res = await client.delete(f"/api/v1/planned-treks/{pid}/stops/{stop_id}", headers=auth(user_token))
    assert res.status_code == 204


async def test_private_plan_hidden_from_others(client: AsyncClient, user_token, admin_token):
    res = await client.post("/api/v1/planned-treks/", headers=auth(user_token), json=PLAN_BODY)
    pid = res.json()["id"]

    # admin (different user) cannot see a private plan
    res = await client.get(f"/api/v1/planned-treks/{pid}", headers=auth(admin_token))
    assert res.status_code == 404


async def test_submit_locks_editing(client: AsyncClient, user_token):
    res = await client.post("/api/v1/planned-treks/", headers=auth(user_token), json=PLAN_BODY)
    pid = res.json()["id"]

    res = await client.post(f"/api/v1/planned-treks/{pid}/submit", headers=auth(user_token))
    assert res.status_code == 200
    assert res.json()["status"] == "submitted"

    res = await client.put(f"/api/v1/planned-treks/{pid}", headers=auth(user_token), json={"notes": "new"})
    assert res.status_code == 400

    res = await client.delete(f"/api/v1/planned-treks/{pid}", headers=auth(user_token))
    assert res.status_code == 400


async def test_admin_approve_creates_trek(client: AsyncClient, user_token, admin_token):
    res = await client.post("/api/v1/planned-treks/", headers=auth(user_token), json=PLAN_BODY)
    pid = res.json()["id"]

    await client.post(f"/api/v1/planned-treks/{pid}/submit", headers=auth(user_token))

    res = await client.post(f"/api/v1/admin/planned-treks/{pid}/approve", headers=auth(admin_token))
    assert res.status_code == 201
    trek_id = res.json()["trek_id"]

    # official trek is now publicly accessible
    res = await client.get(f"/api/v1/treks/{trek_id}")
    # Won't appear in list (no future batch matching today's filter) but detail works
    assert res.status_code == 200
    assert res.json()["name"] == "Kerala Trail"


async def test_admin_reject(client: AsyncClient, user_token, admin_token):
    res = await client.post("/api/v1/planned-treks/", headers=auth(user_token), json=PLAN_BODY)
    pid = res.json()["id"]
    await client.post(f"/api/v1/planned-treks/{pid}/submit", headers=auth(user_token))

    res = await client.post(f"/api/v1/admin/planned-treks/{pid}/reject", headers=auth(admin_token))
    assert res.status_code == 200

    res = await client.get(f"/api/v1/planned-treks/{pid}", headers=auth(user_token))
    assert res.json()["status"] == "rejected"


async def test_like_unlike(client: AsyncClient, user_token):
    body = {**PLAN_BODY, "visibility": "public"}
    res = await client.post("/api/v1/planned-treks/", headers=auth(user_token), json=body)
    pid = res.json()["id"]

    res = await client.post(f"/api/v1/planned-treks/{pid}/like", headers=auth(user_token))
    assert res.status_code == 201

    res = await client.get(f"/api/v1/planned-treks/{pid}", headers=auth(user_token))
    assert res.json()["likes_count"] == 1

    res = await client.delete(f"/api/v1/planned-treks/{pid}/like", headers=auth(user_token))
    assert res.status_code == 200

    res = await client.get(f"/api/v1/planned-treks/{pid}", headers=auth(user_token))
    assert res.json()["likes_count"] == 0