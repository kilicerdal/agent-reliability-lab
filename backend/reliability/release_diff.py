"""Compare paired, verified cause-contract captures and list every lost pass."""

import argparse
import json
from pathlib import Path

from .verify import verify


def compare(previous, current, arm):
    paired = []
    for rows in (previous, current):
        selected = [row for row in rows if row["arm"] == arm]
        indexed = {(row["incident"], row["trial"]): row for row in selected}
        if not indexed or len(indexed) != len(selected):
            raise ValueError("Expected a nonempty set of unique trial keys")
        paired.append(indexed)
    before, after = paired
    if before.keys() != after.keys():
        raise ValueError("Release comparisons require the same trial keys")
    report = {
        "lost_passes": [],
        "gained_passes": [],
        "preserved_passes": 0,
        "persistent_failures": 0,
    }
    for incident, trial in sorted(before):
        old, new = before[incident, trial], after[incident, trial]
        if old["expected"] != new["expected"]:
            raise ValueError(f"Expected cause changed for {incident}/{trial}")
        old_pass, new_pass = old["strict_pass"], new["strict_pass"]
        if old_pass == new_pass:
            report["preserved_passes" if old_pass else "persistent_failures"] += 1
            continue
        report["lost_passes" if old_pass else "gained_passes"].append(
            {
                "incident": incident,
                "trial": trial,
                "expected": old["expected"],
                "previous_cause": (old["diagnosis"] or {}).get("cause"),
                "current_cause": (new["diagnosis"] or {}).get("cause"),
            }
        )
    return {"arm": arm, "paired_trials": len(before), **report}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("previous", type=Path)
    parser.add_argument("current", type=Path)
    parser.add_argument("--fixtures", required=True, type=Path)
    parser.add_argument("--arm", default="cause-contract")
    parser.add_argument(
        "--fail-on-regression",
        action="store_true",
        help="Exit with status 1 when any previously passing trial fails",
    )
    args = parser.parse_args()
    captures = []
    for folder in (args.previous, args.current):
        verify(folder, args.fixtures)
        captures.append(
            [
                json.loads(line)
                for line in (folder / "runs.jsonl").read_text().splitlines()
            ]
        )
    report = compare(*captures, args.arm)
    print(json.dumps(report, indent=2))
    return int(args.fail_on_regression and bool(report["lost_passes"]))


if __name__ == "__main__":
    raise SystemExit(main())
