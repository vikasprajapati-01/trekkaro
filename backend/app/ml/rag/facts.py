"""Supported catalogue question types and rules for missing evidence."""
import re

UNSUPPORTED = re.compile(
    r"\b(permits?|visa|gear|packing|equipment|weather|temperature|rain|snowfall|forecast|safe\w*|"
    r"danger\w*|risk\w*|emergenc\w*|health|medic\w*|sick\w*|injur\w*|rescue|dose|oxygen|"
    r"hospital|doctor|insurance|vaccin\w*|medicine|symptom\w*|food|hotel|transport|"
    r"refund\w*|cancel\w*|payments?|discount\w*|earthquake\w*|landslide\w*|avalanche\w*|"
    r"storms?|flood\w*|lightning|snow|acclimati\w*)\b", re.I)
FIELDS = {
    "duration": r"\b(duration|days?|how long|longer|shorter)\b",
    "altitude": r"\b(altitude|elevation|height|how high|higher)\b",
    "region": r"\b(region|where|located|location)\b",
    "season": r"\b(seasons?|best time|when to)\b",
    "difficulty": r"\b(difficulty|difficult|hard|easy|moderate|extreme|harder)\b",
    "inventory": r"\b(price|cost|fee|charge|budget|cheap\w*|how much|available|availability|seats?|departures?|dates?|free)\b|₹",
}
COMPARE = re.compile(r"\b(compare|comparison|versus|vs|difference|than)\b", re.I)
LIMIT = re.compile(r"\b(under|below|up to|at most|less than)\s*(?:₹|rs\.?|inr)?\s*([0-9]+)\s*(days?|inr|rupees)?", re.I)


def requested(question):
    return [key for key, pattern in FIELDS.items() if re.search(pattern, question, re.I)]


def summary(trek, fields, batches):
    values = {
        "duration": f"{trek.duration_days} days",
        "altitude": f"{trek.altitude} m" if trek.altitude is not None else None,
        "region": trek.region,
        "season": trek.season,
        "difficulty": trek.difficulty,
        "inventory": " · ".join(
            f"{b.start_date.isoformat()} — ₹{b.price:.2f} per person, {b.seats_available} seats"
            for b in batches if b.trek_id == trek.id
        ) or "No matching open departures",
    }
    facts = [values[key] for key in fields if values[key]]
    if not facts:
        return None
    missing = [key for key in fields if not values[key]]
    if missing:
        facts.append("Unavailable — " + ", ".join(missing))
    return trek.name + " — " + " · ".join(facts)
