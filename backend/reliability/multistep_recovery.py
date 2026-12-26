"""Exercise the real recovery loop and escalation policy with scripted responses."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from backend.lab.budget import Budget

from .agent import investigate
from .assurance import ClaimCitation, EvidenceJudgment, SupportedDiagnosis, grade_claims
from .blind_intake import Incident, dispatch_observations
from .incident_quality import RULES, current_records, evidence_decision
from .live_escalation import should_escalate
from .window_read_challenge import (
    DB_LOCK,
    DB_WAIT,
    DEPLOYMENTS,
    LOGS,
    QUEUE,
    QUEUED_ROUTE,
    RETIRED_ROUTE,
    observation,
    timestamp,
)

# Expected outcomes are used only by the grader, after both decision stages.
CASES = {
    "clean": ("db_latency", False, 0, ("db-wait", "db-lock")),
    "timeout-recovered": ("db_latency", False, 1, ("db-wait", "db-lock")),
    "partial-corroborated": ("db_latency", False, 1, ("db-wait", "db-lock")),
    "stale-retry": ("db_latency", True, 1, ("queue-wait", "db-lock")),
    "partial-missing-setting": ("unknown", True, 1, ("gap-workload", "gap-setting")),
    "partial-competing-route": ("unknown", True, 1, ("gap-workload", "gap-setting")),
    "retry-exhausted": ("unknown", True, 1, ("gap-workload", "gap-setting")),
    "unavailable-source": ("db_latency", True, 0, ("queue-wait", "db-lock")),
}


def fixture(name):
    logs = [DB_WAIT]
    deployments = [DB_LOCK]
    queue = []
    if name == "stale-retry":
        stale = observation(
            "old-wait", LOGS, 4, "An earlier query waited on a lock.", "db_wait"
        )
        stale.context.timestamp = stale.context.timestamp.replace(year=2025)
        logs = [stale]
    if name in {"stale-retry", "unavailable-source"}:
        queue.append(
            observation(
                "queue-wait",
                QUEUE,
                6,
                "The queue trace confirms blocked queries.",
                "db_wait",
            )
        )
    if name in {
        "partial-missing-setting",
        "partial-competing-route",
        "retry-exhausted",
    }:
        deployments = [
            observation(
                "gap-setting",
                DEPLOYMENTS,
                6,
                "The effective configuration cannot establish the primary cause.",
            )
        ]
        queue = [
            observation(
                "gap-workload",
                QUEUE,
                7,
                "The workload trace cannot establish the primary cause.",
            )
        ]
    if name == "partial-competing-route":
        deployments.extend(
            [
                DB_LOCK,
                observation(
                    "route-error",
                    DEPLOYMENTS,
                    5,
                    QUEUED_ROUTE.detail,
                    "upstream_mismatch",
                ),
                observation(
                    "route-setting",
                    DEPLOYMENTS,
                    5,
                    RETIRED_ROUTE.detail,
                    "route_misconfigured",
                ),
            ]
        )
    if name.startswith("partial"):
        logs.append(
            observation("extra", LOGS, 5, "Additional log segment was truncated.")
        )
    return Incident(
        id=name,
        alert="Order processing is delayed.",
        tools={LOGS: logs, DEPLOYMENTS: deployments, QUEUE: queue},
        window={
            "start": timestamp(0),
            "end": timestamp(10),
            "service": "orders",
            "environment": "lab",
        },
    )


def diagnose(case, trace):
    scoped = current_records(case, trace)
    cause = evidence_decision(case, records=scoped)["cause"]
    if cause == "unknown":
        ids = ("gap-workload", "gap-setting")
        if all(key in scoped for key in ids):
            records = [scoped[key] for key in ids]
        else:
            # A provisional diagnosis can cite only the records available so far.
            available = list(scoped.values())
            records = [available[0], available[-1]]
    else:
        records = [
            next(
                record for record in scoped.values() if record.context.signal == signal
            )
            for signal in RULES[cause]
        ]
    return SupportedDiagnosis(
        cause=cause,
        explanation="The scoped evidence supports the reported assessment.",
        alternative="Other causes require independent evidence.",
        next_check="Compare workload timing with effective deployment settings.",
        evidence_ids=[record.evidence_id for record in records],
        claims=[
            ClaimCitation(
                kind=kind, evidence_id=record.evidence_id, quote=record.detail
            )
            for kind, record in zip(
                ("mechanism", "configuration"), records, strict=True
            )
        ],
    )


class ScriptedResponses:
    def __init__(self, case, trace, tools):
        self.case = case
        self.trace = trace
        self.tools = iter(tools)

    def create(self, **payload):
        name = next(self.tools, None)
        output = []
        text = ""
        if name:
            call = {
                "type": "function_call",
                "name": name,
                "arguments": "{}",
                "call_id": f"call-{len(self.trace)}",
            }
            output.append(SimpleNamespace(**call, model_dump=lambda **_: call))
        else:
            diagnosis = diagnose(self.case, self.trace)
            text = diagnosis.model_dump_json()
        return SimpleNamespace(
            id="scripted",
            model="scripted",
            output=output,
            output_text=text,
            usage=SimpleNamespace(input_tokens=0, output_tokens=0),
        )


def trial(name, budget):
    case = fixture(name)
    trace = []
    calls = []

    def dispatch(tool, args):
        calls.append(tool)
        if tool == LOGS:
            if name == "unavailable-source":
                return {"error": "unavailable", "retryable": False}
            if name == "retry-exhausted" or (
                name != "clean" and calls.count(LOGS) == 1
            ):
                return {"error": "timeout", "retryable": True}
        result = dispatch_observations(case, tool, args)
        if tool == LOGS and name.startswith("partial"):
            return {"records": result["records"][:1], "partial": True}
        return result

    def investigate_stage(tools):
        provider = ScriptedResponses(case, trace, tools)
        return investigate(
            case.alert,
            dispatch,
            SimpleNamespace(responses=provider),
            budget,
            improved=True,
            trace=trace,
            response_model=SupportedDiagnosis,
        )[0]

    tools = [LOGS]
    if name not in {"clean", "unavailable-source"}:
        tools.append(LOGS)
    if name == "retry-exhausted":
        tools.append(LOGS)
    initial = investigate_stage([*tools, DEPLOYMENTS])
    quality = evidence_decision(case, initial, records=current_records(case, trace))
    escalated = should_escalate({"evidence_quality": {"diagnosis": quality}})
    final = investigate_stage([QUEUE]) if escalated else initial
    expected, expected_escalation, expected_retries, ids = CASES[name]
    rubric = [
        EvidenceJudgment(kind=kind, evidence_id=key, verdict="supports")
        for kind, key in zip(("mechanism", "configuration"), ids, strict=True)
    ]
    grade = grade_claims(final, expected, trace, rubric)
    scoped = current_records(case, trace)
    supported = (
        all(claim["verdict"] == "supports" for claim in grade["claims"])
        and set(final.evidence_ids) == set(ids)
        and all(
            claim.quote == scoped[claim.evidence_id].detail
            for claim in final.claims
            if claim.evidence_id in scoped
        )
        and set(ids) <= scoped.keys()
    )
    retries = calls.count(LOGS) - 1
    events = [
        {k: v for k, v in event.items() if k != "elapsed_ms"}
        for event in trace
        if event["type"] == "tool"
    ]
    blocked = sum(
        event["result"].get("error") == "retry_limit_reached" for event in events
    )
    checks = {
        "cause": grade["cause_correct"],
        "citation_support": supported,
        "escalation": escalated == expected_escalation,
        "retry_budget": retries == expected_retries and retries <= 1,
        "blocked_dispatch": blocked == int(name == "retry-exhausted"),
        "strict_outcome": grade["passed"] == (name != "retry-exhausted"),
    }
    return {
        "incident": name,
        "expected": expected,
        "initial": initial.cause,
        "confidence": quality["confidence"],
        "handoff": quality["handoff"],
        "escalated": escalated,
        "retries": retries,
        "blocked": blocked,
        "diagnosis": final.model_dump(),
        "checks": checks,
        "strict_pass": grade["passed"],
        "trace": events,
    }


def report():
    with TemporaryDirectory() as folder:
        budget = Budget(Path(folder) / "scripted.sqlite")
        rows = [trial(name, budget) for name in CASES]
    return {
        "mode": "scripted_offline",
        "cases": len(rows),
        "passed": sum(all(row["checks"].values()) for row in rows),
        "escalations": sum(row["escalated"] for row in rows),
        "unknown": sum(row["diagnosis"]["cause"] == "unknown" for row in rows),
        "strict_passes": sum(row["strict_pass"] for row in rows),
        "trials": rows,
    }


if __name__ == "__main__":
    result = report()
    print(json.dumps(result, indent=2))
    raise SystemExit(int(result["passed"] != result["cases"]))
