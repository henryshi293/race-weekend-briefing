"""The 20 answers in questions.json were read from the linked pages, not from F1DB."""

import json
from datetime import date
from pathlib import Path

import pytest

from briefing.history import RaceHistory

QUESTIONS = json.loads((Path(__file__).parent / "questions.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("q", QUESTIONS, ids=lambda q: f"{q['id']:02d}-{q['lookup']}")
def test_answer_matches_the_outside_source(q):
    fact = getattr(RaceHistory(before=date.fromisoformat(q["before"])), q["lookup"])(**q["args"])
    expected = q["expect"]
    if q["lookup"] == "retirements":
        # Sources word the reasons differently, so only the names are compared.
        assert sorted(fact.value) == expected
    elif q["lookup"] == "championships":
        assert len(fact.value) == expected
    elif q["lookup"] == "standings":
        assert [[row["driver"], row["points"]] for row in fact.value[:5]] == expected
    elif q["lookup"] in ("venues", "race_result", "lap_record", "races_held"):
        assert fact.value == expected
    elif q["lookup"] == "most_wins":
        lowest = min(expected.values())
        assert {name: n for name, n in fact.value.items() if n >= lowest} == expected
    else:
        assert {key: fact.value[key] for key in expected} == expected


def test_there_are_twenty_questions():
    assert len(QUESTIONS) == 20
