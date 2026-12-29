from app.ml.recommender.ranking import recommend, seasons, similarity


def trek(key, region="Goa", eligible=True):
    return dict(id=key, region=region, eligible=eligible, season=None, altitude=None,
                difficulty="Extreme", duration_days=4, booking_count=2)


def test_negative_review_supersedes_booking():
    candidates = [trek(1), trek(2), trek(3, "Kerala"), trek(4, "Kerala", False)]
    assert [r["id"] for r in recommend(candidates, {1}, {1}, {1: 1})] == [3, 2]
    assert recommend(candidates, {1}, set(), {})[0]["id"] == 2


def test_missing_and_mixed_values():
    assert seasons("Fall / WINTER") == {"autumn", "winter"}
    parts = similarity(trek(1), trek(2, "Kerala"))
    assert parts["difficulty"] > 0 and parts["region"] == 0
    assert "altitude" not in parts and "season" not in parts
