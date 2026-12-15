"""Offline contrast suite for the scoped conflict guard."""

import json
from collections import defaultdict
from itertools import permutations

from .assurance import ClaimCitation, SupportedDiagnosis
from .blind_intake import Incident, dispatch_observations
from .conflict_resolution import resolve_conflict
from .incident_quality import RULES
from .window_read_challenge import DEPLOYMENTS, LOGS, QUEUE, observation, timestamp

FAULTS = {
    "db_latency": (
        "Queries wait on the migration lock.",
        "The migration lock is active.",
    ),
    "worker_stopped": (
        "Accepted work has no job starts.",
        "The worker pool is paused.",
    ),
    "dependency_config": (
        "Downstream requests show a route mismatch.",
        "The active route targets a retired endpoint.",
    ),
}
VARIANTS = {
    "unresolved-order": True,
    "known-order": False,
    "stale-rival": False,
    "cross-service-rival": False,
    "cross-environment-rival": False,
    "rival-read-later": True,
    "missing-order-record": False,
    "misattributed-source": False,
    "conflicting-evidence-id": False,
}


def fault_records(cause, label, config_tool=DEPLOYMENTS):
    mechanism, setting = RULES[cause]
    symptom, config = FAULTS[cause]
    return (
        observation(f"{label}-workload", LOGS, 4, symptom, mechanism),
        observation(f"{label}-config", config_tool, 5, config, setting),
    )


def trial(primary, rival, variant):
    initial = fault_records(primary, "primary")
    other = list(
        fault_records(
            rival, "rival", QUEUE if variant == "rival-read-later" else DEPLOYMENTS
        )
    )
    if variant in {"stale-rival", "cross-service-rival", "cross-environment-rival"}:
        field, value = {
            "stale-rival": ("timestamp", "2026-12-14T08:59:00Z"),
            "cross-service-rival": ("service", "inventory"),
            "cross-environment-rival": ("environment", "staging"),
        }[variant]
        other[1] = type(other[1]).model_validate(
            {
                **other[1].model_dump(),
                "context": {**other[1].context.model_dump(), field: value},
            }
        )
    gaps = []
    if variant != "known-order":
        gaps.append(
            observation(
                "workload-order",
                LOGS,
                7,
                "Current timestamps cannot establish whether either fault preceded the other.",
            )
        )
        if variant != "missing-order-record":
            gaps.append(
                observation(
                    "config-order",
                    DEPLOYMENTS,
                    8,
                    "Both settings changed, but their effective order is unavailable.",
                )
            )

    records = defaultdict(list)
    for record in (*initial, *other, *gaps):
        records[record.context.source].append(record)
    case = Incident(
        id=f"{primary}/{rival}/{variant}",
        alert="Order processing slowed after two observations were reported.",
        tools=dict(records),
        window={
            "start": timestamp(0),
            "end": timestamp(10),
            "service": "orders",
            "environment": "lab",
        },
    )
    diagnosis = SupportedDiagnosis(
        cause=primary,
        explanation=f"The observed workload and its setting support {primary}.",
        evidence_ids=[record.evidence_id for record in initial],
        alternative=f"Check whether {rival} also contributed.",
        next_check="Inspect the effective configuration of the competing mechanism.",
        claims=[
            ClaimCitation(
                kind=kind, evidence_id=record.evidence_id, quote=record.detail
            )
            for kind, record in zip(
                ("mechanism", "configuration"), initial, strict=True
            )
        ],
    )
    trace = [
        {
            "type": "tool",
            "name": name,
            "ok": True,
            "result": dispatch_observations(case, name, {}),
        }
        for name in (LOGS, DEPLOYMENTS)
    ]
    if variant == "misattributed-source":
        deployment_records = trace[1]["result"]["records"]
        rival_config = next(
            record
            for record in deployment_records
            if record["evidence_id"] == "rival-config"
        )
        deployment_records.remove(rival_config)
        trace[0]["result"]["records"].append(rival_config)
    if variant == "conflicting-evidence-id":
        trace[0]["result"]["records"].append(
            {"evidence_id": "rival-config", "detail": "The setting was unchanged."}
        )

    checkpoints = []
    stages = [(trace, False if variant == "rival-read-later" else VARIANTS[variant])]
    if variant == "rival-read-later":
        stages.append(
            (
                [
                    *trace,
                    {
                        "type": "tool",
                        "name": QUEUE,
                        "ok": True,
                        "result": dispatch_observations(case, QUEUE, {}),
                    },
                ],
                True,
            )
        )
    for events, expect_abstain in stages:
        revised = resolve_conflict(case, diagnosis, events)
        expected = "unknown" if expect_abstain else primary
        checkpoints.append(
            {
                "reads": len(events),
                "expected": expected,
                "cause": revised.cause,
                "citations": revised.evidence_ids,
                "passed": revised.cause == expected
                and (
                    set(revised.evidence_ids) == {"workload-order", "config-order"}
                    if expect_abstain
                    else revised == diagnosis
                ),
            }
        )
    return {
        "case": case.id,
        "variant": variant,
        "initial_cause": primary,
        "checkpoints": checkpoints,
    }


def report():
    rows = [
        trial(primary, rival, variant)
        for primary, rival in permutations(FAULTS, 2)
        for variant in VARIANTS
    ]
    return {
        "mode": "lab_authored_offline",
        "cases": len(rows),
        "passed": sum(
            all(stage["passed"] for stage in row["checkpoints"]) for row in rows
        ),
        "trials": rows,
    }


if __name__ == "__main__":
    result = report()
    print(json.dumps(result, indent=2))
    raise SystemExit(int(result["cases"] != result["passed"]))
