"""The agent's own logic, driven by a scripted stand-in and not by a real model."""

import pytest

from briefing.agent import _PARAMETERS, Call, tools_for, write_briefing
from briefing.levels import LEVELS
from briefing.weekend import Weekend


class Script:
    """Plays back fixed turns and records what the agent sent."""

    def __init__(self, *turns):
        self.turns = list(turns)
        self.received = []

    def start(self, system, prompt, tools):
        self.prompt, self.tools = prompt, tools
        return self.turns.pop(0)

    def reply(self, results):
        self.received.append([result for _, result in results])
        return self.turns.pop(0) if self.turns else []


def submit(*sentences):
    items = [{"text": text, "fact_ids": ids} for text, ids in sentences]
    return [Call("s", "submit_briefing", {"sentences": items})]


@pytest.fixture(scope="module")
def sepang():
    return Weekend.find(2026, "bahrain")


HELD = "races_held:sepang:-:before=2026-10-04"
GOOD = ("Sepang International Circuit has hosted 19 races.", [HELD])
BAD = ("Sepang International Circuit has hosted 20 races.", [HELD])
LOOK_UP = [Call("a", "races_held", {"circuit": "sepang"})]


def test_a_rejected_sentence_can_be_fixed(sepang):
    script = Script(LOOK_UP, submit(BAD), submit(GOOD))
    briefing = write_briefing(script, sepang, "new", driver="max-verstappen")
    assert [s.text for s in briefing.sentences] == [GOOD[0]]
    assert briefing.dropped == ()
    assert "number 20" in script.received[1][0]["rejected"][0]["why"][0]


def test_a_sentence_that_stays_wrong_is_left_out(sepang):
    script = Script(LOOK_UP, *[submit(GOOD, BAD)] * 3)
    briefing = write_briefing(script, sepang, "new", driver="max-verstappen")
    assert [s.text for s in briefing.sentences] == [GOOD[0]]
    assert [s.text for s, _ in briefing.dropped] == [BAD[0]]
    assert BAD[0] not in briefing.to_markdown()


def test_the_briefing_cannot_see_the_race_itself(sepang):
    script = Script(
        [Call("a", "race_result", {"year": 2026, "grand_prix": "bahrain"})], submit(GOOD)
    )
    write_briefing(script, sepang, "die-hard", driver="max-verstappen")
    assert "No 2026 race" in script.received[0][0]["error"]


def test_a_level_cannot_use_another_levels_lookups(sepang):
    script = Script([Call("a", "lap_record", {"circuit": "sepang"})], submit(GOOD))
    write_briefing(script, sepang, "new", driver="max-verstappen")
    assert "not available" in script.received[0][0]["error"]


def test_no_submission_is_an_error(sepang):
    with pytest.raises(RuntimeError):
        write_briefing(Script(LOOK_UP), sepang, "new", driver="max-verstappen")


def test_sources_are_listed(sepang):
    briefing = write_briefing(Script(LOOK_UP, submit(GOOD)), sepang, "new", constructor="red-bull")
    page = briefing.to_markdown()
    assert "hosted 19 races.[1]" in page
    assert "/2017/races/15-malaysia" in page


@pytest.mark.parametrize("level", LEVELS)
def test_every_lookup_offered_exists(level):
    assert set(LEVELS[level].lookups) <= set(_PARAMETERS)
    assert tools_for(level)[-1]["name"] == "submit_briefing"


def test_levels_cover_different_facts():
    new, casual, die_hard = (set(LEVELS[name].lookups) for name in ("new", "casual", "die-hard"))
    assert len(new - casual) >= 3 and len(casual - die_hard) >= 3 and len(die_hard - new) >= 6
