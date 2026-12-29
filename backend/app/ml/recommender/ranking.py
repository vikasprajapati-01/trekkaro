"""Interpretable similarity, using the fields available for each pair."""
import re
from collections import Counter

SEASONS = {"spring", "summer", "autumn", "winter", "monsoon"}


def seasons(value):
    words = set(re.findall(r"[a-z]+", (value or "").casefold()))
    if "fall" in words:
        words.add("autumn")
    return words & SEASONS


def similarity(left, right):
    parts = {}
    weights = {"region": 3, "difficulty": 3, "season": 1, "duration_days": 2, "altitude": 1}
    for key in ("region", "difficulty"):
        a, b = (str(row.get(key) or "").casefold().strip() for row in (left, right))
        if a and b and "unknown" not in (a, b):
            parts[key] = float(a == b)
    a, b = seasons(left["season"]), seasons(right["season"])
    if a and b:
        parts["season"] = len(a & b) / len(a | b)
    for key, span in (("duration_days", 7), ("altitude", 3000)):
        if left[key] is not None and right[key] is not None:
            parts[key] = max(0, 1 - abs(left[key] - right[key]) / span)
    total = sum(weights[key] for key in parts)
    return {key: score * weights[key] / total for key, score in parts.items()}


def recommend(treks, booked, saved, ratings, limit=5):
    """One interaction per trek. A rating overrides earlier intent."""
    seen = booked | saved | set(ratings)
    history = []
    for trek in treks:
        key = trek["id"]
        if key not in seen:
            continue
        weight = ratings[key] - 3 if key in ratings else 2 if key in booked else 1
        if weight:
            history.append((trek, weight))

    def score(candidate):
        contributions = Counter()
        for source, weight in history:
            for key, value in similarity(candidate, source).items():
                contributions[key] += weight * value
        return sum(contributions.values()), contributions

    results = []
    for trek in treks:
        if trek["id"] in seen or not trek["eligible"]:
            continue
        value, parts = score(trek)
        if value > 0:
            feature = parts.most_common(1)[0][0].replace("duration_days", "duration")
            reason = f"Similar {feature} to a trek in your history"
        elif not history and trek["booking_count"]:
            reason = "Popular with other trekkers"
        else:
            reason = "Open for booking"
        results.append((value, trek["booking_count"], dict(trek, reason=reason)))
    results.sort(key=lambda item: (-item[0], -item[1], str(item[2]["id"])))
    return [row for _, _, row in results[:limit]]
