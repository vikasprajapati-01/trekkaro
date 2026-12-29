"""Local diagnostics. Time is reported, never used as a pass condition."""
from statistics import median
from time import perf_counter
from uuid import uuid4

from sqlalchemy import text

from app.core import cache
from app.core.booking_rules import next_start_date
from app.main import app
from app.models.trek import Trek
from app.models.trek_batch import TrekBatch


async def test_catalogue_costs(db, client, capsys):
    treks = [Trek(id=uuid4(), name=f"Trail {i:03}", region="Local", difficulty="Easy",
                  duration_days=1, description="Fixture") for i in range(100)]
    db.add_all(treks)
    await db.flush()
    day = next_start_date()
    db.add_all([TrekBatch(trek_id=t.id, price=1500, start_date=day, end_date=day,
                          seats_total=4, seats_available=4) for t in treks])
    await db.flush()
    trek_id = treks[0].id
    db.expunge_all()
    plan = await db.scalar(text(
        "EXPLAIN (ANALYZE, FORMAT JSON) SELECT id FROM trek_batches "
        "WHERE trek_id=:key AND start_date >= :day ORDER BY start_date"
    ), {"key": trek_id, "day": day})
    import json
    if isinstance(plan, str):
        plan = json.loads(plan)
    node = plan[0]["Plan"]
    key = f"trek:metadata:{trek_id}"
    detail = f"/api/v1/treks/{trek_id}"
    times = {"catalogue": [], "miss": [], "hit": []}
    async with app.router.lifespan_context(app):
        for i in range(21):
            for mode in times:
                if mode == "miss":
                    await cache.cache_delete(key)
                url = "/api/v1/treks/?available=true&limit=12" if mode == "catalogue" else detail
                start = perf_counter()
                response = await client.get(url)
                ms = (perf_counter() - start) * 1000
                assert response.status_code == 200
                if mode == "catalogue":
                    assert len(response.json()) == 12 and response.headers["X-Total-Count"] == "100"
                else:
                    assert response.json()["batches"][0]["seats_available"] == 4
                    assert await cache.cache_get(key)
                if i:
                    times[mode].append(ms)
        await cache.cache_delete(key)
    with capsys.disabled():
        print("Benchmark detail plan", node["Node Type"], node.get("Index Name", ""),
              "execution ms", plan[0]["Execution Time"])
        for mode, values in times.items():
            print(f"Benchmark {mode} n=20 median_ms={median(values):.3f} "
                  f"range={min(values):.3f}-{max(values):.3f}", flush=True)
