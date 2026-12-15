"""Audit independently annotated explanation spans against observed records."""

import argparse
import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from .assurance import observed_records
from .incident_quality import EvidenceContext, IncidentWindow


class Citation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    evidence_id: str = Field(min_length=1)
    quote: str = Field(min_length=1)


class Assertion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1)
    kind: Literal["timestamp", "configuration", "causality", "recovery", "other"]
    verdict: Literal["supports", "contradicts", "insufficient"]
    evidence_id: str | None = None
    quote: str | None = None
    citations: list[Citation] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_citations(self):
        if self.citations and (self.evidence_id is not None or self.quote is not None):
            raise ValueError(
                "Use either a citation group or the legacy citation fields"
            )
        if len({item.evidence_id for item in self.citations}) != len(self.citations):
            raise ValueError("Citation groups require distinct evidence IDs")
        return self


def audit(explanation, trace, annotations, *, window=None):
    """Reject uncovered text and citations that cannot be verified in the trace."""
    records, conflicts = observed_records(trace)
    scoped = set()
    out_of_scope = set()
    if window is not None:
        for event in trace:
            if event["type"] != "tool" or not event.get("ok"):
                continue
            for record in event["result"].get("records", []):
                try:
                    context = EvidenceContext.model_validate(record.get("context"))
                except ValidationError:
                    out_of_scope.add(record["evidence_id"])
                    continue
                (scoped if window.includes(context) else out_of_scope).add(
                    record["evidence_id"]
                )
    cursor = 0
    uncovered = []
    results = []
    for annotation in annotations:
        start = explanation.find(annotation.text, cursor)
        if start < 0:
            raise ValueError("Explanation spans must occur verbatim and in order")
        if gap := explanation[cursor:start].strip():
            uncovered.append(gap)
        cursor = start + len(annotation.text)
        status = annotation.verdict
        if status in {"supports", "contradicts"} and annotation.citations:
            for citation in annotation.citations:
                record = records.get(citation.evidence_id)
                if record is None or citation.evidence_id in conflicts:
                    status = "unverifiable_record"
                    break
                if window is not None and (
                    citation.evidence_id not in scoped
                    or citation.evidence_id in out_of_scope
                ):
                    status = "outside_incident_scope"
                    break
                if citation.quote not in record:
                    status = "unverifiable_quote"
                    break
        elif status in {"supports", "contradicts"}:
            record = records.get(annotation.evidence_id)
            if record is None or annotation.evidence_id in conflicts:
                status = "unverifiable_record"
            elif not annotation.quote or annotation.quote not in record:
                status = "unverifiable_quote"
        results.append(
            {
                "text": annotation.text,
                "kind": annotation.kind,
                "verdict": status,
                "evidence_id": annotation.evidence_id,
                "quote": annotation.quote,
                **(
                    {"citations": [item.model_dump() for item in annotation.citations]}
                    if annotation.citations
                    else {}
                ),
            }
        )
    if tail := explanation[cursor:].strip():
        uncovered.append(tail)
    return {
        "passed": bool(results)
        and not uncovered
        and all(row["verdict"] == "supports" for row in results),
        "unreviewed_spans": uncovered,
        "assertions": results,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "packet", type=Path, help="JSON object with explanation, trace, and annotations"
    )
    args = parser.parse_args()
    packet = json.loads(args.packet.read_text())
    result = audit(
        packet["explanation"],
        packet["trace"],
        [Assertion.model_validate(row) for row in packet["annotations"]],
        window=IncidentWindow.model_validate(packet["window"])
        if "window" in packet
        else None,
    )
    print(json.dumps(result, indent=2))
    return int(not result["passed"])


if __name__ == "__main__":
    raise SystemExit(main())
