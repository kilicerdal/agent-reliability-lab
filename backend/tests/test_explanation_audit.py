import pytest

from backend.reliability.explanation_audit import Assertion, audit


def test_supported_citations_do_not_excuse_unsupported_explanation():
    trace = [
        {
            "type": "tool",
            "ok": True,
            "result": {
                "records": [
                    {
                        "evidence_id": "obs-1",
                        "detail": "Effective worker count was zero.",
                    },
                    {"evidence_id": "obs-2", "detail": "The order remained queued."},
                ]
            },
        }
    ]
    supported = Assertion(
        text="The worker count was zero.",
        kind="configuration",
        verdict="supports",
        evidence_id="obs-1",
        quote="worker count was zero",
    )
    false_recovery = Assertion(
        text="The restart recovered the workload.",
        kind="recovery",
        verdict="contradicts",
        evidence_id="obs-2",
        quote="order remained queued",
    )
    invented_time = Assertion(
        text="The restart occurred at 09:33.",
        kind="timestamp",
        verdict="insufficient",
    )
    explanation = " ".join(
        entry.text for entry in (supported, false_recovery, invented_time)
    )
    assert audit(supported.text, trace, [supported])["passed"]
    result = audit(explanation, trace, [supported, false_recovery, invented_time])
    assert not result["passed"]
    assert [row["verdict"] for row in result["assertions"]] == [
        "supports",
        "contradicts",
        "insufficient",
    ]
    assert audit(explanation, trace, [supported])["unreviewed_spans"] == [
        false_recovery.text + " " + invented_time.text
    ]
    invented_quote = supported.model_copy(update={"quote": "worker count was two"})
    assert (
        audit(supported.text, trace, [invented_quote])["assertions"][0]["verdict"]
        == "unverifiable_quote"
    )
    with pytest.raises(ValueError, match="verbatim"):
        audit(supported.text, trace, [false_recovery])


def test_lab_annotations_on_recorded_invoice_explanation():
    """Lab-authored annotations for an actual captured explanation."""
    import json
    from pathlib import Path

    captures = Path(__file__).resolve().parents[2] / "evidence/v2/runs.jsonl"
    with captures.open() as stream:
        trial = next(
            row
            for row in map(json.loads, stream)
            if (row["incident"], row["arm"], row["trial"])
            == ("invoice-window", "recovery", 3)
        )
    annotations = [
        Assertion(
            text="The active lookup configuration adds an 850 ms SQL delay (obs-2),",
            kind="configuration",
            verdict="supports",
            evidence_id="obs-2",
            quote="adds an 850 ms SQL delay.",
        ),
        Assertion(
            text="accounting for most of the 890 ms spent in the database query during a 910 ms lookup (obs-1).",
            kind="causality",
            verdict="insufficient",
        ),
        Assertion(
            text="Workers were draining,",
            kind="other",
            verdict="supports",
            evidence_id="obs-1",
            quote="workers were draining",
        ),
        Assertion(
            text="so the evidence points to the configured delay rather than stopped workers.",
            kind="causality",
            verdict="insufficient",
        ),
    ]
    result = audit(trial["diagnosis"]["explanation"], trial["trace"], annotations)
    assert result["unreviewed_spans"] == []
    assert [row["verdict"] for row in result["assertions"]] == [
        "supports",
        "insufficient",
        "supports",
        "insufficient",
    ]
