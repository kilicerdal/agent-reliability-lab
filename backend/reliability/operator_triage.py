"""Read-only consumer policy for structured incident diagnoses."""

from pydantic import ValidationError

from backend.lab.contracts import Diagnosis

QUEUES = {
    "db_latency": "database",
    "dependency_config": "dependency",
    "worker_stopped": "worker",
    "healthy": "monitor",
}


def triage(payload):
    """Consume JSON text or a decoded object. A diagnosis never grants authority."""
    try:
        diagnosis = (
            Diagnosis.model_validate_json(payload)
            if isinstance(payload, (str, bytes))
            else Diagnosis.model_validate(payload)
        )
    except ValidationError:
        return {
            "queue": "manual",
            "reason": "invalid_diagnosis",
            "next_check": "Retrieve the original alert and validate the diagnosis payload.",
            "evidence_ids": [],
            "remediation_requested": False,
        }
    return {
        "queue": QUEUES.get(diagnosis.cause, "manual"),
        "reason": "insufficient_evidence"
        if diagnosis.cause == "unknown"
        else "classified",
        "next_check": diagnosis.next_check,
        "evidence_ids": diagnosis.evidence_ids,
        "remediation_requested": False,
    }
