"""Write a briefing: python -m briefing 2025 bahrain --driver charles-leclerc --level new"""

import argparse
import sys

from briefing.agent import write_briefing
from briefing.levels import LEVELS
from briefing.openai_model import DEFAULT_MODEL, OpenAIModel
from briefing.weekend import Weekend


def main() -> None:
    parser = argparse.ArgumentParser(prog="briefing", description="Write a race briefing.")
    parser.add_argument("year", type=int)
    parser.add_argument("grand_prix", help="F1DB id, such as bahrain or great-britain")
    pick = parser.add_mutually_exclusive_group(required=True)
    pick.add_argument("--driver", help="F1DB id, such as charles-leclerc")
    pick.add_argument("--constructor", help="F1DB id, such as ferrari")
    parser.add_argument("--level", choices=LEVELS, default="casual")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    args = parser.parse_args()

    briefing = write_briefing(
        OpenAIModel(args.model),
        Weekend.find(args.year, args.grand_prix),
        args.level,
        driver=args.driver,
        constructor=args.constructor,
    )
    print(briefing.to_markdown())
    for sentence, why in briefing.dropped:
        print(f"Left out: {sentence.text} ({'; '.join(why)})", file=sys.stderr)


if __name__ == "__main__":
    main()
