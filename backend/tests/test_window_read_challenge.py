import json
from pathlib import Path

from backend.reliability.window_read_challenge import record_challenge

CAPTURE = (
    Path(__file__).resolve().parents[2]
    / "evidence/assurance/window-read-challenge/replay.json"
)


def test_recorded_timeline_uses_only_current_observed_evidence():
    report = record_challenge()
    assert report == json.loads(CAPTURE.read_text())
    early, gap, later = report["timeline"]
    assert [row["cause"] for row in (early, gap, later)] == [
        "db_latency",
        "unknown",
        "worker_stopped",
    ]
    assert [record["evidence_id"] for record in early["citations"]] == [
        "db-wait",
        "db-lock",
    ]
    assert gap["citations"] == []
    assert [record["evidence_id"] for record in later["citations"]] == [
        "worker-idle",
        "worker-paused",
    ]
    assert [
        record["evidence_id"] for record in later["trace"][0]["result"]["records"]
    ] == [
        "db-wait",
        "worker-idle",
    ]
    assert early["trace"][0]["result"]["records"] == [
        later["trace"][0]["result"]["records"][0]
    ]


def test_matched_extra_read_resolves_missing_or_competing_evidence():
    report = record_challenge()
    assert report["summary"] == {
        "stop": {"correct": 1, "trials": 4, "tool_reads": 4},
        "targeted": {"correct": 2, "trials": 4, "tool_reads": 8},
        "targeted-plus-queue": {"correct": 4, "trials": 4, "tool_reads": 12},
        "broad": {"correct": 4, "trials": 4, "tool_reads": 16},
    }
    by_trial = {(row["incident"], row["policy"]): row for row in report["read_trials"]}
    for incident, expected in (
        ("targeted-is-enough", "db_latency"),
        ("second-source-decisive", "unknown"),
        ("second-source-contradicts", "db_latency"),
        ("second-source-noise", "db_latency"),
    ):
        targeted = by_trial[incident, "targeted"]
        extended = by_trial[incident, "targeted-plus-queue"]
        broad = by_trial[incident, "broad"]
        stop = by_trial[incident, "stop"]
        assert all(
            row["trace"][0] == stop["trace"][0] for row in (targeted, extended, broad)
        )
        assert targeted["cause"] == expected
        assert extended["correct"] and broad["correct"]
        assert extended["trace"][:2] == targeted["trace"]
        assert extended["trace"][-1]["name"] == "read_queue"
