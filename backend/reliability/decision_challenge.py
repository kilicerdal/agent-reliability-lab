"""Offline challenge for decision policies against synthetic incident snapshots."""

import json
from dataclasses import dataclass

from .incident_quality import RULES

MECHANISMS = ("db_latency", "worker_stopped", "dependency_config")


@dataclass(frozen=True)
class Fault:
    cause: str
    onset: int
    confirmed_impact: bool


def choose_cause(faults, start, end):
    """Use in-window observations and attribution. Onset alone cannot establish cause."""
    candidates = {
        fault.cause
        for fault in faults
        if start <= fault.onset <= end and fault.confirmed_impact
    }
    return next(iter(candidates)) if len(candidates) == 1 else "unknown"


def needs_targeted_read(observed, available):
    """Check whether an offered read can complete or challenge a plausible rule."""
    plausible = [set(rule) for rule in RULES.values() if observed.intersection(rule)]
    before = {frozenset(rule) for rule in plausible if rule <= observed}
    after = {frozenset(rule) for rule in plausible if rule <= observed | available}
    return before != after


def controlled_reads():
    """Same initial symptom and distinct follow-up sources for each policy arm."""
    rows = []
    for cause, (mechanism, setting) in RULES.items():
        rival = next(key for key in MECHANISMS if key != cause)
        for condition in ("decisive", "gap", "competing"):
            logs = {mechanism}
            deployments = {setting} if condition != "gap" else set()
            health = {RULES[rival][0]} if condition == "competing" else set()
            queue = {RULES[rival][1]} if condition == "competing" else set()
            sources = {
                "logs": logs,
                "deployments": deployments,
                "health": health,
                "queue": queue,
            }
            expected = cause if condition == "decisive" else "unknown"
            for policy, names in (
                ("stop", ("logs",)),
                ("targeted", ("logs", "deployments")),
                ("broad", tuple(sources)),
            ):
                observed = set().union(*(sources[name] for name in names))
                complete = [
                    label for label, rule in RULES.items() if set(rule) <= observed
                ]
                actual = complete[0] if len(complete) == 1 else "unknown"
                rows.append(
                    {
                        "incident": f"{cause}/{condition}",
                        "policy": policy,
                        "expected": expected,
                        "cause": actual,
                        "correct": actual == expected,
                        "reads": len(names),
                        "trigger_from_same_start": needs_targeted_read(
                            logs, deployments
                        ),
                    }
                )
    return rows


def stability(rows, *, arm, limit=5):
    """Rank incidents with recorded failures and compare repeat agreement."""
    groups = {}
    for row in rows:
        if row["arm"] == arm:
            groups.setdefault(row["incident"], []).append(row)
    hardest = []
    for incident, group in groups.items():
        labels = {(row["diagnosis"] or {}).get("cause") for row in group}
        passes = sum(row["strict_pass"] for row in group)
        hardest.append(
            {
                "incident": incident,
                "passes": passes,
                "runs": len(group),
                "cause_stable": len(labels) == 1,
            }
        )
    return sorted(
        hardest,
        key=lambda row: (
            row["passes"] / row["runs"],
            row["cause_stable"],
            row["incident"],
        ),
    )[:limit]


def main():
    rows = controlled_reads()
    print(json.dumps({"mode": "deterministic_fixture_replay", "rows": rows}, indent=2))


if __name__ == "__main__":
    main()
