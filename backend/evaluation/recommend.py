"""Synthetic trip constraints are labels only. No learned models or provider calls."""
import math
import random
from statistics import mean, quantiles
from time import perf_counter_ns

from app.ml.recommender.engine import rank_treks
from app.ml.recommender.ranking import recommend

SEED = 20261228
REGIONS = ("Goa", "Sikkim", "Kashmir", "Kerala", "Uttarakhand", "Ladakh")
LEVELS = ("Easy", "Moderate", "Hard", "Extreme")


def scenarios(cold):
    rng = random.Random(SEED)
    catalogue = [
        dict(id=i, region=rng.choice(REGIONS), difficulty=rng.choice(LEVELS),
             season=rng.choice(["Spring", "Autumn / winter", "Fall", ""]), altitude=rng.randrange(300, 5200),
             duration_days=rng.randint(1, 10), booking_count=rng.randrange(100),
             price=rng.randrange(1500, 14000), eligible=i % 6 != 0)
        for i in range(240)
    ]
    for _ in range(100):
        region = rng.choice(REGIONS)
        level = rng.randrange(4)
        days = rng.randint(4, 10)
        budget = rng.randint(6500, 14000)
        # Historical trips are distinct items from the held-out catalogue.
        history = [
            dict(id=-i, booking_count=0, season=rng.choice(["Spring", "Winter"]),
                 altitude=rng.randrange(300, 5200), region=region if i < 3 else rng.choice(REGIONS),
                 difficulty=LEVELS[level] if i < 3 else rng.choice(LEVELS),
                 duration_days=rng.randint(1, days), eligible=False)
            for i in range(1, 4)
        ]
        relevant = {t["id"] for t in catalogue if t["eligible"] and t["region"] == region
                    and LEVELS.index(t["difficulty"]) <= level and t["duration_days"] <= days
                    and t["price"] <= budget}
        pool = sorted((t for t in catalogue if t["eligible"]), key=lambda t: str(t["id"]))
        args = (pool, set(), set(), {}) if cold else (pool + history, {-1, -3}, {-2}, {-3: 1})
        yield args, relevant


def evaluate(rank, cold):
    measurements, times, covered = [], [], set()
    scenarios_list = list(scenarios(cold))
    rank(*scenarios_list[0][0])
    for args, labels in scenarios_list:
        start = perf_counter_ns()
        rows = rank(*args)
        times.append((perf_counter_ns() - start) / 1e6)
        hits = [t["id"] in labels for t in rows]
        covered.update(t["id"] for t in rows)
        gains = [1 / math.log2(i + 2) for i in range(5)]
        dcg = sum(g for g, hit in zip(gains, hits) if hit)
        measurements.append((sum(hits) / 5, sum(hits) / max(1, len(labels)),
                             dcg / (sum(gains[:len(labels)]) or 1),
                             len({t["region"] for t in rows}), sum(not t["eligible"] for t in rows)))
    metrics = [mean(column) for column in zip(*measurements)]
    timings = quantiles(times, n=100)
    return [round(v, 4) for v in (*metrics, len(covered) / 200, timings[49], timings[94])]


def popularity(rows, booked, saved, ratings):
    return sorted((t for t in rows if t["eligible"]), key=lambda t: -t["booking_count"])[:5]


def original(rows, booked, saved, ratings):
    return rank_treks(rows, booked, saved, set(ratings))


if __name__ == "__main__":
    print("P@5 R@5 NDCG@5 regions violations coverage p50_ms p95_ms")
    for cold in (True, False):
        for rank in (popularity, original, recommend):
            print("cold" if cold else "warm", rank.__name__, evaluate(rank, cold))
