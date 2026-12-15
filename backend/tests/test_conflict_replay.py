import json

from backend.reliability.assurance import SupportedDiagnosis
from backend.reliability.blind_intake import load_suite
from backend.reliability.conflict_replay import CAPTURE, FIXTURES, replay
from backend.reliability.conflict_resolution import resolve_conflict
from backend.reliability.explanation_audit import Assertion, Citation, audit


def test_conflict_replay_matches_published_capture():
    results = replay()
    assert results == json.loads((CAPTURE / "replay.json").read_text())
    assert {(row["incident"], row["model"], row["policy"]) for row in results} == {
        (incident, model, policy)
        for incident in ("statement-conflict", "manifest-conflict")
        for model in ("gpt-6-luna", "gpt-6.2-sol")
        for policy in ("targeted", "broad")
    }
    assert len(results) == 8
    assert sum(row["before_grade"]["cause_correct"] for row in results) == 6
    assert not any(row["before_grade"]["passed"] for row in results)
    assert all(
        row["after_grade"]["passed"] and row["audit"]["passed"] for row in results
    )


def test_guard_requires_both_order_gap_records_and_audit_rejects_missing_or_stale():
    row = json.loads((CAPTURE / "before.json").read_text())[0]
    cases, _, _ = load_suite(FIXTURES / "observations.json", FIXTURES / "answers.json")
    incident = next(case for case in cases if case.id == row["incident"])
    before = SupportedDiagnosis.model_validate(row["diagnosis"])
    trace = row["trace"]
    revised = resolve_conflict(incident, before, trace)
    citation = next(claim for claim in revised.claims if claim.kind == "configuration")
    assertion = Assertion(
        text=revised.explanation,
        kind="causality",
        verdict="supports",
        citations=[
            Citation(evidence_id=claim.evidence_id, quote=claim.quote)
            for claim in revised.claims
        ],
    )
    event = next(event for event in trace if event.get("name") == "read_deployments")
    records = event["result"]["records"]
    item = next(
        record for record in records if record["evidence_id"] == citation.evidence_id
    )
    records.remove(item)
    assert resolve_conflict(incident, before, trace) is before
    assert (
        audit(revised.explanation, trace, [assertion], window=incident.window)[
            "assertions"
        ][0]["verdict"]
        == "unverifiable_record"
    )

    item["context"]["timestamp"] = "2020-01-01T00:00:00Z"
    records.append(item)
    assert (
        audit(revised.explanation, trace, [assertion], window=incident.window)[
            "assertions"
        ][0]["verdict"]
        == "outside_incident_scope"
    )


def test_guard_preserves_recorded_clear_cause_outcomes():
    cases, _, _ = load_suite(FIXTURES / "observations.json", FIXTURES / "answers.json")
    cases_by_id = {case.id: case for case in cases}
    capture = CAPTURE.parent / "live-escalation/runs.jsonl"
    checked = 0
    for row in map(json.loads, capture.read_text().splitlines()):
        for arm in ("luna", "sol"):
            recorded = row[arm]
            if not recorded["verdict"]["passed"] or (
                recorded["diagnosis"]["cause"] == "unknown"
            ):
                continue
            diagnosis = SupportedDiagnosis.model_validate(recorded["diagnosis"])
            assert (
                resolve_conflict(
                    cases_by_id[row["incident"]], diagnosis, recorded["trace"]
                )
                is diagnosis
            )
            checked += 1
    assert checked > 0
