"""Write a race briefing for one fan.

The model chooses which lookups to run, from those its fan level allows, and
submits sentences that each cite the facts they use. The checker then tests every
sentence. The model gets a chance to fix the ones that fail, and any that still
fail are left out.
"""

import json
import sqlite3
from dataclasses import dataclass
from typing import Any, Protocol

from briefing.checker import Sentence, name_words, problems
from briefing.data import DB_PATH
from briefing.history import Fact, RaceHistory
from briefing.levels import LEVELS
from briefing.weekend import Weekend

MAX_TURNS = 12
MAX_REPAIRS = 2

SYSTEM = """You write short briefings before a motorsport race weekend.

Rules:
- Never state anything from memory. Use the lookup tools, and write only what they return.
- Every sentence must cite the ids of the facts it uses.
- Names, numbers and claims such as "first" or "most" must appear in the cited facts.
- The race has not happened yet. Do not predict its result.
- A race's name and its circuit are different things. Do not mix up their records.
- Write plain, friendly sentences. Do not use headings or lists.

Look up what you need, then call submit_briefing once with the whole briefing."""


@dataclass(frozen=True)
class Call:
    id: str
    name: str
    args: dict[str, Any]


class Model(Protocol):
    def start(self, system: str, prompt: str, tools: list[dict]) -> list[Call]: ...

    def reply(self, results: list[tuple[Call, dict]]) -> list[Call]: ...


@dataclass(frozen=True)
class Briefing:
    weekend: Weekend
    level: str
    pick: str
    sentences: tuple[Sentence, ...]
    facts: dict[str, Fact]
    dropped: tuple[tuple[Sentence, tuple[str, ...]], ...]

    def to_markdown(self) -> str:
        cited = list(dict.fromkeys(f for sentence in self.sentences for f in sentence.facts))
        number = {fact_id: index for index, fact_id in enumerate(cited, start=1)}
        body = " ".join(
            sentence.text + "".join(f"[{number[fact_id]}]" for fact_id in sentence.facts)
            for sentence in self.sentences
        )
        lines = [f"# {self.weekend.grand_prix_name}, {self.weekend.race_day.year}", "", body, ""]
        lines += ["## Sources", ""]
        for fact_id in cited:
            fact = self.facts[fact_id]
            links = ", ".join(f"[{i}]({url})" for i, url in enumerate(fact.sources[-3:], start=1))
            more = len(fact.sources) - 3
            extra = f" and {more} earlier" if more > 0 else ""
            lines.append(f"{number[fact_id]}. {fact.text} Source: {links or 'none'}{extra}.")
        return "\n".join(lines) + "\n"


def write_briefing(
    model: Model,
    weekend: Weekend,
    level: str,
    *,
    driver: str | None = None,
    constructor: str | None = None,
) -> Briefing:
    """Write one briefing, using only what was known before race day."""
    if (driver is None) == (constructor is None):
        raise ValueError("Pick either a driver or a constructor")
    settings = LEVELS[level]
    history = RaceHistory(before=weekend.race_day)
    kind, pick = ("driver", driver) if driver else ("constructor", constructor)
    pick_name = _all_names(kind).get(pick)
    if pick_name is None:
        raise LookupError(f"Unknown {kind}: {pick!r}")

    names = name_words(
        [
            name
            for table in ("driver", "constructor", "circuit")
            for name in _all_names(table).values()
        ]
    )
    facts = {weekend.fact.id: weekend.fact}
    low, high = settings.sentences
    prompt = (
        f"Reader: {settings.reader}. Their favourite {kind} is {pick_name} (id: {pick}).\n"
        f"Race: {weekend.fact.text} Fact id: {weekend.fact.id}\n"
        f"Circuit id: {weekend.circuit}. Grand Prix id: {weekend.grand_prix}.\n"
        f"What to cover: {settings.brief}\n"
        f"Length: {low} to {high} sentences."
    )
    calls = model.start(SYSTEM, prompt, tools_for(level))
    passed: list[Sentence] = []
    failed: list[tuple[Sentence, tuple[str, ...]]] = []
    repairs = 0
    submitted = False
    for _ in range(MAX_TURNS):
        if not calls:
            break
        results = []
        done = False
        for call in calls:
            if call.name != "submit_briefing":
                results.append((call, _look_up(history, settings.lookups, call, facts)))
                continue
            try:
                sentences = [
                    Sentence(str(item["text"]).strip(), tuple(item["fact_ids"]))
                    for item in call.args["sentences"]
                ]
            except (KeyError, TypeError) as error:
                results.append((call, {"error": f"Malformed briefing: {error!r}"}))
                continue
            submitted = True
            checked = [(s, tuple(problems(s, facts, names))) for s in sentences]
            passed = [s for s, why in checked if not why]
            failed = [(s, why) for s, why in checked if why]
            done = not failed or repairs == MAX_REPAIRS
            repairs += 1
            results.append((call, {"rejected": [{"text": s.text, "why": w} for s, w in failed]}))
        if done:
            break
        calls = model.reply(results)
    if not submitted:
        raise RuntimeError("The model stopped without submitting a briefing")
    return Briefing(weekend, level, pick, tuple(passed), facts, tuple(failed))


