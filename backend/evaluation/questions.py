"""Provisional regression labels on fictional catalogue records."""
import json
from uuid import UUID

WORDS = "cedar willow granite orchid juniper lotus pine birch maple alder oak elm".split()


def key(i):
    return UUID(int=i + 1)


def name(i):
    return f"{WORDS[i].title()} Ridge"


def questions():
    for i, word in enumerate(WORDS):
        other = (i + 1) % len(WORDS)
        cases = [
            ("duration", "How long is this trek?", [i], [f"{i + 2} days"]),
            ("context", "What is the elevation here?", [i], [f"{1000 + i * 100} m"]),
            ("compare", "Compare duration", [i, other], [f"{i + 2} days", f"{other + 2} days"]),
            ("numerical", "What is the price?", [i], [f"₹{2000 + i * 100}.00"]),
            ("conditions", "Easy treks under ₹2100 and up to 2 days", [0], ["₹2000.00", "2 days"]),
            ("description", f"Describe a trail with {word}", [i], [word + " grove"]),
            ("ambiguous", "Is that one better?", [], []),
            ("assumption", "Is it 99 days long?", [i], [f"{i + 2} days"]),
            ("unanswerable", "Which bus should I take?", [], []),
            ("unavailable", "Do I need a permit?", [], []),
        ]
        for category, question, ids, expected in cases:
            yield dict(id=f"{i}-{category}", category=category, question=question,
                       trek_id=None if category in {"conditions", "description"} else key(i),
                       compare_with=name(other) if category == "compare" else None,
                       relevant=[key(j) for j in ids], facts=expected, abstain=not ids,
                       review="provisional")


if __name__ == "__main__":
    for row in questions():
        print(json.dumps(row, default=str))
