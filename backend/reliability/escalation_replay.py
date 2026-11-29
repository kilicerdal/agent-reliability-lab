"""Compare broad and decision-changing escalation on the same recorded Luna starts."""

import argparse
import json
from pathlib import Path

from .live_escalation import should_escalate


def narrow_trigger(luna):
    quality = luna["evidence_quality"]["diagnosis"]
    if quality is None:
        return True
    handoff = quality["handoff"]
    if handoff is None:
        return False
    return bool(
        handoff["conflicting_causes"]
        or any(len(signals) == 1 for signals in handoff["missing_signals"].values())
    )


def replay(rows):
    output = {"broad": [], "narrow": []}
    for row in rows:
        luna = row["luna"]
        for name, predicate in (("broad", should_escalate), ("narrow", narrow_trigger)):
            triggered = predicate(luna)
            fallback = row["fallback"] if triggered else None
            final = fallback if triggered else luna
            output[name].append(
                {
                    "incident": row["incident"],
                    "escalated": triggered,
                    "outcome_available": final is not None,
                    "cause_correct": final["verdict"]["cause_correct"]
                    if final
                    else None,
                    "supported": final["verdict"]["passed"] if final else None,
                    "estimated_ms": luna["elapsed_ms"]
                    + (fallback or {}).get("elapsed_ms", 0)
                    if final
                    else None,
                    "estimated_usd": round(
                        luna["estimated_usd"]
                        + (fallback or {}).get("estimated_usd", 0),
                        6,
                    )
                    if final
                    else None,
                }
            )
    return output


def summarize(policies):
    summaries = {}
    for name, rows in policies.items():
        times = sorted(row["estimated_ms"] for row in rows if row["outcome_available"])
        summaries[name] = {
            "runs": len(rows),
            "escalations": sum(row["escalated"] for row in rows),
            "outcomes_available": len(times),
            "cause_correct": sum(row["cause_correct"] is True for row in rows),
            "citation_supported": sum(row["supported"] is True for row in rows),
            "estimated_p95_ms": times[(95 * len(times) + 99) // 100 - 1]
            if times
            else None,
            "estimated_usd": round(
                sum(row["estimated_usd"] for row in rows if row["outcome_available"]), 6
            ),
        }
    return summaries


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", type=Path)
    args = parser.parse_args()
    rows = [json.loads(line) for line in args.runs.read_text().splitlines()]
    policies = replay(rows)
    print(json.dumps({"summary": summarize(policies), "trials": policies}, indent=2))


if __name__ == "__main__":
    main()
