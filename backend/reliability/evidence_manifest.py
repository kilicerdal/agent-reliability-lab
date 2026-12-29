"""Seal and verify repository files used by published offline comparisons."""

import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "evidence/comparison-manifest.json"
ASSURANCE = "evidence/assurance/"
RELIABILITY = "backend/reliability/"
ESCALATION_INPUTS = tuple(
    RELIABILITY + "escalation-fixtures/" + name
    for name in ("observations.json", "answers.json", "policy.json")
)
CAPTURE_FILES = ("manifest.json", "summary.json", "runs.jsonl")
COMMON_GRADERS = (
    RELIABILITY + "assurance.py",
    RELIABILITY + "blind_intake.py",
    RELIABILITY + "incident_quality.py",
    "backend/lab/contracts.py",
    "requirements.lock.txt",
)


def entry(folder, files, extras, modules, command):
    return {
        "files": (
            *(folder + "/" + name for name in files),
            *extras,
            *(RELIABILITY + module + ".py" for module in modules),
        ),
        "command": command,
    }


COMPARISONS = {
    "v2": entry(
        "evidence/v2",
        ("summary.json", "runs.jsonl"),
        (RELIABILITY + "incidents.json",),
        ("verify", "evaluate"),
        "python -m backend.reliability.verify",
    ),
    "blind-cause-contract": entry(
        "evidence/cause-contract-blind",
        ("summary.json", "runs.jsonl", "paired.json"),
        (RELIABILITY + "blind-cause-fixtures.json",),
        ("verify", "evaluate", "paired_report", "agent"),
        "python -m backend.reliability.paired_report --fixtures backend/reliability/blind-cause-fixtures.json --evidence evidence/cause-contract-blind",
    ),
    "model-recovery": entry(
        ASSURANCE + "live-recovery",
        CAPTURE_FILES,
        (),
        ("verify_recovery", "recovery_benchmark", "live_challenges"),
        "python -m backend.reliability.verify_recovery evidence/assurance/live-recovery",
    ),
    "paired-citation-review": entry(
        ASSURANCE + "citation-review-paired",
        (*CAPTURE_FILES, "observations.json", "answers.json"),
        (),
        ("verify_paired_citations", "recovery_benchmark"),
        "python -m backend.reliability.verify_paired_citations evidence/assurance/citation-review-paired",
    ),
    "live-escalation": entry(
        ASSURANCE + "live-escalation",
        CAPTURE_FILES,
        ESCALATION_INPUTS,
        ("live_escalation", "recovery_benchmark"),
        "python -m backend.reliability.live_escalation --replay --output evidence/assurance/live-escalation",
    ),
    "evidence-handoff": entry(
        ASSURANCE + "evidence-handoff",
        CAPTURE_FILES,
        (*ESCALATION_INPUTS, ASSURANCE + "live-escalation/runs.jsonl"),
        ("evidence_handoff", "live_escalation", "recovery_benchmark"),
        "python -m backend.reliability.evidence_handoff --replay --output evidence/assurance/evidence-handoff",
    ),
    "conflict-followthrough": entry(
        ASSURANCE + "conflict-followthrough",
        ("before.json", "replay.json"),
        (*ESCALATION_INPUTS[:2], ASSURANCE + "live-escalation/runs.jsonl"),
        ("conflict_replay", "conflict_resolution", "explanation_audit"),
        "python -m backend.reliability.conflict_replay --with-controls",
    ),
    "window-read-challenge": entry(
        ASSURANCE + "window-read-challenge",
        ("replay.json",),
        (),
        ("window_read_challenge",),
        "python -m backend.reliability.window_read_challenge",
    ),
}


for capture, fixtures in (
    ("cause-contract", "incidents.json"),
    ("cause-contract-mixed", "mixed-signals.json"),
):
    COMPARISONS[capture] = entry(
        f"evidence/{capture}",
        ("summary.json", "runs.jsonl"),
        (RELIABILITY + fixtures,),
        ("verify", "evaluate"),
        f"python -m backend.reliability.verify --fixtures backend/reliability/{fixtures} --evidence evidence/{capture}",
    )

