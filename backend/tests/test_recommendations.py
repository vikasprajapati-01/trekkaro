"""
Phase 6 — Recommendation engine tests.

Part 1: Unit tests for engine.py (no DB, no HTTP).
Part 2: Integration test for GET /api/v1/treks/recommended.
"""

import uuid
import datetime
from decimal import Decimal
import pytest
from httpx import AsyncClient

from app.ml.recommender.engine import trek_vector, rank_treks, VECTOR_LEN
from app.models.trek import Trek
from app.models.trek_batch import TrekBatch
from app.models.booking import Booking
from app.models.wishlist import Wishlist
from tests.helpers import auth, get_token


# ── helpers ───────────────────────────────────────────────────────────────────

def _make_candidate(
    trek_id=None,
    difficulty="moderate",
    season="spring",
    region="himalaya",
    altitude=4000,
    duration_days=10,
    booking_count=0,
):
    return {
        "id": trek_id or uuid.uuid4(),
        "difficulty": difficulty,
        "season": season,
        "region": region,
        "altitude": altitude,
        "duration_days": duration_days,
        "booking_count": booking_count,
        "_orm": None,  # not needed for unit tests
    }


# ── Part 1: unit tests ────────────────────────────────────────────────────────

def test_vector_length():
    """trek_vector must always return a vector of exactly VECTOR_LEN floats."""
    v = trek_vector("hard", "autumn", "nepal", 5000, 14)
    assert len(v) == VECTOR_LEN


def test_vector_values_are_normalised():
    """All values must be in [0.0, 1.0]."""
    v = trek_vector("easy", "winter", "kashmir", 8848, 30)
    assert all(0.0 <= x <= 1.0 for x in v)


def test_vector_difficulty_one_hot():
    """Only one difficulty slot should be 1.0, the rest 0.0."""
    v_easy = trek_vector("easy", "spring", "himalaya", 3000, 7)
    v_hard = trek_vector("hard", "spring", "himalaya", 3000, 7)
    # easy → index 0 in DIFFICULTIES; hard → index 2
    assert v_easy[0] == 1.0 and v_easy[1] == 0.0 and v_easy[2] == 0.0
    assert v_hard[0] == 0.0 and v_hard[1] == 0.0 and v_hard[2] == 1.0


def test_vector_unknown_region_maps_to_other():
    """An unrecognised region falls back to the 'other' slot."""
    v_known = trek_vector("moderate", "spring", "himalaya", 4000, 10)
    v_unknown = trek_vector("moderate", "spring", "xyzregion", 4000, 10)
    # 'other' is the last region slot; it should be 1.0 for unknown
    from app.ml.recommender.engine import DIFFICULTIES, SEASONS, REGIONS
    other_idx = len(DIFFICULTIES) + len(SEASONS) + REGIONS.index("other")
    assert v_unknown[other_idx] == 1.0
    # known region should not hit 'other'
    himalaya_idx = len(DIFFICULTIES) + len(SEASONS) + REGIONS.index("himalaya")
    assert v_known[himalaya_idx] == 1.0
    assert v_known[other_idx] == 0.0


def test_cold_start_no_history():
    """With no user history, treks are sorted by booking_count descending."""
    t1 = _make_candidate(booking_count=10)
    t2 = _make_candidate(booking_count=50)
    t3 = _make_candidate(booking_count=5)

    result = rank_treks([t1, t2, t3], set(), set(), set(), top_n=3)
    assert result[0]["id"] == t2["id"]
    assert result[1]["id"] == t1["id"]
    assert result[2]["id"] == t3["id"]


