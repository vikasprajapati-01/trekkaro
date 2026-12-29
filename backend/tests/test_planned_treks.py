from datetime import date, timedelta
from unittest.mock import patch

from httpx import AsyncClient
from tests.helpers import auth

START = date.today() + timedelta(days=45)
PLAN_BODY = {
    "name": "Kerala Trail",
    "description": "Backwaters and hills",
    "region": "Kerala",
    "start_point": "Munnar",
    "end_point": "Thekkady",
    "planned_start_date": START.isoformat(),
    "planned_end_date": (START + timedelta(days=4)).isoformat(),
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
    assert res.status_code == 200
    assert res.json()["name"] == "Kerala Trail"


async def test_review_queue_excludes_private_data_and_rechecks_departure(client, user_token, admin_token):
    headers = auth(user_token)
    admin = auth(admin_token)
    response = await client.post("/api/v1/planned-treks/", headers=headers,
                                 json=PLAN_BODY | {"notes": "private details"})
    plan_id = response.json()["id"]
    url = f"/api/v1/planned-treks/{plan_id}"
    await client.post(url + "/stops", headers=headers, json={"order": 1, "location": "Camp", "notes": "private"})
    with patch("app.api.v1.endpoints.planned_treks.next_start_date", return_value=START + timedelta(days=1)):
        assert (await client.post(url + "/submit", headers=headers)).status_code == 400
    assert (await client.post(url + "/submit", headers=headers)).status_code == 200
    queue = await client.get("/api/v1/admin/planned-treks", headers=admin)
    plan = next(item for item in queue.json() if item["id"] == plan_id)
    assert plan["stop_count"] == 1
    assert not {"notes", "participant_names", "user_id", "stops"} & plan.keys()
    assert "private" not in queue.text and "Ravi" not in queue.text
    with patch("app.api.v1.endpoints.admin.next_start_date", return_value=START + timedelta(days=1)):
        result = await client.post(f"/api/v1/admin/planned-treks/{plan_id}/approve", headers=admin)
        assert result.status_code == 400
    assert (await client.get(url, headers=headers)).json()["status"] == "submitted"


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


async def test_public_plan_fields_and_rejected_visibility(client, user_token, admin_token, normal_user):
    from app.core.security import create_refresh_token

    base = "/api/v1/planned-treks"
    owner = auth(user_token)
    body = dict(PLAN_BODY, visibility="public", notes="Private logistics")
    plan = (await client.post(f"{base}/", headers=owner, json=body)).json()
    url = f"{base}/{plan['id']}"
    public = (await client.get(f"{base}/public")).json()[0]
    assert set(public) == {"id", "name", "description", "region", "difficulty",
                           "expected_cost", "visibility", "likes_count"}
    refresh = create_refresh_token(str(normal_user.id), normal_user.session_version)
    assert (await client.get(url, headers=auth(refresh))).status_code == 401
    for headers in ({}, auth(admin_token)):
        assert (await client.get(url, headers=headers)).json() == public
    assert (await client.get(url, headers=owner)).json()["notes"] == body["notes"]
    for value in ("friends", "PUBLIC", None):
        assert (await client.put(url, headers=owner, json={"visibility": value})).status_code == 422
    assert (await client.post(f"{url}/submit", headers=owner)).status_code == 200
    reject = f"/api/v1/admin/planned-treks/{plan['id']}/reject"
    assert (await client.post(reject, headers=auth(admin_token))).status_code == 200
    assert (await client.get(f"{base}/public")).json() == []
    assert (await client.get(url)).status_code == 404
    assert (await client.get(url, headers=owner)).json()["status"] == "rejected"
    for method in ("POST", "DELETE"):
        assert (await client.request(method, f"{url}/like", headers=owner)).status_code == 404
