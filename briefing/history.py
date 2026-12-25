"""Look up facts about past races.

Every lookup returns a `Fact`: a plain sentence, the value behind it, and links
to the race files it was counted from. Code does the counting, so the language
model never has to.

Two rules keep the facts honest:

- A race's name and its circuit are separate. The 2026 Bahrain Grand Prix was
  run at Sepang, so it counts towards the Bahrain Grand Prix and towards Sepang,
  but not towards the Bahrain International Circuit.
- `before` hides everything on or after a date. A briefing for a past race can
  then only use what was known at the time. For the same reason, nothing here
  reads F1DB's precomputed career totals, which always include the latest race.
"""

import json
import sqlite3
from collections import Counter
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

from briefing.data import DB_PATH, VERSION

STORIES = Path(__file__).with_name("stories.json")

# Entries that never took the start.
NOT_STARTED = ("DNQ", "DNPQ", "DNS", "DNP", "EX")

MILESTONES = {
    "wins": (1, 5, 10, 25, 50, 75, 100, 125, 150),
    "podiums": (1, 10, 25, 50, 75, 100, 125, 150, 175, 200, 225, 250),
    "poles": (1, 5, 10, 25, 50, 75, 100, 125, 150),
    "starts": tuple(range(50, 601, 50)),
}

SOURCE = f"https://github.com/f1db/f1db/tree/{VERSION}/src/data/seasons"


@dataclass(frozen=True)
class Fact:
    id: str
    text: str
    value: Any
    sources: tuple[str, ...] = field(default=())


