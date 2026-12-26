import json
from pathlib import Path

from backend.reliability.multistep_recovery import report

CAPTURE = (
    Path(__file__).resolve().parents[2]
    / "evidence/assurance/multistep-recovery/replay.json"
)


def test_recovery_benchmark_reproduces_recorded_results():
    result = report()
    assert result == json.loads(CAPTURE.read_text())
    assert result["cases"] == result["passed"] == 8
    assert result["escalations"] == 5
    assert result["unknown"] == 3
    assert result["strict_passes"] == 7
    rows = {row["incident"]: row for row in result["trials"]}
    for row in rows.values():
        assert all(row["checks"].values())
        assert row["retries"] <= 1
        assert row["escalated"] == (row["trace"][-1]["name"] == "read_queue")
    assert rows["partial-corroborated"]["trace"][1]["result"]["partial"]
    assert not rows["partial-corroborated"]["escalated"]
    assert rows["stale-retry"]["diagnosis"]["evidence_ids"] == ["queue-wait", "db-lock"]
    assert rows["partial-competing-route"]["handoff"]["conflicting_causes"] == [
        "db_latency",
        "dependency_config",
    ]
    assert rows["partial-competing-route"]["diagnosis"]["cause"] == "unknown"
    assert rows["unavailable-source"]["retries"] == 0
    exhausted = rows["retry-exhausted"]
    assert [event["result"].get("error") for event in exhausted["trace"][:3]] == [
        "timeout",
        "timeout",
        "retry_limit_reached",
    ]
    assert not exhausted["trace"][2]["ok"]
    assert not exhausted["strict_pass"]
