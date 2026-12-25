from datetime import date

import pytest

from briefing.history import RaceHistory

BAHRAIN_2026 = date(2026, 10, 4)


@pytest.fixture(scope="module")
def history():
    return RaceHistory()


@pytest.mark.parametrize("kind", ["driver", "constructor"])
def test_counts_match_the_published_career_totals(history, db, kind):
    """F1DB's own totals are never read by the lookups, so they make a fair check."""
    podiums = "total_podiums" if kind == "driver" else "total_podium_races"
    totals = db.execute(
        f"SELECT id, total_race_starts, total_race_wins, {podiums}, total_pole_positions FROM {kind}"
    ).fetchall()
    record = getattr(history, f"{kind}_record")
    wrong = {}
    for key, *expected in totals:
        found = list(record(key).value.values())
        if found != expected:
            wrong[key] = (found, expected)
    assert wrong == {}


def test_title_counts_match_the_published_totals(history, db):
    totals = db.execute("SELECT id, total_championship_wins FROM driver").fetchall()
    wrong = [key for key, titles in totals if len(history.championships(key).value) != titles]
    assert wrong == []


def test_sepang_is_not_the_bahrain_circuit(history):
    at_circuit = history.races_held(circuit="bahrain")
    assert at_circuit.value["last"] == 2025
    assert not any("/2026/" in source for source in at_circuit.sources)
    assert history.races_held(grand_prix="bahrain").value["last"] == 2026
    assert history.lap_record("bahrain").value["year"] != 2026


def test_the_cutoff_hides_the_race_itself():
    before = RaceHistory(before=BAHRAIN_2026)
    assert before.races_held(circuit="sepang").value["last"] == 2017
    assert before.driver_record("max-verstappen", grand_prix="bahrain").value["wins"] == 2
    assert "Azerbaijan" in before.standings().text
    with pytest.raises(LookupError):
        before.race_result(2026, "bahrain")


def test_every_fact_links_to_the_races_behind_it(history):
    fact = history.race_result(2026, "bahrain")
    assert len(fact.sources) == 1
    assert fact.sources[0].endswith("/seasons/2026/races/16-bahrain")
    assert "Sepang" in fact.text


def test_a_shared_win_names_both_drivers(history):
    fact = history.race_result(1957, "great-britain")
    assert "won by Tony Brooks and Stirling Moss" in fact.text


def test_a_new_circuit_has_no_history():
    before = RaceHistory(before=date(2026, 9, 13))
    assert before.races_held(circuit="madring").value == {"count": 0}
    assert before.lap_record("madring").value is None
    assert "Nobody has won" in before.most_wins("driver", circuit="madring").text


def test_unknown_or_ambiguous_places_are_refused(history):
    with pytest.raises(LookupError):
        history.races_held(circuit="atlantis")
    with pytest.raises(LookupError):
        history.driver_record("nobody")
    with pytest.raises(ValueError):
        history.races_held(circuit="bahrain", grand_prix="bahrain")


def test_milestones_count_up_to_the_next_round_number():
    fact = RaceHistory(before=date(2026, 9, 7)).next_milestones("charles-leclerc")
    assert "1 more for 10 wins" in fact.text


def test_form_and_standings_work_for_teams_too():
    history = RaceHistory(before=BAHRAIN_2026)
    form = history.recent_form(constructor="ferrari")
    assert len(form.value) == 5
    assert all(len(race["results"]) <= 2 for race in form.value)
    assert history.standings("constructor").value[0]["constructor"] == "Mercedes"


def test_stories_belong_to_a_circuit_and_respect_the_cutoff():
    assert "Grosjean" in RaceHistory().stories("bahrain").text
    assert "Grosjean" not in RaceHistory(before=date(2020, 11, 29)).stories("bahrain").text
    assert RaceHistory().stories("sepang").value == []