def _look_up(
    history: RaceHistory, allowed: tuple[str, ...], call: Call, facts: dict[str, Fact]
) -> dict:
    if call.name not in allowed:
        return {"error": f"{call.name} is not available at this level"}
    try:
        fact = getattr(history, call.name)(**call.args)
    except (LookupError, TypeError, ValueError) as error:
        return {"error": str(error)}
    facts[fact.id] = fact
    return {"fact_id": fact.id, "text": fact.text, "value": fact.value}


def _all_names(table: str) -> dict[str, str]:
    column = "full_name" if table == "circuit" else "name"
    db = sqlite3.connect(f"{DB_PATH.resolve().as_uri()}?mode=ro", uri=True)
    try:
        return dict(db.execute(f"SELECT id, {column} FROM {table}").fetchall())
    finally:
        db.close()


# What the model sees of each lookup

_TEXT = {"type": "string"}
_PLACE = {
    "circuit": {**_TEXT, "description": "Circuit id. Give this or grand_prix, not both."},
    "grand_prix": {**_TEXT, "description": "Grand Prix id. Give this or circuit, not both."},
}
_BY = {"type": "string", "enum": ["driver", "constructor"]}
_YEAR = {"type": "integer"}

_PARAMETERS: dict[str, tuple[dict, tuple[str, ...]]] = {
    "races_held": (_PLACE, ()),
    "venues": ({"grand_prix": _TEXT}, ("grand_prix",)),
    "most_wins": ({"by": _BY, **_PLACE}, ("by",)),
    "lap_record": ({"circuit": _TEXT}, ("circuit",)),
    "titles_decided": ({"circuit": _TEXT}, ("circuit",)),
    "stories": ({"circuit": _TEXT}, ("circuit",)),
    "race_result": ({"year": _YEAR, "grand_prix": _TEXT}, ("year", "grand_prix")),
    "retirements": ({"year": _YEAR, "grand_prix": _TEXT}, ("year", "grand_prix")),
    "driver_record": ({"driver": _TEXT, **_PLACE}, ("driver",)),
    "constructor_record": ({"constructor": _TEXT, **_PLACE}, ("constructor",)),
    "championships": ({"driver": _TEXT}, ("driver",)),
    "recent_form": ({"driver": _TEXT, "constructor": _TEXT}, ()),
    "next_milestones": ({"driver": _TEXT}, ("driver",)),
    "standings": ({"by": _BY}, ("by",)),
}

_SUBMIT = {
    "name": "submit_briefing",
    "description": "Submit the whole briefing. Rejected sentences come back to be fixed.",
    "parameters": {
        "type": "object",
        "properties": {
            "sentences": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "text": {**_TEXT, "description": "One sentence, without the fact ids"},
                        "fact_ids": {"type": "array", "items": _TEXT},
                    },
                    "required": ["text", "fact_ids"],
                },
            }
        },
        "required": ["sentences"],
    },
}


def tools_for(level: str) -> list[dict]:
    """The lookups one fan level allows, described for the model."""
    tools = []
    for name in LEVELS[level].lookups:
        properties, required = _PARAMETERS[name]
        tools.append(
            {
                "name": name,
                "description": " ".join(getattr(RaceHistory, name).__doc__.split()),
                "parameters": {
                    "type": "object",
                    "properties": properties,
                    "required": list(required),
                },
            }
        )
    return [*tools, _SUBMIT]


def as_json(result: dict) -> str:
    return json.dumps(result, ensure_ascii=False)
