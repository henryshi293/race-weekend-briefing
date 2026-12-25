# Race Weekend Briefing

**Status: work in progress.** The race history lookups work and are tested. The briefing agent is built, but its accuracy has not been measured. The news and the fan page are not built yet.

An AI agent that writes a briefing for each race weekend, for the driver or team a fan follows and for how well they know the sport: new, casual or die-hard.

## What it will do

- Cover the track's history, famous moments, and milestones within reach.
- Change which facts it covers at each fan level, not only the wording.
- Summarize news in a sentence, with a link to each source.

## How it will work

The language model looks facts up in a sourced database instead of relying on memory. A checker then removes any sentence whose names or numbers don't match the cited fact. Accuracy will be measured on past races and published here, good or bad.

## Try the race history

Python 3.11 or newer, with no other packages needed for this part:

```
python -m briefing.data    # downloads the race database, about 16 MB
```

```python
from datetime import date
from briefing.history import RaceHistory

history = RaceHistory(before=date(2026, 10, 5))
fact = history.race_result(2026, "bahrain")
fact.text  # "The 2026 Bahrain Grand Prix, run at Sepang International Circuit, was won by ..."
fact.sources  # a link to that race's data file
```

Two rules shape the lookups in [`briefing/history.py`](briefing/history.py):

- **A race's name and its circuit are separate.** The 2026 Bahrain Grand Prix was run in Malaysia, so it never counts towards the Bahrain circuit's records.
- **`before` hides everything on or after a date.** A briefing for a past race can only use what was known then.

## Write a briefing

This needs an [OpenAI API key](https://platform.openai.com/api-keys) in `OPENAI_API_KEY`. API use is billed separately from a ChatGPT subscription. To use another provider, replace [`openai_model.py`](briefing/openai_model.py).

```
pip install openai
python -m briefing 2025 bahrain --driver charles-leclerc --level new
```

- **Levels:** `new`, `casual` and `die-hard` each allow different lookups, set in [`levels.py`](briefing/levels.py).
- **Checker:** a sentence is left out if it has a name, a number or a claim such as "first" that its cited facts don't contain. It can't catch a sentence that uses the right names and numbers in a misleading way.
- **Famous moments** come from a short list in [`stories.json`](briefing/stories.json), based on the Wikipedia pages it links to ([CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)).

## Tests

```
pip install pytest
pytest    # no API key needed
```

- [20 questions](tests/questions.json) have answers read from Wikipedia, which is linked beside each one, and not from the database.
- Every driver's and constructor's starts, wins, podiums and poles are counted from single races, then compared with the database's published totals.

## Planned stack

Python, the OpenAI API, PyTorch (headline tagging) and Streamlit.

## Data

Race history comes from [F1DB](https://github.com/f1db/f1db), under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The database is downloaded, not stored in this repository.

## Related

[Pit Wall Strategist](https://github.com/henryshi293/Pit_Wall_Strategist): my finished tyre strategy project.

## Notice

This project is unofficial and is not associated in any way with the Formula 1 companies. F1, FORMULA ONE, FORMULA 1, FIA FORMULA ONE WORLD CHAMPIONSHIP, GRAND PRIX and related marks are trade marks of Formula One Licensing B.V.
