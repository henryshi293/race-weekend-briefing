# Race Weekend Briefing

**Status: work in progress.** The plan is done and the build starts in January 2027. There is no working code here yet.

An AI agent that writes a briefing for each race weekend, for the driver or team a fan follows and for how well they know the sport: new, casual or die-hard.

## What it will do

- Cover the track's history, famous moments, and milestones within reach.
- Change which facts it covers at each fan level, not only the wording.
- Summarize news in a sentence, with a link to each source.

## How it will work

The language model looks facts up in a sourced database instead of relying on memory. A checker then removes any sentence whose names or numbers don't match the cited fact. Accuracy will be measured on past races and published here, good or bad.

## Planned stack

Python, Gemini, PyTorch (headline tagging) and Streamlit. Race data comes from [Jolpica](https://github.com/jolpica/jolpica-f1), under CC BY-NC-SA 4.0.

## Related

[F1 Pit Wall Strategist](https://github.com/henryshi293/F1_Pit_Wall_Strategist): my finished tyre strategy project.

## Notice

This project is unofficial and is not associated in any way with the Formula 1 companies. F1, FORMULA ONE, FORMULA 1, FIA FORMULA ONE WORLD CHAMPIONSHIP, GRAND PRIX and related marks are trade marks of Formula One Licensing B.V.
