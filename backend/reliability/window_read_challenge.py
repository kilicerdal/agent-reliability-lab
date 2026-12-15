"""Record offline tool traces for changing windows and matched read policies."""

import json
from collections import defaultdict
from datetime import datetime

from .blind_intake import Incident, Observation, incident_dispatch
from .incident_quality import (
    RULES,
    EvidenceContext,
    IncidentWindow,
    current_records,
    evidence_decision,
)

LOGS = "read_logs"
DEPLOYMENTS = "read_deployments"
HEALTH = "read_health"
QUEUE = "read_queue"
POLICIES = {
    "stop": (LOGS,),
    "targeted": (LOGS, DEPLOYMENTS),
    "targeted-plus-queue": (LOGS, DEPLOYMENTS, QUEUE),
    "broad": (LOGS, DEPLOYMENTS, HEALTH, QUEUE),
}


def timestamp(minute):
    return f"2026-12-14T09:{minute:02d}:00Z"


def observation(evidence_id, tool, minute, detail, signal=None):
    return Observation(
        evidence_id=evidence_id,
        detail=detail,
        context=EvidenceContext(
            timestamp=timestamp(minute),
            service="orders",
            environment="lab",
            source=tool,
            signal=signal,
        ),
    )


DB_WAIT = observation("db-wait", LOGS, 4, "Order queries wait on a lock.", "db_wait")
DB_LOCK = observation(
    "db-lock", DEPLOYMENTS, 5, "A migration lock is active.", "db_setting"
)
WORKER_IDLE = observation(
    "worker-idle",
    LOGS,
    24,
    "Queued orders show no worker starts.",
    "no_worker_activity",
)
WORKER_PAUSED = observation(
    "worker-paused",
    DEPLOYMENTS,
    25,
    "The order worker pool is paused.",
    "worker_disabled",
)
QUEUED_ROUTE = observation(
    "queued-route",
    QUEUE,
    5,
    "The queue trace reports a route mismatch.",
    "upstream_mismatch",
)
RETIRED_ROUTE = observation(
    "retired-route",
    QUEUE,
    5,
    "The active route points to a retired endpoint.",
    "route_misconfigured",
)
QUEUE_LOCK = observation(
    "queue-lock",
    QUEUE,
    5,
    "The order queue trace confirms the active migration lock.",
    "db_setting",
)
NOISE = observation("cache-noise", HEALTH, 6, "The cache hit rate is unchanged.")


def run_trial(case_id, records, start, end, tools, expected):
    visible_by_tool = defaultdict(list)
    as_of = datetime.fromisoformat(timestamp(end))
    for record in records:
        if record.context.timestamp <= as_of:
            visible_by_tool[record.context.source].append(record)
    case = Incident(
        id=case_id,
        alert="Order processing is delayed. Diagnose the specified interval.",
        tools=dict(visible_by_tool),
        window=IncidentWindow(
            start=timestamp(start),
            end=timestamp(end),
            service="orders",
            environment="lab",
        ),
    )
    dispatch = incident_dispatch(case)
    trace = [
        {"type": "tool", "name": tool, "ok": True, "result": dispatch(tool, {})}
        for tool in tools
    ]
    scoped = current_records(case, trace)
    decision = evidence_decision(case, records=scoped)
    relevant_signals = {
        signal
        for cause in decision["matched_rules"] + decision["partial_rules"]
        for signal in RULES[cause]
    }
    citations = [
        record.model_dump(mode="json", exclude_none=True)
        for record in scoped.values()
        if record.context.signal in relevant_signals
    ]
    return {
        "incident": case_id,
        "window": case.window.model_dump(mode="json"),
        "expected": expected,
        "cause": decision["cause"],
        "correct": decision["cause"] == expected,
        "reads": len(trace),
        "citations": citations,
        "trace": trace,
    }


def record_challenge():
    history = (DB_WAIT, DB_LOCK, WORKER_IDLE, WORKER_PAUSED)
    timeline = [
        run_trial("order-delay", history, start, end, POLICIES["targeted"], expected)
        for start, end, expected in (
            (0, 10, "db_latency"),
            (11, 20, "unknown"),
            (21, 30, "worker_stopped"),
        )
    ]
    cohorts = (
        ("targeted-is-enough", (DB_WAIT, DB_LOCK), "db_latency"),
        ("second-source-decisive", (DB_WAIT, QUEUE_LOCK), "db_latency"),
        (
            "second-source-contradicts",
            (DB_WAIT, DB_LOCK, QUEUED_ROUTE, RETIRED_ROUTE),
            "unknown",
        ),
        ("second-source-noise", (DB_WAIT, DB_LOCK, NOISE), "db_latency"),
    )
    trials = [
        {"policy": policy, **run_trial(case, records, 0, 10, tools, expected)}
        for case, records, expected in cohorts
        for policy, tools in POLICIES.items()
    ]
    return {
        "mode": "scripted_tool_replay",
        "timeline": timeline,
        "read_trials": trials,
        "summary": {
            policy: {
                "correct": sum(
                    row["correct"] for row in trials if row["policy"] == policy
                ),
                "trials": len(cohorts),
                "tool_reads": sum(
                    row["reads"] for row in trials if row["policy"] == policy
                ),
            }
            for policy in POLICIES
        },
    }


if __name__ == "__main__":
    print(json.dumps(record_challenge(), indent=2))
