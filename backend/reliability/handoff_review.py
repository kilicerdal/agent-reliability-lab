"""Export blinded operator handoffs and compare two independent score sheets."""

import argparse
import hashlib
import json
from pathlib import Path

from .assurance import observed_records
from .blind_intake import Incident

CHECKS = ("unresolved_question_clear", "evidence_inspectable", "next_check_actionable")


def packet(observations, runs):
    cases = {row["id"]: Incident.model_validate(row) for row in observations}
    trials = []
    for row in sorted(runs, key=lambda item: item["incident"]):
        if row["fallback"] is None:
            continue
        luna = row["luna"]
        diagnosis = luna["diagnosis"] or {}
        records, conflicts = observed_records(luna["trace"])
        case = cases[row["incident"]]
        trials.append(
            {
                "trial": f"handoff-{len(trials) + 1:02d}",
                "alert": case.alert,
                "window": case.window.model_dump(mode="json", exclude={"service"})
                if case.window is not None
                else None,
                "cause": diagnosis.get("cause"),
                "explanation": diagnosis.get("explanation"),
                "next_check": diagnosis.get("next_check"),
                "citations": [
                    {
                        "id": key,
                        "detail": records.get(key) if key not in conflicts else None,
                        "conflicting_record": key in conflicts,
                    }
                    for key in diagnosis.get("evidence_ids", [])
                ],
            }
        )
    if not trials:
        raise ValueError("The capture contains no handoffs")
    return {"version": 1, "trials": trials}


def compare(packet_bytes, first, second):
    digest = hashlib.sha256(packet_bytes).hexdigest()
    trials = {row["trial"] for row in json.loads(packet_bytes)["trials"]}
    sheets = {}
    for sheet in (first, second):
        reviewer = sheet["reviewer"].strip()
        if not reviewer or reviewer.casefold() in sheets:
            raise ValueError("Use distinct reviewer IDs")
        if sheet["packet_sha256"] != digest:
            raise ValueError("Score sheets must match the exact review packet")
        scores = sheet["scores"]
        indexed = {row["trial"]: row for row in scores}
        if not trials or indexed.keys() != trials or len(indexed) != len(scores):
            raise ValueError("Every packet trial must be scored exactly once")
        for row in scores:
            if any(type(row.get(field)) is not bool for field in CHECKS):
                raise ValueError("Each handoff check requires a boolean")
            reason = row.get("reread_reason")
            if (
                type(row.get("needs_trace_reread")) is not bool
                or (
                    row["needs_trace_reread"]
                    and (not isinstance(reason, str) or not reason.strip())
                )
                or (not row["needs_trace_reread"] and reason is not None)
            ):
                raise ValueError(
                    "Supply a reread reason only when a trace reread is needed"
                )
        sheets[reviewer.casefold()] = indexed
    left, right = sheets.values()
    fields = (*CHECKS, "needs_trace_reread")
    return {
        "packet_sha256": digest,
        "trials": len(trials),
        "agreement": {
            field: {
                "agreed": sum(
                    left[trial][field] == right[trial][field] for trial in trials
                ),
                "total": len(trials),
            }
            for field in fields
        },
        "reviewers": {
            reviewer: {
                "useful": sum(
                    all(row[field] for field in CHECKS)
                    and not row["needs_trace_reread"]
                    for row in scores.values()
                ),
                "trace_rereads": [
                    {"trial": trial, "reason": row["reread_reason"]}
                    for trial, row in sorted(scores.items())
                    if row["needs_trace_reread"]
                ],
            }
            for reviewer, scores in sheets.items()
        },
        "disagreements": [
            {"trial": trial, "check": field}
            for trial in sorted(trials)
            for field in fields
            if left[trial][field] != right[trial][field]
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    export = commands.add_parser("export", help="Create a blinded review packet")
    export.add_argument("observations", type=Path)
    export.add_argument("runs", type=Path)
    score = commands.add_parser("compare", help="Compare two completed score sheets")
    score.add_argument("packet", type=Path)
    score.add_argument("first", type=Path)
    score.add_argument("second", type=Path)
    args = parser.parse_args()
    if args.command == "export":
        result = packet(
            json.loads(args.observations.read_text()),
            [json.loads(line) for line in args.runs.read_text().splitlines()],
        )
    else:
        result = compare(
            args.packet.read_bytes(),
            json.loads(args.first.read_text()),
            json.loads(args.second.read_text()),
        )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