for capture in ("citation-review-fixed-cap", "citation-review-matched-budget"):
    COMPARISONS[capture] = entry(
        ASSURANCE + capture,
        CAPTURE_FILES,
        (),
        ("verify_recovery", "recovery_benchmark", "live_challenges"),
        f"python -m backend.reliability.verify_recovery {ASSURANCE}{capture}",
    )

COMPARISONS["targeted-read-controlled"] = entry(
    ASSURANCE + "targeted-read-controlled",
    CAPTURE_FILES,
    (
        RELIABILITY + "quality-fixtures/observations.json",
        RELIABILITY + "quality-fixtures/answers.json",
    ),
    ("targeted_experiment", "recovery_benchmark"),
    "python -m backend.reliability.targeted_experiment --replay --output evidence/assurance/targeted-read-controlled",
)
COMPARISONS["selective-stress"] = entry(
    ASSURANCE + "selective-stress",
    (*CAPTURE_FILES, "quality.json"),
    (
        RELIABILITY + "quality-fixtures/observations.json",
        RELIABILITY + "quality-fixtures/answers.json",
        RELIABILITY + "quality-fixtures/selective-routing.json",
    ),
    ("quality_report", "recovery_benchmark"),
    "python -m backend.reliability.quality_report evidence/assurance/selective-stress",
)


COMPARISONS["conflict-challenge-matrix"] = entry(
    ASSURANCE + "conflict-challenge",
    ("summary.json",),
    (),
    ("conflict_challenge", "conflict_resolution", "window_read_challenge"),
    "python -m backend.reliability.conflict_challenge",
)

COMPARISONS["multistep-recovery"] = entry(
    ASSURANCE + "multistep-recovery",
    ("replay.json",),
    ("backend/lab/budget.py",),
    ("multistep_recovery", "agent", "live_escalation", "window_read_challenge"),
    "python -m backend.reliability.multistep_recovery",
)


def build(root=ROOT):
    comparisons = {}
    for name, spec in COMPARISONS.items():
        files = {}
        for filename in sorted({*spec["files"], *COMMON_GRADERS}):
            try:
                files[filename] = hashlib.sha256(
                    (root / filename).read_bytes()
                ).hexdigest()
            except FileNotFoundError as exc:
                raise ValueError(f"{name}: missing {filename}") from exc
        comparisons[name] = {"command": spec["command"], "sha256": files}
    return {"version": 1, "comparisons": comparisons}


def verify(manifest, root=ROOT):
    expected = build(root)
    if manifest == expected:
        return
    if manifest.get("version") != expected["version"]:
        raise ValueError("Unsupported comparison manifest version")
    if manifest.get("comparisons", {}).keys() != expected["comparisons"].keys():
        raise ValueError("Comparison manifest has missing or unexpected comparisons")
    for name, entry in expected["comparisons"].items():
        recorded = manifest["comparisons"][name]
        if recorded.get("command") != entry["command"]:
            raise ValueError(f"{name}: reproduction command differs")
        files = recorded.get("sha256", {})
        if files.keys() != entry["sha256"].keys():
            raise ValueError(f"{name}: file inventory differs")
        for filename, digest in entry["sha256"].items():
            if files[filename] != digest:
                raise ValueError(f"{name}: digest mismatch for {filename}")
    raise ValueError("Unexpected comparison manifest fields")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--generate", action="store_true", help="Print the current manifest"
    )
    args = parser.parse_args()
    if args.generate:
        print(json.dumps(build(), indent=2))
    else:
        verify(json.loads(MANIFEST.read_text()))
        print(f"Verified {len(COMPARISONS)} comparison manifests.")


if __name__ == "__main__":
    main()
