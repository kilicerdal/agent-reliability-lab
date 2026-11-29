"""Rank hardest prior incidents and freeze a bounded follow-up cohort offline."""

import argparse
import json
from pathlib import Path

from .decision_challenge import stability
from .verify import verify


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    parser.add_argument("--fixtures", required=True, type=Path)
    parser.add_argument("--arm", default="recovery")
    parser.add_argument("--limit", type=int, default=5)
    parser.add_argument("--write-cohort", type=Path)
    args = parser.parse_args()
    if args.limit < 1:
        parser.error("--limit must be positive")
    verify(args.capture, args.fixtures)
    rows = [
        json.loads(line)
        for line in (args.capture / "runs.jsonl").read_text().splitlines()
    ]
    ranked = stability(rows, arm=args.arm, limit=args.limit)
    if not ranked:
        parser.error("No recorded trials match the arm")
    if args.write_cohort:
        ids = {item["incident"] for item in ranked}
        fixtures = [
            case
            for case in json.loads(args.fixtures.read_text())
            if case["id"] in ids and case["split"] == "holdout"
        ]
        with args.write_cohort.open("x") as output:
            json.dump(fixtures, output, indent=2)
            output.write("\n")
    print(json.dumps(ranked, indent=2))


if __name__ == "__main__":
    main()
