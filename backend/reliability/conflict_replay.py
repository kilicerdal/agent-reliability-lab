"""Regrade recorded conflict trials before and after the scoped conflict guard."""

import argparse
import json
from pathlib import Path

from .assurance import SupportedDiagnosis, grade_claims
from .blind_intake import load_suite
from .conflict_resolution import resolve_conflict
from .explanation_audit import Assertion, Citation, audit

ROOT = Path(__file__).resolve().parents[2]
CAPTURE = ROOT / "evidence/assurance/conflict-followthrough"
FIXTURES = Path(__file__).with_name("escalation-fixtures")


def replay():
    cases, answers, _ = load_suite(
        FIXTURES / "observations.json", FIXTURES / "answers.json"
    )
    cases_by_id = {case.id: case for case in cases}
    results = []
    for row in json.loads((CAPTURE / "before.json").read_text()):
        case = cases_by_id[row["incident"]]
        answer = answers[case.id]
        trace = row["trace"]
        before = SupportedDiagnosis.model_validate(row["diagnosis"])
        old_grade = grade_claims(before, answer.cause, trace, answer.judgments)
        if old_grade != row["verdict"]:
            raise ValueError(f"Recorded verdict differs for {case.id}")
        after = resolve_conflict(case, before, trace)
        new_grade = grade_claims(after, answer.cause, trace, answer.judgments)
        annotations = [
            Assertion(
                text=after.explanation,
                kind="causality",
                verdict="supports" if new_grade["passed"] else "insufficient",
                citations=[
                    Citation(evidence_id=claim.evidence_id, quote=claim.quote)
                    for claim in after.claims
                ],
            )
        ]
        results.append(
            {
                "incident": case.id,
                "model": row["model"],
                "policy": row["policy"],
                "before": before.model_dump(),
                "after": after.model_dump(),
                "before_grade": old_grade,
                "after_grade": new_grade,
                "audit": audit(
                    after.explanation, trace, annotations, window=case.window
                ),
            }
        )
    return results


def replay_controls():
    cases, answers, _ = load_suite(
        FIXTURES / "observations.json", FIXTURES / "answers.json"
    )
    cases_by_id = {case.id: case for case in cases}
    capture = CAPTURE.parent / "live-escalation/runs.jsonl"
    results = []
    for line in capture.read_text().splitlines():
        row = json.loads(line)
        incident = row["incident"]
        answer = answers[incident]
        if answer.cause == "unknown":
            continue
        for arm in ("luna", "sol"):
            run = row[arm]
            before = SupportedDiagnosis.model_validate(run["diagnosis"])
            old_grade = grade_claims(
                before, answer.cause, run["trace"], answer.judgments
            )
            if old_grade != run["verdict"]:
                raise ValueError(
                    f"Recorded control verdict differs for {incident}/{arm}"
                )
            after = resolve_conflict(cases_by_id[incident], before, run["trace"])
            new_grade = grade_claims(
                after, answer.cause, run["trace"], answer.judgments
            )
            results.append(
                {
                    "incident": incident,
                    "model": run["model"],
                    "unchanged": before == after,
                    "before_grade": old_grade,
                    "after_grade": new_grade,
                }
            )
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--with-controls", action="store_true")
    args = parser.parse_args()
    conflicts = replay()
    if not args.with_controls:
        print(json.dumps(conflicts, indent=2))
        return 0
    controls = replay_controls()
    passed = (
        len(conflicts) == 8
        and all(
            row["after_grade"]["passed"] and row["audit"]["passed"] for row in conflicts
        )
        and len(controls) == 16
        and len({(row["incident"], row["model"]) for row in controls}) == len(controls)
        and all(
            row["unchanged"]
            and row["before_grade"]["passed"]
            and row["after_grade"]["passed"]
            for row in controls
        )
    )
    print(
        json.dumps(
            {"passed": passed, "conflicts": conflicts, "controls": controls}, indent=2
        )
    )
    return int(not passed)


if __name__ == "__main__":
    raise SystemExit(main())
