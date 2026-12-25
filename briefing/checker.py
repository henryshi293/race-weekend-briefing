"""Check each sentence of a briefing against the facts it cites.

A sentence passes only if every number, name and record claim in it also appears
in a fact it cites. This catches wrong names and numbers. It does not catch a
sentence that uses the right ones in a misleading way, which is why the accuracy
test also needs a person.
"""

import json
import re
import unicodedata
from dataclasses import dataclass

from briefing.history import Fact

NUMBER_WORDS = {
    word: str(number)
    for number, word in enumerate(
        [
            "two",
            "three",
            "four",
            "five",
            "six",
            "seven",
            "eight",
            "nine",
            "ten",
            "eleven",
            "twelve",
            "thirteen",
            "fourteen",
            "fifteen",
            "sixteen",
            "seventeen",
            "eighteen",
            "nineteen",
            "twenty",
        ],
        start=2,
    )
} | {"once": "1", "twice": "2", "zero": "0"}

# Claims that need support as much as a number does.
CLAIM_WORDS = frozenset(
    [
        "first",
        "last",
        "only",
        "never",
        "always",
        "most",
        "fewest",
        "best",
        "worst",
        "fastest",
        "slowest",
        "youngest",
        "oldest",
        "highest",
        "lowest",
        "biggest",
        "record",
        "unbeaten",
        "consecutive",
    ]
)

# Capitalised words that are not names.
PLAIN_WORDS = frozenset(["i", "formula", "one", "grand", "prix", "gp", "f1", "drs", "dnf"])


@dataclass(frozen=True)
class Sentence:
    text: str
    facts: tuple[str, ...]


def problems(sentence: Sentence, facts: dict[str, Fact], names: frozenset[str]) -> list[str]:
    """Why a sentence fails, or an empty list if it passes.

    `names` holds every word used in a driver, team, circuit or race name, so that
    a name is recognised even at the start of a sentence.
    """
    if not sentence.facts:
        return ["cites no fact"]
    unknown = [fact_id for fact_id in sentence.facts if fact_id not in facts]
    if unknown:
        return [f"cites a fact that was not looked up: {fact_id}" for fact_id in unknown]

    support = " ".join(
        f"{facts[fact_id].text} {json.dumps(facts[fact_id].value, ensure_ascii=False)}"
        for fact_id in sentence.facts
    )
    known_words = set(_words(support))
    known_numbers = _numbers(support)
    found = [
        f"number {number} is not in the cited facts"
        for number in sorted(_numbers(sentence.text) - known_numbers)
    ]
    for index, (word, capital) in enumerate(_cased_words(sentence.text)):
        if word in known_words or word in PLAIN_WORDS or word in NUMBER_WORDS:
            continue
        if word in CLAIM_WORDS:
            found.append(f"claim {word!r} is not in the cited facts")
        elif capital and (index > 0 or word in names):
            found.append(f"name {word!r} is not in the cited facts")
    return found


def name_words(names: list[str]) -> frozenset[str]:
    return frozenset(word for name in names for word in _words(name))


def _plain(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.replace("’", "'"))
    return "".join(char for char in decomposed if not unicodedata.combining(char))


def _cased_words(text: str) -> list[tuple[str, bool]]:
    words = re.findall(r"[^\W\d_]+(?:'[^\W\d_]+)*", _plain(text))
    return [(re.sub(r"'s$", "", word.lower()), word[0].isupper()) for word in words]


def _words(text: str) -> list[str]:
    return [word for word, _ in _cased_words(text)]


def _numbers(text: str) -> set[str]:
    """Numbers as written: "1:34.080", "71", "18.5". "442.0" and "1,000" are normalised."""
    digits = re.findall(r"\d+(?:[:.,]\d+)*", text)
    numbers = {re.sub(r"^(\d+)\.0$", r"\1", re.sub(r",(?=\d{3})", "", d)) for d in digits}
    return numbers | {NUMBER_WORDS[word] for word in _words(text) if word in NUMBER_WORDS}
