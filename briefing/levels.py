"""What each fan level gets.

A level decides which lookups the agent may use, so the levels differ in the
facts they cover and not only in the wording.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Level:
    reader: str
    brief: str
    lookups: tuple[str, ...]
    sentences: tuple[int, int]


LEVELS = {
    "new": Level(
        reader="someone new to the sport",
        brief=(
            "Say what this race is, tell one story from this circuit, and give one simple "
            "reason to watch the fan's pick. Explain any racing term you use."
        ),
        lookups=("races_held", "stories", "most_wins", "championships"),
        sentences=(3, 5),
    ),
    "casual": Level(
        reader="someone who watches a few races a year",
        brief=(
            "Cover how the fan's pick has been doing lately, where the championship stands, "
            "their record at this circuit, and one famous moment here."
        ),
        lookups=("recent_form", "standings", "driver_record", "constructor_record", "stories"),
        sentences=(4, 6),
    ),
    "die-hard": Level(
        reader="a die-hard fan who knows the basics already",
        brief=(
            "Cover the lap record, milestones the fan's pick is close to, and past title "
            "deciders or winners here. Point out if the race is away from its usual circuit. "
            "Skip anything a regular viewer would know."
        ),
        lookups=(
            "lap_record",
            "next_milestones",
            "driver_record",
            "constructor_record",
            "titles_decided",
            "venues",
            "race_result",
            "retirements",
        ),
        sentences=(5, 8),
    ),
}
