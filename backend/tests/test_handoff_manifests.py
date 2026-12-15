import hashlib
import json
from pathlib import Path

import pytest

from backend.reliability import evidence_manifest, handoff_review

ROOT = Path(__file__).resolve().parents[2]


def test_handoff_packet_blinds_recorded_decisions_and_reports_reread_reasons():
    observations = ROOT / "backend/reliability/escalation-fixtures/observations.json"
    runs = ROOT / "evidence/assurance/live-escalation/runs.jsonl"
    machine_rows = [json.loads(line) for line in runs.read_text().splitlines()]
    packet = handoff_review.packet(json.loads(observations.read_text()), machine_rows)
    assert len(packet["trials"]) == 4
    for row in packet["trials"]:
        assert set(row) == {
            "trial",
            "alert",
            "window",
            "cause",
            "explanation",
            "next_check",
            "citations",
        }
        assert "service" not in row["window"]
        assert all(citation["detail"] for citation in row["citations"])
    data = json.dumps(packet).encode()
    scores = [
        {
            "trial": item["trial"],
            **dict.fromkeys(handoff_review.CHECKS, True),
            "needs_trace_reread": False,
            "reread_reason": None,
        }
        for item in packet["trials"]
    ]
    first = {
        "reviewer": "first",
        "packet_sha256": hashlib.sha256(data).hexdigest(),
        "scores": scores,
    }
    issue = {
        **scores[0],
        "next_check_actionable": False,
        "needs_trace_reread": True,
        "reread_reason": "Needed the sequence of deployment observations.",
    }
    second = {**first, "reviewer": "second", "scores": [issue, *scores[1:]]}
    comparison = handoff_review.compare(data, first, second)
    assert comparison["reviewers"]["first"]["useful"] == 4
    assert comparison["reviewers"]["second"] == {
        "useful": 3,
        "trace_rereads": [
            {"trial": scores[0]["trial"], "reason": issue["reread_reason"]}
        ],
    }
    assert comparison["agreement"]["next_check_actionable"] == {"agreed": 3, "total": 4}
    assert [row["check"] for row in comparison["disagreements"]] == [
        "next_check_actionable",
        "needs_trace_reread",
    ]
    with pytest.raises(ValueError, match="exact review packet"):
        handoff_review.compare(data + b"\n", first, second)
    with pytest.raises(ValueError, match="exactly once"):
        handoff_review.compare(data, first, {**second, "scores": scores[1:]})


def test_comparison_manifest_detects_missing_and_changed_artifacts(
    monkeypatch, tmp_path
):
    monkeypatch.setattr(evidence_manifest, "COMMON_GRADERS", ())
    monkeypatch.setattr(
        evidence_manifest,
        "COMPARISONS",
        {"demo": {"files": ("trace.json",), "command": "python -m demo"}},
    )
    trace = tmp_path / "trace.json"
    trace.write_text("[]")
    sealed = evidence_manifest.build(tmp_path)
    evidence_manifest.verify(sealed, tmp_path)
    trace.write_text("[{}]")
    with pytest.raises(ValueError, match="demo: digest mismatch for trace.json"):
        evidence_manifest.verify(sealed, tmp_path)
    trace.unlink()
    with pytest.raises(ValueError, match="demo: missing trace.json"):
        evidence_manifest.verify(sealed, tmp_path)
