# Contributing

Start with the [current recorded workbench](https://kilicerdal.github.io/agent-reliability-lab/) and the [release scorecard](docs/release-scorecard.md). Open a focused issue for a reproducible defect, an evidence question, or a proposed change. Include the version and distinguish a recorded result from a fresh execution.

## Local setup

Use Python 3.13 and Node 24. The database integration tests additionally need the isolated PostgreSQL and inventory services described in the README.

```sh
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock.txt
npm --prefix dashboard ci
```

`requirements.txt` is the updater entry point and includes the canonical `requirements.lock.txt`. Both use the .txt extension that Dependabot fetches and evaluates. The legacy `requirements.lock` is an include-only compatibility entry point; do not maintain a second list of pins. Dependency PRs must pass the existing native and Compose workflows. React/React DOM and Playwright/accessibility packages need coordinated compatibility checks. No automatic dependency merge is enabled.

## Check without an API key

```sh
.venv/bin/python scripts/check-evidence.py
.venv/bin/python -m backend.reliability.verify
.venv/bin/python -m backend.controls.verify
.venv/bin/python -m pytest -q
.venv/bin/ruff check backend
.venv/bin/ruff format --check backend
npm --prefix dashboard run build:public
```

Database tests skip when their integration environment is absent; report skipped tests explicitly. Full validation, including native database, Compose and browser checks, is defined in `.github/workflows/verify.yml`. Consult [offline reproduction](docs/reproduce-evidence.md) for individual experiment replay commands. None of these replay checks requires a live model call.

## Evidence and paid execution

Preserve frozen captures, protocol keys, source identifiers and dates. A new experiment gets a new output directory. Record denominators, failures, model identifiers, observed usage and the limits of the grader. Do not relabel older captures as results of a newer version or change a test expectation merely to produce a passing badge.

Tests and public viewing must not initiate paid model requests. A live experiment requires separately authorized credentials and an operating allowance; it must retain the existing cost ledger and permission boundaries. Do not commit local env files, `.private`, secrets or private traces. Proposed public execution, schedulers, new model providers and authorization changes need explicit review.

Describe what changed, why, commands run and any unverified or skipped scope in the PR. For a viewer change, verify desktop/mobile layouts, keyboard navigation and the existing static-network guard. Original V1 screenshots remain historical illustrations; current screenshots must identify the current viewer.

The current comparison manifest fingerprints the canonical lock. When a dependency changes intentionally, run all offline graders, regenerate the current manifest with `python -m backend.reliability.evidence_manifest --generate > evidence/comparison-manifest.json`, and review that diff. Do not rewrite historical capture manifests or model outputs.

The initial repaired updater run generated HTTPX, Uvicorn and MCP candidates. Dependency-only edits correctly fail the current inventory digest until a maintainer qualifies and reseals them. MCP and mcp-types require an exact matching version and are grouped; updating one alone is not a valid resolver result. Qualify the pair, regenerate the current inventory, and rerun the offline grades plus integration gates before merge.
