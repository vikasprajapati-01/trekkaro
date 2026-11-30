"""
Content-based recommendation engine.

How it works:
- Each trek is encoded as a fixed-length float vector:
    [one-hot difficulty (3)] + [one-hot season (4)] + [one-hot region (top N)]
    + [normalised altitude] + [normalised duration_days]
- The user's profile vector is the mean of vectors for treks they've booked,
  wishlisted, or reviewed. Booked treks count twice (stronger signal).
- Cosine similarity is computed between the profile vector and every other trek.
- Cold-start (no history): fall back to booking-count popularity.
"""

from __future__ import annotations
import math
from typing import Sequence

# ── vocabulary ───────────────────────────────────────────────────────────────

DIFFICULTIES = ["easy", "moderate", "hard"]
SEASONS = ["spring", "summer", "autumn", "winter"]
# Extend this list as more regions are added to the DB.
REGIONS = [
    "himalaya", "nepal", "uttarakhand", "himachal pradesh",
    "kashmir", "sikkim", "other",
]

VECTOR_LEN = len(DIFFICULTIES) + len(SEASONS) + len(REGIONS) + 2  # +altitude +duration


# ── vector helpers ───────────────────────────────────────────────────────────

def _one_hot(value: str, vocab: list[str]) -> list[float]:
    v = value.lower().strip()
    return [1.0 if v == cat else 0.0 for cat in vocab]


def _region_slot(value: str) -> list[float]:
    """Map a region string to the REGIONS vocab, falling back to 'other'."""
    v = value.lower().strip()
    if v in REGIONS:
        return _one_hot(v, REGIONS)
    # partial match — e.g. "Himalayan Nepal" hits "himalaya"
    for r in REGIONS[:-1]:  # skip 'other'
        if r in v:
            return _one_hot(r, REGIONS)
    return _one_hot("other", REGIONS)


def trek_vector(
    difficulty: str,
    season: str,
    region: str,
    altitude: int,
    duration_days: int,
    *,
    alt_max: float = 8848.0,
    dur_max: float = 30.0,
) -> list[float]:
    """Return a normalised feature vector for one trek."""
    return (
        _one_hot(difficulty, DIFFICULTIES)
        + _one_hot(season, SEASONS)
        + _region_slot(region)
        + [min(altitude / alt_max, 1.0)]
        + [min(duration_days / dur_max, 1.0)]
    )


def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    mag_a = math.sqrt(sum(x * x for x in a))
    mag_b = math.sqrt(sum(x * x for x in b))
    if mag_a == 0 or mag_b == 0:
        return 0.0
    return dot / (mag_a * mag_b)


def _mean_vector(vectors: list[list[float]]) -> list[float] | None:
    if not vectors:
        return None
    n = len(vectors)
    return [sum(v[i] for v in vectors) / n for i in range(VECTOR_LEN)]


# ── public API ───────────────────────────────────────────────────────────────

def rank_treks(
    candidate_treks: list[dict],       # list of trek dicts with the fields below
    booked_trek_ids: set,              # UUIDs of treks the user has booked
    wishlisted_trek_ids: set,          # UUIDs of treks the user has wishlisted
    reviewed_trek_ids: set,            # UUIDs of treks the user has reviewed
    top_n: int = 5,
) -> list[dict]:
    """
    Return up to top_n treks the user hasn't interacted with, ranked by score.

    Each dict in candidate_treks must have:
        id, difficulty, season, region, altitude, duration_days, booking_count
    """
    # Already-seen trek IDs — exclude from recommendations
    seen = booked_trek_ids | wishlisted_trek_ids | reviewed_trek_ids

    # Build profile vector from history (booked counts double)
    history_vectors: list[list[float]] = []
    for t in candidate_treks:
        if t["id"] in booked_trek_ids:
            vec = trek_vector(t["difficulty"], t["season"], t["region"],
                              t["altitude"], t["duration_days"])
            history_vectors.extend([vec, vec])   # weight ×2
        elif t["id"] in wishlisted_trek_ids or t["id"] in reviewed_trek_ids:
            vec = trek_vector(t["difficulty"], t["season"], t["region"],
                              t["altitude"], t["duration_days"])
            history_vectors.append(vec)

    profile = _mean_vector(history_vectors)
    unseen = [t for t in candidate_treks if t["id"] not in seen]

    if profile is None:
        # Cold-start: sort by booking_count descending
        unseen.sort(key=lambda t: t["booking_count"], reverse=True)
        return unseen[:top_n]

    # Score every unseen trek by cosine similarity to the profile
    scored = [
        (t, _cosine(
            profile,
            trek_vector(t["difficulty"], t["season"], t["region"],
                        t["altitude"], t["duration_days"])
        ))
        for t in unseen
    ]
    scored.sort(key=lambda x: x[1], reverse=True)
    return [t for t, _ in scored[:top_n]]