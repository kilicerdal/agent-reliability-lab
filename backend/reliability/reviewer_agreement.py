"""Compare two independent score sheets against an identical frozen trial list."""

import argparse
import json
from pathlib import Path

DIMENSIONS = ("cause_correct", "citation_supported", "handoff_useful")


def compare(first, second):
    sheets = []
    for sheet in (first, second):
        scores = sheet["scores"]
        indexed = {item["trial"]: item for item in scores}
        if not indexed or len(indexed) != len(scores):
            raise ValueError("Every trial must be scored exactly once")
        if any(
            type(item.get(field)) is not bool for item in scores for field in DIMENSIONS
        ):
            raise ValueError("Every scoring dimension requires a boolean")
        if not sheet["reviewer"].strip() or not sheet["cohort_sha256"].strip():
            raise ValueError("Reviewer and frozen cohort digest are required")
        sheets.append(indexed)
    if first["reviewer"] == second["reviewer"]:
        raise ValueError("Use distinct reviewers")
    if (
        first["cohort_sha256"] != second["cohort_sha256"]
        or sheets[0].keys() != sheets[1].keys()
    ):
        raise ValueError("Reviewers must score the same frozen cohort and trials")
    left, right = sheets
    disagreements = [
        {
            "trial": trial,
            "dimension": field,
            "first": left[trial][field],
            "second": right[trial][field],
        }
        for trial in sorted(left)
        for field in DIMENSIONS
        if left[trial][field] != right[trial][field]
    ]
    return {
        "trials": len(left),
        "agreement": {
            field: {
                "agreed": sum(
                    left[trial][field] == right[trial][field] for trial in left
                ),
                "total": len(left),
            }
            for field in DIMENSIONS
        },
        "needs_adjudication": disagreements,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("first", type=Path)
    parser.add_argument("second", type=Path)
    args = parser.parse_args()
    print(
        json.dumps(
            compare(
                json.loads(args.first.read_text()), json.loads(args.second.read_text())
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
