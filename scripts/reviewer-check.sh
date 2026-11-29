#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python_bin="${LAB_PYTHON:-python3}"
"$python_bin" scripts/check-evidence.py
"$python_bin" -m backend.reliability.verify
"$python_bin" -m backend.controls.verify
"$python_bin" -m backend.reliability.paired_report --fixtures backend/reliability/blind-cause-fixtures.json --evidence evidence/cause-contract-blind
"$python_bin" -m pytest -q backend/tests/test_reliability.py backend/tests/test_operator_triage.py backend/tests/test_decision_challenge.py backend/tests/test_explanation_audit.py backend/tests/test_follow_through_reports.py docs/reviewer-kit/test_worked_example.py
"$python_bin" -m pytest -q backend/tests/test_controls.py -k recorded_delayed_recovery