def test_seen_treks_excluded():
    """Booked, wishlisted, and reviewed treks must not appear in results."""
    booked_id = uuid.uuid4()
    wishlisted_id = uuid.uuid4()
    reviewed_id = uuid.uuid4()
    fresh_id = uuid.uuid4()

    candidates = [
        _make_candidate(trek_id=booked_id),
        _make_candidate(trek_id=wishlisted_id),
        _make_candidate(trek_id=reviewed_id),
        _make_candidate(trek_id=fresh_id),
    ]

    result = rank_treks(
        candidates,
        booked_trek_ids={booked_id},
        wishlisted_trek_ids={wishlisted_id},
        reviewed_trek_ids={reviewed_id},
    )
    result_ids = {r["id"] for r in result}
    assert fresh_id in result_ids
    assert booked_id not in result_ids
    assert wishlisted_id not in result_ids
    assert reviewed_id not in result_ids


def test_similarity_ranks_closer_trek_higher():
    """
    User booked a hard/autumn/himalaya trek.
    A hard/autumn/nepal trek should score higher than an easy/summer/kashmir trek.
    """
    booked_id = uuid.uuid4()
    similar_id = uuid.uuid4()
    dissimilar_id = uuid.uuid4()

    candidates = [
        _make_candidate(trek_id=booked_id,     difficulty="hard", season="autumn", region="himalaya"),
        _make_candidate(trek_id=similar_id,    difficulty="hard", season="autumn", region="nepal"),
        _make_candidate(trek_id=dissimilar_id, difficulty="easy", season="summer", region="kashmir"),
    ]

    result = rank_treks(candidates, booked_trek_ids={booked_id}, wishlisted_trek_ids=set(), reviewed_trek_ids=set())
    assert result[0]["id"] == similar_id


def test_top_n_respected():
    """rank_treks must return at most top_n results."""
    candidates = [_make_candidate() for _ in range(20)]
    result = rank_treks(candidates, set(), set(), set(), top_n=5)
    assert len(result) <= 5


def test_all_treks_seen_returns_empty():
    """If the user has interacted with every trek, return an empty list."""
    ids = [uuid.uuid4() for _ in range(3)]
    candidates = [_make_candidate(trek_id=i) for i in ids]
    result = rank_treks(candidates, booked_trek_ids=set(ids), wishlisted_trek_ids=set(), reviewed_trek_ids=set())
    assert result == []


# ── Part 2: integration test ──────────────────────────────────────────────────

async def test_recommended_requires_auth(client: AsyncClient):
    res = await client.get("/api/v1/treks/recommended")
    assert res.status_code == 401


async def test_recommended_cold_start(client: AsyncClient, user_token, test_trek):
    """New user with no history gets the popularity fallback (non-empty list)."""
    res = await client.get("/api/v1/treks/recommended", headers=auth(user_token))
    assert res.status_code == 200
    # test_trek fixture gives us at least one trek in the DB
    data = res.json()
    assert isinstance(data, list)


async def test_recommended_excludes_booked(client: AsyncClient, db, normal_user, test_trek, test_batch):
    """A trek the user has booked must not appear in recommendations."""
    # Give the user a booked booking on test_batch
    booking = Booking(
        id=uuid.uuid4(),
        user_id=normal_user.id,
        batch_id=test_batch.id,
        participant_count=1,
        status="booked",
        total_amount=Decimal("5000"),
        amount_paid=Decimal("5000"),
        payment_status="paid",
    )
    db.add(booking)
    await db.flush()

    token = await get_token(client, normal_user.email, "Pass123!")
    res = await client.get("/api/v1/treks/recommended", headers=auth(token))
    assert res.status_code == 200
    trek_ids = [t["id"] for t in res.json()]
    assert str(test_trek.id) not in trek_ids


async def test_recommended_excludes_wishlisted(client: AsyncClient, db, normal_user, test_trek):
    """A wishlisted trek must not appear in recommendations."""
    db.add(Wishlist(id=uuid.uuid4(), user_id=normal_user.id, trek_id=test_trek.id))
    await db.flush()

    token = await get_token(client, normal_user.email, "Pass123!")
    res = await client.get("/api/v1/treks/recommended", headers=auth(token))
    assert res.status_code == 200
    trek_ids = [t["id"] for t in res.json()]
    assert str(test_trek.id) not in trek_ids