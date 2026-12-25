"""The race weekend a briefing is about."""

import sqlite3
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from briefing.data import DB_PATH
from briefing.history import SOURCE, Fact


@dataclass(frozen=True)
class Weekend:
    """Only what is known before the race: its name, circuit and date."""

    grand_prix: str
    grand_prix_name: str
    circuit: str
    circuit_name: str
    race_day: date
    source: str

    @classmethod
    def find(cls, year: int, grand_prix: str, path: Path = DB_PATH) -> "Weekend":
        db = sqlite3.connect(f"{Path(path).resolve().as_uri()}?mode=ro", uri=True)
        try:
            row = db.execute(
                """SELECT g.full_name, c.id, c.full_name, r.date, r.round
                   FROM race r JOIN grand_prix g ON g.id = r.grand_prix_id
                   JOIN circuit c ON c.id = r.circuit_id
                   WHERE r.year = ? AND r.grand_prix_id = ?""",
                (year, grand_prix),
            ).fetchone()
        finally:
            db.close()
        if row is None:
            raise LookupError(f"No {year} race called {grand_prix!r}")
        name, circuit, circuit_name, day, number = row
        source = f"{SOURCE}/{year}/races/{number:02d}-{grand_prix}"
        return cls(grand_prix, name, circuit, circuit_name, date.fromisoformat(day), source)

    @property
    def fact(self) -> Fact:
        day = f"{self.race_day.day} {self.race_day:%B %Y}"
        text = f"The {self.grand_prix_name} is at {self.circuit_name} on {day}."
        return Fact(f"weekend:{self.race_day}", text, None, (self.source,))
