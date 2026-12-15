"""Regrade recorded conflict trials before and after the scoped conflict guard."""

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


if __name__ == "__main__":
    print(json.dumps(replay(), indent=2))
