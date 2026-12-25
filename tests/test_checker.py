import pytest

from briefing.checker import Sentence, name_words, problems
from briefing.history import Fact

WINS = Fact(
    "wins",
    "Ferrari has 7 wins at the Bahrain Grand Prix, the most of any constructor.",
    {"Ferrari": 7, "Mercedes": 6},
)
PEREZ = Fact("perez", "Sergio Pérez won in 2020 with a lap of 1:34.080.", None)
FACTS = {"wins": WINS, "perez": PEREZ}
NAMES = name_words(["Ferrari", "Mercedes", "McLaren", "Sergio Pérez", "Lando Norris"])


def check(text, *facts):
    return problems(Sentence(text, facts), FACTS, NAMES)


@pytest.mark.parametrize(
    "text",
    [
        "Ferrari has won the Bahrain Grand Prix seven times, the most of any team.",
        "Ferrari's 7 wins here beat Mercedes on 6.",
        "Watch the red cars.",
    ],
)
def test_supported_sentences_pass(text):
    assert check(text, "wins") == []


@pytest.mark.parametrize(
    "text, reason",
    [
        ("Ferrari has won here eight times.", "number 8"),
        ("McLaren has won here 7 times.", "name 'mclaren'"),
        ("Fans of Norris have 7 wins to enjoy.", "name 'norris'"),
        ("Ferrari was the first team to win here.", "claim 'first'"),
    ],
)
def test_unsupported_sentences_fail(text, reason):
    assert any(reason in problem for problem in check(text, "wins"))


def test_accents_and_lap_times_are_compared_properly():
    assert check("Perez set a 1:34.080 in 2020.", "perez") == []
    assert check("Perez set a 1:34.081 in 2020.", "perez") != []


def test_a_sentence_needs_a_fact_that_was_looked_up():
    assert check("A nice evening race.") == ["cites no fact"]
    assert "not looked up" in check("Ferrari won.", "made-up")[0]
    # The right fact exists, but this sentence cites another one.
    assert check("Ferrari has 7 wins.", "perez") != []