class RaceHistory:
    def __init__(self, before: date | None = None, path: Path = DB_PATH):
        if not Path(path).exists():
            raise FileNotFoundError(f"{path} is missing. Run `python -m briefing.data` first.")
        self.before = (before or date.max).isoformat()
        self._db = sqlite3.connect(f"{Path(path).resolve().as_uri()}?mode=ro", uri=True)
        self._db.row_factory = sqlite3.Row

    # Lookups about a circuit or a Grand Prix

    def races_held(self, *, circuit: str | None = None, grand_prix: str | None = None) -> Fact:
        """How many races a circuit or a Grand Prix has had, with the first and last year."""
        races = self._races(circuit, grand_prix)
        place = self._place(circuit, grand_prix)
        value = {"count": len(races)}
        text = f"No championship race has been held for {place}."
        if races:
            value |= {"first": races[0]["year"], "last": races[-1]["year"]}
            text = (
                f"{place} has had {_count(len(races), 'championship race')}, "
                f"the first in {value['first']} and the latest in {value['last']}."
            )
        return self._fact("races_held", (circuit, grand_prix), text, value, races)

    def venues(self, grand_prix: str) -> Fact:
        """Which circuits have hosted a Grand Prix, and how often."""
        races = self._races(None, grand_prix)
        value = dict(Counter(race["circuit_name"] for race in races).most_common())
        listed = ", ".join(f"{name} ({count})" for name, count in value.items())
        text = f"{self._place(None, grand_prix)} has been run at: {listed or 'no circuit yet'}."
        return self._fact("venues", (grand_prix,), text, value, races)

    def most_wins(
        self, by: str, *, circuit: str | None = None, grand_prix: str | None = None
    ) -> Fact:
        """Win counts at a circuit or Grand Prix, by "driver" or "constructor"."""
        if by not in ("driver", "constructor"):
            raise ValueError("by must be 'driver' or 'constructor'")
        races = self._races(circuit, grand_prix)
        # A set per race, because two drivers sharing a car could both be winners.
        value: Counter = Counter()
        for race in races:
            value.update({row[f"{by}_name"] for row in self._results(race) if _won(row)})
        place = self._place(circuit, grand_prix)
        text = f"Nobody has won at {place} yet."
        if value:
            top = value.most_common(1)[0][1]
            leaders = sorted(name for name, wins in value.items() if wins == top)
            verb = "has" if len(leaders) == 1 else "have each"
            text = f"{_join(leaders)} {verb} {_count(top, 'win')} at {place}, the most of any {by}."
        return self._fact(
            f"most_wins_{by}", (circuit, grand_prix), text, dict(value.most_common()), races
        )

    def lap_record(self, circuit: str) -> Fact:
        """The fastest race lap on the layout used at a circuit's latest race."""
        races = self._races(circuit, None)
        layout = races[-1]["circuit_layout_id"] if races else None
        races = [race for race in races if race["circuit_layout_id"] == layout]
        best = self._db.execute(
            f"""SELECT f.time, f.race_id, d.name FROM fastest_lap f
                JOIN driver d ON d.id = f.driver_id
                WHERE f.time_millis IS NOT NULL AND f.race_id IN ({_marks(races)})
                ORDER BY f.time_millis LIMIT 1""",
            [race["id"] for race in races],
        ).fetchone()
        place = self._place(circuit, None)
        if best is None:
            text = f"No race lap times are recorded for {place}."
            return self._fact("lap_record", (circuit,), text, None, [])
        race = next(race for race in races if race["id"] == best["race_id"])
        value = {"time": best["time"], "driver": best["name"], "year": race["year"]}
        text = (
            f"The fastest race lap on the current layout of {place} is {best['time']}, "
            f"set by {best['name']} in {race['year']}."
        )
        return self._fact("lap_record", (circuit,), text, value, [race])

    def titles_decided(self, circuit: str) -> Fact:
        """Seasons in which the drivers' title was decided at a circuit."""
        races = [r for r in self._races(circuit, None) if r["drivers_championship_decider"]]
        value = [race["year"] for race in races]
        place = self._place(circuit, None)
        text = f"The drivers' title has never been decided at {place}."
        if value:
            years = _join([str(year) for year in value])
            text = f"The drivers' title was decided at {place} in {years}."
        return self._fact("titles_decided", (circuit,), text, value, races)

    def stories(self, circuit: str) -> Fact:
        """Famous moments at a circuit, from the hand-picked list in stories.json."""
        name = self._name("circuit", circuit, "full_name")
        found = [
            story
            for story in json.loads(STORIES.read_text(encoding="utf-8"))
            if story["circuit"] == circuit and story["date"] < self.before
        ]
        text = " ".join(story["text"] for story in found) or f"No stories are listed for {name}."
        sources = tuple(story["source"] for story in found)
        return Fact(self._id("stories", (circuit,)), text, [s["title"] for s in found], sources)

    # Lookups about one race

    def race_result(self, year: int, grand_prix: str) -> Fact:
        """Venue, pole and podium of one race."""
        race = self._race(year, grand_prix)
        rows = self._results(race)
        winners = [row["driver_name"] for row in rows if _won(row)]
        others = [row["driver_name"] for row in rows if row["position_number"] in (2, 3)]
        poles = [row["driver_name"] for row in rows if row["pole_position"]]
        value = {"circuit": race["circuit_name"], "pole": poles, "podium": winners + others}
        text = (
            f"The {year} {race['grand_prix_name']}, run at {race['circuit_name']}, was won by "
            f"{_join(winners)}, ahead of {_join(others)}. Pole: {_join(poles) or 'not recorded'}."
        )
        return self._fact("race_result", (str(year), grand_prix), text, value, [race])

    def retirements(self, year: int, grand_prix: str) -> Fact:
        """Who failed to finish one race, and the recorded reason."""
        race = self._race(year, grand_prix)
        value = {
            row["driver_name"]: row["reason_retired"] or "not recorded"
            for row in self._results(race)
            if row["position_text"] == "DNF" or (row["position_number"] and row["reason_retired"])
        }
        listed = ", ".join(f"{name} ({reason.lower()})" for name, reason in value.items())
        text = f"Retirements in the {year} {race['grand_prix_name']}: {listed or 'none'}."
        return self._fact("retirements", (str(year), grand_prix), text, value, [race])

    # Lookups about a driver or a constructor

    def driver_record(
        self, driver: str, *, circuit: str | None = None, grand_prix: str | None = None
    ) -> Fact:
        """Starts, wins, podiums and poles: career, at a circuit, or at a Grand Prix."""
        return self._record("driver", driver, circuit, grand_prix)

    def constructor_record(
        self, constructor: str, *, circuit: str | None = None, grand_prix: str | None = None
    ) -> Fact:
        """The same for a constructor. Earlier names of a team are not included."""
        return self._record("constructor", constructor, circuit, grand_prix)

    def championships(self, driver: str) -> Fact:
        """Seasons in which a driver had won the title by the cut-off date."""
        name = self._name("driver", driver)
        rows = self._db.execute(
            """SELECT r.*, g.full_name AS grand_prix_name FROM race_driver_standing s
               JOIN race r ON r.id = s.race_id JOIN grand_prix g ON g.id = r.grand_prix_id
               WHERE s.driver_id = ? AND s.championship_won AND r.date < ?
               ORDER BY r.date""",
            (driver, self.before),
        ).fetchall()
        # Keep the race where each title was won, not the ones after it.
        clinched = {row["year"]: row for row in reversed(rows)}
        value = sorted(clinched)
        titles = _count(len(value), "drivers' title")
        text = f"{name} has won {titles}"
        text += f": {_join([str(year) for year in value])}." if value else "."
        races = [clinched[year] for year in value]
        return self._fact("championships", (driver,), text, value, races)

    def recent_form(
        self, *, driver: str | None = None, constructor: str | None = None, races: int = 5
    ) -> Fact:
        """The latest results of a driver or a constructor, newest first."""
        if (driver is None) == (constructor is None):
            raise ValueError("Give either a driver or a constructor, not both")
        kind, key = ("driver", driver) if driver else ("constructor", constructor)
        by_race: dict[int, list[sqlite3.Row]] = {}
        for row in self._entries(kind, key, None, None):
            if _started(row):
                by_race.setdefault(row["id"], []).append(row)
        latest = list(by_race.values())[-races:][::-1]
        value = [
            {
                "year": rows[0]["year"],
                "race": rows[0]["grand_prix_name"],
                "results": [row["position_text"] for row in rows],
            }
            for rows in latest
        ]
        listed = ", ".join(f"{_join(v['results'])} ({v['race']} {v['year']})" for v in value)
        name = self._name(kind, key)
        text = f"Latest results for {name}, newest first: {listed or 'none'}."
        rows = [rows[0] for rows in latest]
        return self._fact(f"recent_form_{kind}", (key, str(races)), text, value, rows)

    def next_milestones(self, driver: str) -> Fact:
        """How far a driver is from the next round number of wins, podiums, poles and starts."""
        record = self.driver_record(driver)
        value = {}
        for stat, targets in MILESTONES.items():
            target = next((t for t in targets if t > record.value[stat]), None)
            if target:
                value[stat] = {
                    "now": record.value[stat],
                    "target": target,
                    "needed": target - record.value[stat],
                }
        listed = ", ".join(
            f"{v['needed']} more for {_count(v['target'], stat.removesuffix('s'))}"
            for stat, v in value.items()
        )
        text = f"{self._name('driver', driver)} needs: {listed}."
        return Fact(self._id("next_milestones", (driver,)), text, value, record.sources)

    def standings(self, by: str = "driver") -> Fact:
        """The "driver" or "constructor" championship after the latest race."""
        if by not in ("driver", "constructor"):
            raise ValueError("by must be 'driver' or 'constructor'")
        race = self._db.execute(
            f"""SELECT r.*, g.full_name AS grand_prix_name FROM race r
               JOIN grand_prix g ON g.id = r.grand_prix_id
               WHERE r.date < ? AND r.id IN (SELECT race_id FROM race_{by}_standing)
               ORDER BY r.date DESC LIMIT 1""",
            (self.before,),
        ).fetchone()
        if race is None:
            return self._fact("standings", (by,), "No standings exist yet.", [], [])
        value = [
            dict(row)
            for row in self._db.execute(
                f"""SELECT s.position_number AS position, d.name AS {by}, s.points
                   FROM race_{by}_standing s JOIN {by} d ON d.id = s.{by}_id
                   WHERE s.race_id = ? ORDER BY s.position_display_order""",
                (race["id"],),
            )
        ]
        listed = ", ".join(f"{row[by]} {row['points']:g}" for row in value[:3])
        after = f"{race['year']} {race['grand_prix_name']}"
        text = f"Top three {by}s in the championship after the {after}: {listed}."
        return self._fact("standings", (by,), text, value, [race])

    # Shared helpers

    def _races(self, circuit: str | None, grand_prix: str | None) -> list[sqlite3.Row]:
        if (circuit is None) == (grand_prix is None):
            raise ValueError("Give either a circuit or a grand_prix, not both")
        self._place(circuit, grand_prix)
        column, key = ("circuit_id", circuit) if circuit else ("grand_prix_id", grand_prix)
        return self._db.execute(
            f"""SELECT r.*, c.full_name AS circuit_name, g.full_name AS grand_prix_name
                FROM race r JOIN circuit c ON c.id = r.circuit_id
                JOIN grand_prix g ON g.id = r.grand_prix_id
                WHERE r.{column} = ? AND r.date < ? ORDER BY r.date""",
            (key, self.before),
        ).fetchall()

    def _race(self, year: int, grand_prix: str) -> sqlite3.Row:
        for race in self._races(None, grand_prix):
            if race["year"] == year:
                return race
        raise LookupError(f"No {year} race for {grand_prix!r} before {self.before}")

    def _results(self, race: sqlite3.Row) -> list[sqlite3.Row]:
        return self._db.execute(
            """SELECT rr.*, d.name AS driver_name, c.name AS constructor_name
               FROM race_result rr JOIN driver d ON d.id = rr.driver_id
               JOIN constructor c ON c.id = rr.constructor_id
               WHERE rr.race_id = ? ORDER BY rr.position_display_order""",
            (race["id"],),
        ).fetchall()

    def _entries(
        self, kind: str, key: str, circuit: str | None, grand_prix: str | None
    ) -> list[sqlite3.Row]:
        self._name(kind, key)
        return self._db.execute(
            f"""SELECT rr.position_number, rr.position_text, rr.pole_position,
                       r.id, r.year, r.round, r.date, r.grand_prix_id,
                       g.full_name AS grand_prix_name
                FROM race_result rr JOIN race r ON r.id = rr.race_id
                JOIN grand_prix g ON g.id = r.grand_prix_id
                WHERE rr.{kind}_id = ? AND r.date < ?
                  AND (? IS NULL OR r.circuit_id = ?) AND (? IS NULL OR r.grand_prix_id = ?)
                ORDER BY r.date""",
            (key, self.before, circuit, circuit, grand_prix, grand_prix),
        ).fetchall()

    def _record(self, kind: str, key: str, circuit: str | None, grand_prix: str | None) -> Fact:
        name = self._name(kind, key)
        where = ""
        if circuit or grand_prix:
            if circuit and grand_prix:
                raise ValueError("Give either a circuit or a grand_prix, not both")
            where = f" at {self._place(circuit, grand_prix)}"
        rows = self._entries(kind, key, circuit, grand_prix)
        # Count races, not entries: a constructor runs two cars. A pole still counts
        # when the car then failed to start, as Leclerc's did at Monaco in 2021.
        rows = [row for row in rows if _started(row) or row["pole_position"]]
        value = {
            "starts": len({r["id"] for r in rows if _started(r)}),
            "wins": len({r["id"] for r in rows if _won(r)}),
            "podiums": len({r["id"] for r in rows if (r["position_number"] or 99) <= 3}),
            "poles": len({r["id"] for r in rows if r["pole_position"]}),
        }
        podiums = "podium" if kind == "driver" else "race with a podium"
        text = (
            f"{name}{where}: {_count(value['starts'], 'race start')}, "
            f"{_count(value['wins'], 'win')}, {_count(value['podiums'], podiums)}, "
            f"{_count(value['poles'], 'pole')}."
        )
        return self._fact(f"{kind}_record", (key, circuit, grand_prix), text, value, rows)

    def _place(self, circuit: str | None, grand_prix: str | None) -> str:
        if circuit:
            return self._name("circuit", circuit, "full_name")
        return f"the {self._name('grand_prix', grand_prix, 'full_name')}"

    def _name(self, table: str, key: str, column: str = "name") -> str:
        row = self._db.execute(f"SELECT {column} FROM {table} WHERE id = ?", (key,)).fetchone()
        if row is None:
            raise LookupError(f"Unknown {table}: {key!r}")
        return row[0]

    def _id(self, name: str, args: tuple[str | None, ...]) -> str:
        return ":".join([name, *(arg or "-" for arg in args), f"before={self.before}"])

    def _fact(self, name: str, args: tuple, text: str, value: Any, races: list) -> Fact:
        sources = dict.fromkeys(
            f"{SOURCE}/{r['year']}/races/{r['round']:02d}-{r['grand_prix_id']}" for r in races
        )
        return Fact(self._id(name, args), text[0].upper() + text[1:], value, tuple(sources))


def _won(row: sqlite3.Row) -> bool:
    return row["position_number"] == 1


def _started(row: sqlite3.Row) -> bool:
    return row["position_text"] not in NOT_STARTED


def _marks(items) -> str:
    return ", ".join("?" for _ in items)


def _count(number: int, noun: str) -> str:
    if number == 1:
        return f"1 {noun}"
    plural = noun.replace("race with", "races with") if "race with" in noun else f"{noun}s"
    return f"{number} {plural}"


def _join(items: list[str]) -> str:
    if len(items) < 2:
        return "".join(items)
    return f"{', '.join(items[:-1])} and {items[-1]}"
