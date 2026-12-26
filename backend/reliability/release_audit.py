"""Verify sealed comparison files and reproduce published results offline."""

import argparse
import hashlib
import json
import os
import shlex
import subprocess
import sys
from pathlib import Path

from .evidence_manifest import ASSURANCE, COMPARISONS, MANIFEST, ROOT, verify

PUBLISHED_OUTPUTS = {
    "multistep-recovery": ASSURANCE + "multistep-recovery/replay.json",
    "blind-cause-contract": "evidence/cause-contract-blind/paired.json",
    "live-escalation": ASSURANCE + "live-escalation/summary.json",
    "evidence-handoff": ASSURANCE + "evidence-handoff/summary.json",
    "conflict-followthrough": ASSURANCE + "conflict-followthrough/replay.json",
    "window-read-challenge": ASSURANCE + "window-read-challenge/replay.json",
    "targeted-read-controlled": ASSURANCE + "targeted-read-controlled/summary.json",
    "selective-stress": ASSURANCE + "selective-stress/quality.json",
    "conflict-challenge-matrix": ASSURANCE + "conflict-challenge/summary.json",
}


def compare_output(name, stdout, expected):
    actual = json.loads(stdout)
    if name == "conflict-followthrough" and isinstance(actual, dict):
        actual = actual["conflicts"]
    return json.dumps(actual, sort_keys=True) == json.dumps(expected, sort_keys=True)


def audit(root=ROOT, *, timeout=60):
    manifest_path = root / MANIFEST.relative_to(ROOT)
    result = {
        "schema_version": 1,
        "manifest_sha256": None,
        "checks": [],
        "passed": False,
    }
    try:
        manifest_bytes = manifest_path.read_bytes()
        result["manifest_sha256"] = hashlib.sha256(manifest_bytes).hexdigest()
        manifest = json.loads(manifest_bytes)
        verify(manifest, root)
    except (OSError, ValueError, TypeError, AttributeError) as exc:
        return {**result, "integrity_error": str(exc)}

    # Run only verified offline commands and keep assertion-based graders enabled.
    env = {
        key: value
        for key, value in os.environ.items()
        if key != "PYTHONOPTIMIZE" and not key.startswith("OPENAI_")
    }
    for name, spec in COMPARISONS.items():
        entry = {"comparison": name, "passed": False}
        result["checks"].append(entry)
        expected_path = PUBLISHED_OUTPUTS.get(name)
        if expected_path:
            entry["published_output"] = expected_path
            if expected_path not in manifest["comparisons"][name]["sha256"]:
                entry["error"] = (
                    "Published output is absent from the verified inventory."
                )
                continue
        try:
            _, *arguments = shlex.split(spec["command"])
            process = subprocess.run(
                [sys.executable, *arguments],
                cwd=root,
                env=env,
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
            )
            if process.returncode:
                entry["error"] = (
                    f"Verification command exited with status {process.returncode}."
                )
                diagnostic = (process.stderr or process.stdout).strip()
                if diagnostic:
                    entry["diagnostic"] = diagnostic[-2000:]
                continue
            if expected_path and not compare_output(
                name, process.stdout, json.loads((root / expected_path).read_text())
            ):
                entry["error"] = "Reproduced JSON differs from the published result."
                continue
        except subprocess.TimeoutExpired:
            entry["error"] = f"Verification command timed out after {timeout} seconds."
            continue
        except (OSError, ValueError, KeyError, TypeError) as exc:
            entry["error"] = f"Could not verify command output: {exc}"
            continue
        entry["passed"] = True

    try:
        verify(manifest, root)
        if manifest_path.read_bytes() != manifest_bytes:
            raise ValueError("The manifest changed while the audit was running.")
    except (OSError, ValueError) as exc:
        return {**result, "integrity_error": str(exc)}
    result["passed"] = bool(result["checks"]) and all(
        row["passed"] for row in result["checks"]
    )
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, help="Write the result to a new JSON file"
    )
    args = parser.parse_args()
    result = audit()
    rendered = json.dumps(result, indent=2) + "\n"
    if args.output:
        with args.output.open("x") as output:
            output.write(rendered)
    else:
        print(rendered, end="")
    return int(not result["passed"])


if __name__ == "__main__":
    raise SystemExit(main())
