# Reviewer journey

## Inspect in five minutes

1. [Open the recorded V4.2 workbench](https://kilicerdal.github.io/agent-reliability-lab/#trial-workbench). Choose a synthetic incident and inspect its tool trace.
2. Compare a failed diagnosis with its known cause and citation checks. [Release scorecard](release-scorecard.md).
3. Inspect operator approval separately from workload recovery. A restart action alone is not a successful recovery.
4. Read the [evaluation limits](evaluation.md), then follow the offline reproduction route below.

The public viewer is static recorded evidence. Viewing it makes no model calls. The cases are lab-authored synthetic incidents; independently authored outside evaluation remains pending. Historical results are not general model accuracy claims.

## Offline setup and checks

From the repository root, use Python 3.13:

```sh
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock.txt
.venv/bin/python scripts/check-evidence.py
.venv/bin/python -m backend.reliability.release_audit
```

The first check validates the saved evidence; the release audit runs the registered offline comparisons and fails on mismatched digests or results. Neither requires an API key, PostgreSQL or a running model. On Windows use `.venv\Scripts\python.exe`.

[Full offline commands and provenance](reproduce-evidence.md) · [Native application and integration setup](../README.md#native-development) · [CI workflow](../.github/workflows/verify.yml).

The full native/application suite also uses Node 24, PostgreSQL 17 and the local inventory service as described in the README. Those integration requirements are separate from replaying the recorded evidence. New paid investigations require explicit configuration and execution; do not run them to inspect this portfolio.
