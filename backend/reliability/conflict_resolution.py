"""Abstain when observed current evidence explicitly leaves competing causes unresolved."""

import re

from .assurance import ClaimCitation, SupportedDiagnosis, observed_records
from .incident_quality import current_records, evidence_decision

ORDER_GAP = re.compile(
    r"(relative onset cannot be established|timestamps cannot establish whether|"
    r"does not resolve whether .* took effect first|effective order is unavailable)",
    re.IGNORECASE,
)


def resolve_conflict(incident, diagnosis, trace):
    if diagnosis is None or incident.window is None:
        return diagnosis

    scoped_trace = []
    for event in trace:
        if event["type"] != "tool" or not event.get("ok"):
            continue
        source = incident.tools.get(event.get("name"), ())
        known = {
            record.evidence_id: record.model_dump(mode="json", exclude_none=True)
            for record in source
        }
        scoped_trace.append(
            {
                **event,
                "result": {
                    "records": [
                        record
                        for record in event["result"].get("records", [])
                        if known.get(record["evidence_id"]) == record
                    ]
                },
            }
        )
    _, inconsistent = observed_records(trace)
    records = {
        key: record
        for key, record in current_records(incident, scoped_trace).items()
        if key not in inconsistent
    }
    causes = evidence_decision(incident, records=records)["matched_rules"]
    if len(causes) < 2:
        return diagnosis

    gaps = {}
    for event in scoped_trace:
        kind = {"read_logs": "mechanism", "read_deployments": "configuration"}.get(
            event.get("name")
        )
        if kind is None:
            continue
        for observation in event["result"].get("records", []):
            record = records.get(observation["evidence_id"])
            if record and ORDER_GAP.search(record.detail):
                gaps.setdefault(kind, record)

    if set(gaps) != {"mechanism", "configuration"}:
        return diagnosis
    if gaps["mechanism"].evidence_id == gaps["configuration"].evidence_id:
        return diagnosis

    labels = ", ".join(cause.replace("_", " ") for cause in causes)
    return SupportedDiagnosis(
        cause="unknown",
        explanation=(
            f"Current evidence supports competing mechanisms: {labels}. "
            "The workload and deployment records leave their order unresolved."
        ),
        evidence_ids=[record.evidence_id for record in gaps.values()],
        alternative=f"Any of these mechanisms may contribute: {labels}.",
        next_check=(
            "Compare the first workload impact and effective configuration changes "
            "on a synchronized timeline for this incident."
        ),
        claims=[
            ClaimCitation(
                kind=kind, evidence_id=record.evidence_id, quote=record.detail
            )
            for kind, record in gaps.items()
        ],
    )
