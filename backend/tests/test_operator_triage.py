import json

import pytest

from backend.reliability.operator_triage import triage

DIAGNOSIS = {
    "cause": "unknown",
    "explanation": "The mechanism is still undetermined.",
    "evidence_ids": ["obs-1"],
    "alternative": "The worker may have stalled.",
    "next_check": "Read deployment settings for this incident window.",
}


@pytest.mark.parametrize(
    "payload", ["{", {}, {"cause": "sql"}, None, {**DIAGNOSIS, "cause": "sql"}]
)
def test_invalid_consumer_inputs_route_to_manual_triage(payload):
    result = triage(payload)
    assert result["queue"] == "manual"
    assert result["reason"] == "invalid_diagnosis"
    assert result["remediation_requested"] is False


def test_unknown_json_routes_with_evidence_and_a_next_check():
    assert triage(json.dumps(DIAGNOSIS)) == {
        "queue": "manual",
        "reason": "insufficient_evidence",
        "next_check": DIAGNOSIS["next_check"],
        "evidence_ids": ["obs-1"],
        "remediation_requested": False,
    }


def test_unknown_from_recorded_trial_routes_without_remediation():
    from pathlib import Path

    captures = Path(__file__).resolve().parents[2] / "evidence/v2/runs.jsonl"
    with captures.open() as stream:
        trial = next(
            row
            for row in map(json.loads, stream)
            if row["strict_pass"] and row["expected"] == "unknown"
        )
    handoff = triage(json.dumps(trial["diagnosis"]))
    assert handoff["queue"] == "manual"
    assert handoff["evidence_ids"]
    assert handoff["next_check"] == trial["diagnosis"]["next_check"]
    assert handoff["remediation_requested"] is False
