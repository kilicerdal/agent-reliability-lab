from itertools import combinations

import pytest

from backend.reliability.decision_challenge import (
    MECHANISMS,
    Fault,
    choose_cause,
    controlled_reads,
    needs_targeted_read,
)


@pytest.mark.parametrize("left,right", tuple(combinations(MECHANISMS, 2)))
@pytest.mark.parametrize("onsets", [(3, 5), (5, 3), (3, 3)])
def test_attribution_changes_with_impact_and_abstains_on_ambiguity(left, right, onsets):
    first, second = onsets
    assert (
        choose_cause([Fault(left, first, True), Fault(right, second, False)], 0, 6)
        == left
    )
    assert (
        choose_cause([Fault(left, first, False), Fault(right, second, True)], 0, 6)
        == right
    )
    assert (
        choose_cause([Fault(left, first, True), Fault(right, second, True)], 0, 6)
        == "unknown"
    )


def test_state_change_between_incident_windows():
    snapshots = [Fault("db_latency", 5, True), Fault("worker_stopped", 12, True)]
    assert choose_cause(snapshots, 0, 10) == "db_latency"
    assert choose_cause(snapshots, 10, 15) == "worker_stopped"
    assert choose_cause(snapshots, 6, 11) == "unknown"


def test_controlled_read_arms_trade_reads_for_visibility():
    rows = controlled_reads()
    assert len(rows) == 36
    for policy, passes, reads in (("stop", 8, 1), ("targeted", 8, 2), ("broad", 12, 4)):
        group = [row for row in rows if row["policy"] == policy]
        assert sum(row["correct"] for row in group) == passes
        assert {row["reads"] for row in group} == {reads}
    assert needs_targeted_read({"db_wait"}, {"db_setting"})
    assert not needs_targeted_read({"db_wait"}, {"route_misconfigured"})
