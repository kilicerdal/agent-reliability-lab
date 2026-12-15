import json
from pathlib import Path

from backend.reliability.conflict_challenge import report

CAPTURE = (
    Path(__file__).resolve().parents[2]
    / "evidence/assurance/conflict-challenge/summary.json"
)


def test_conflict_challenge_reproduces_all_pairs_and_variants():
    result = report()
    assert result == json.loads(CAPTURE.read_text())
    assert result["passed"] == result["cases"] == 54
    assert len({row["case"] for row in result["trials"]}) == 54
    for row in result["trials"]:
        final = row["checkpoints"][-1]
        if row["variant"] == "rival-read-later":
            assert [stage["reads"] for stage in row["checkpoints"]] == [2, 3]
            assert [stage["cause"] for stage in row["checkpoints"]] == [
                row["initial_cause"],
                "unknown",
            ]
        elif row["variant"] == "unresolved-order":
            assert final["cause"] == "unknown"
        else:
            assert final["cause"] == row["initial_cause"]
