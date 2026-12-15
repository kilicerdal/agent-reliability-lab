import json
import sys
from pathlib import Path

import pytest

from backend.reliability.escalation_replay import replay, summarize
from backend.reliability.release_diff import compare as release_diff
from backend.reliability.release_diff import main as release_diff_main
from backend.reliability.reviewer_agreement import compare as reviewer_agreement

ROOT = Path(__file__).resolve().parents[2]


def test_recorded_escalation_replay_uses_the_same_starts():
    capture = ROOT / "evidence/assurance/live-escalation/runs.jsonl"
    rows = [json.loads(line) for line in capture.read_text().splitlines()]
    result = summarize(replay(rows))
    assert [result[arm]["escalations"] for arm in ("broad", "narrow")] == [4, 3]
    for totals in result.values():
        assert totals["runs"] == totals["outcomes_available"] == 12
        assert totals["cause_correct"] == totals["citation_supported"] == 12


def test_release_report_keeps_lost_passes_visible_when_net_is_zero(
    monkeypatch, capsys, tmp_path
):
    def trials(flags):
        return [
            {
                "incident": incident,
                "trial": 1,
                "arm": "candidate",
                "expected": "db_latency",
                "diagnosis": {"cause": "db_latency" if flag else "unknown"},
                "strict_pass": flag,
            }
            for incident, flag in zip(("a", "b"), flags, strict=True)
        ]

    before, after = trials([True, False]), trials([False, True])
    result = release_diff(before, after, "candidate")
    assert [row["incident"] for row in result["lost_passes"]] == ["a"]
    assert [row["incident"] for row in result["gained_passes"]] == ["b"]
    with pytest.raises(ValueError, match="same trial keys"):
        release_diff(before, after[:1], "candidate")

    for name, rows in (("previous", before), ("current", after)):
        folder = tmp_path / name
        folder.mkdir()
        (folder / "runs.jsonl").write_text(
            "".join(json.dumps(row) + "\n" for row in rows)
        )
    monkeypatch.setattr("backend.reliability.release_diff.verify", lambda *_: None)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "release_diff",
            str(tmp_path / "previous"),
            str(tmp_path / "current"),
            "--fixtures",
            str(tmp_path / "fixtures.json"),
            "--arm",
            "candidate",
            "--fail-on-regression",
        ],
    )
    assert release_diff_main() == 1
    assert json.loads(capsys.readouterr().out) == result


def test_reviewer_agreement_reports_trial_and_dimension():
    score = {
        "trial": "001",
        "cause_correct": True,
        "citation_supported": False,
        "handoff_useful": True,
    }
    first = {"reviewer": "first", "cohort_sha256": "frozen", "scores": [score]}
    second = {
        "reviewer": "second",
        "cohort_sha256": "frozen",
        "scores": [{**score, "handoff_useful": False}],
    }
    result = reviewer_agreement(first, second)
    assert result["agreement"]["handoff_useful"] == {"agreed": 0, "total": 1}
    assert result["needs_adjudication"] == [
        {"trial": "001", "dimension": "handoff_useful", "first": True, "second": False},
    ]
    with pytest.raises(ValueError, match="same frozen cohort"):
        reviewer_agreement(first, {**second, "cohort_sha256": "different"})


def test_release_diff_stdout_is_json(monkeypatch, capsys):
    capture = ROOT / "evidence/v2"
    fixtures = ROOT / "backend/reliability/incidents.json"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "release_diff",
            str(capture),
            str(capture),
            "--fixtures",
            str(fixtures),
            "--arm",
            "recovery",
        ],
    )

    release_diff_main()

    report = json.loads(capsys.readouterr().out)
    assert report["paired_trials"] == 24
    assert report["lost_passes"] == []
    assert report["preserved_passes"] == 23
