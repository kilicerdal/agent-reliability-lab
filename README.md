# Agent Reliability Lab

[![Lab verification](https://github.com/kilicerdal/agent-reliability-lab/actions/workflows/verify.yml/badge.svg)](https://github.com/kilicerdal/agent-reliability-lab/actions/workflows/verify.yml)
![Python 3.13](https://img.shields.io/badge/Python-3.13-3776AB)
![Next.js 16](https://img.shields.io/badge/Next.js-16-black)
[![MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

An AI incident investigator with an independent verdict. Synthetic failures are investigated through read-only tools and checked against known causes and workload state.

**Review in five minutes:** [Reviewer journey](docs/REVIEWER_GUIDE.md) · [Setup and test commands](docs/REVIEWER_GUIDE.md#offline-setup-and-checks) · [Evidence and limitations](docs/reproduce-evidence.md) · [Current main CI](https://github.com/kilicerdal/agent-reliability-lab/actions?query=branch%3Amain)

> Recorded synthetic experiments; lab-authored cases do not establish production readiness or general model accuracy.

[![Conceptual overview of agent-reliability-lab; not an execution screenshot](docs/assets/social-preview.png)](docs/REVIEWER_GUIDE.md)

**Start here: [open the V4.2 recorded workbench](https://kilicerdal.github.io/agent-reliability-lab/#trial-workbench).** No installation, API key or paid model request is needed. [Current release scorecard](docs/release-scorecard.md) · [Replay the evidence offline](docs/reproduce-evidence.md)

Built by **Erdal Kilic** with AI assistance for implementation, tests and documentation. Personal engineering work; no employer systems, customer records or production incidents.

**V2 evaluation:** A recovery-guided prompt passed **23/24** held-out runs compared with **19/24** for the V1 prompt, using the same model and tool fixtures. [Read the evaluation report](docs/v2-evaluation.md) · [Inspect the scorecard](evidence/v2/summary.json)

**V3 controls:** The local MCP tools are bound to one experiment. A separate operator confirmation enabled the worker once across concurrent retries, and the order completed once. [Read the V3 report](docs/v3-controls.md) · [Inspect the evidence](evidence/v3/)

**V4 evidence viewer:** Explore the investigation, compare held-out results, and replay recorded approval state in one static site. [Open the live viewer](https://kilicerdal.github.io/agent-reliability-lab/) · [Blind evaluation](https://kilicerdal.github.io/agent-reliability-lab/#blind-evaluation) · [Build and preview locally](docs/v4-viewer.md)

![V4.2 recorded trial workbench with filters and inspectable evidence](docs/assets/v4.2-workbench.png)

[Historical V1 dashboard overview](docs/assets/overview.png)

[Historical V1 desktop capture](docs/assets/dashboard-1440.png) · [Historical V1 mobile capture](docs/assets/dashboard-390.png)

**Agent assurance:** inspect the [citation grader, independent benchmark intake, real recovery comparisons, and database-scoped approval](docs/assurance.md).

**Release evidence:** open the [release scorecard](docs/release-scorecard.md) or [reproduce the recorded results offline](docs/reproduce-evidence.md).

**Benchmark platform:** [run, resume, replay, and compare sealed captures](docs/benchmark-platform.md).

**Independent evaluation:** use the [reviewer kit](docs/reviewer-kit/README.md) to author, seal, and grade blind incidents.

## Reviewer journey — five minutes

1. [Open the V4.2 workbench](https://kilicerdal.github.io/agent-reliability-lab/#trial-workbench). Filter a recorded trial and inspect its evidence; no local setup is required.
2. [Compare the held-out V2 results](https://kilicerdal.github.io/agent-reliability-lab/#comparison), including a failed diagnosis and its actual tool trace.
3. [Inspect the evidence-handoff experiment](https://kilicerdal.github.io/agent-reliability-lab/#evidence-handoff). Fewer fresh reads did not satisfy the citation-support and latency gates; the default stayed unchanged.
4. Explore the recorded operator-approval replay in the viewer. Distinguish an applied restart from a recovered workload.
5. Check the [release scorecard](docs/release-scorecard.md), [offline reproduction](docs/reproduce-evidence.md) and [evaluation limits](docs/evaluation.md). The captures are lab-authored synthetic cases, not a production-readiness certificate.

The sections below retain the original V1 workload and local runner instructions for historical reproduction. Start with the live recorded workbench to review the current project.

## Historical V1 workload

| Scenario | Actual local fault | Observable effect |
|---|---|---|
| Database slowdown | PostgreSQL executes a controlled `pg_sleep` in the query path | Measured lookup latency exceeds 100 ms |
| Worker unavailable | Synthetic worker is disabled by configuration | Accepted order remains queued |
| Dependency failure | Inventory region changes to an unsupported value | Real local HTTP request returns 503; order remains queued |
| Healthy control | No fault enabled | Query stays below threshold and order completes |

These are deliberately small **development scenarios**, not held-out cases or production-scale fault reproductions. The SQL delay models latency; it does not demonstrate finding an inefficient query plan. A bounded background worker invocation reproduces the queue behavior; this is not a Kubernetes process-failure test.

## Run the historical V1 lab locally

Requires Docker Engine with the Compose v2 plugin. The dashboard is local at **http://localhost:3310**.

```bash
docker compose up --build -d
```

The included four captures were produced by live `gpt-6.2-sol` calls against the actual local PostgreSQL/HTTP workload. The viewer serves those records; browsing it cannot invoke a model. No public paid execution endpoint exists.

Stop with `docker compose down`. This preserves the database volume and the local cost ledger. Do not delete `.private/budget.sqlite` to reset spending history.

### Native development

Tested with Python 3.13, Node 24 and PostgreSQL 17. Dependencies are pinned in `requirements.lock.txt` and `dashboard/package-lock.json`.

```bash
python3.13 -m venv .venv
.venv/bin/pip install -r requirements.lock.txt
npm --prefix dashboard ci
```

Use an isolated PostgreSQL database. `LAB_DATABASE_URL` is its owner connection; `LAB_READER_DSN` uses the separate `lab_reader` role. The initialization command creates that role and grants it SELECT on orders and observations, without access to injected fault configuration. See `.env.example` for **demo-only** local credentials; never use them in production.

Start the inventory service and results API in separate terminals from the repository root:

```bash
PYTHONPATH=backend .venv/bin/python -m uvicorn lab.inventory:app --host 127.0.0.1 --port 8811
PYTHONPATH=backend .venv/bin/python -m uvicorn lab.api:app --host 127.0.0.1 --port 8810
```

Then start the dashboard:

```bash
npm --prefix dashboard run build
npm --prefix dashboard run start
```

The optional macOS helper `scripts/local-postgres.sh` creates a fresh local cluster under `.private/`. It requires Homebrew PostgreSQL 17 and an unused port 5544. Local trust authentication is suitable only for this isolated loopback demonstration.

## Run a new investigation — paid, explicit action

Only synthetic alert text, tool schemas and synthetic tool observations are sent to OpenAI. Use an existing key through the environment or a local ignored env file. Never put it in source code, screenshots or browser JavaScript.

For Docker, set `OPENAI_API_KEY` in your shell first, then:

```bash
mkdir -p .private
docker compose run --rm -e OPENAI_API_KEY runner python -m lab.run database-slowdown
```

For native execution, set the two database DSNs and `OPENAI_API_KEY` in the shell, then:

```bash
PYTHONPATH=backend .venv/bin/python -m lab.run database-slowdown
# Explicitly run all four development cases:
scripts/evaluate.sh
```

New investigations use the cause-label contract by default and write captures to `.private/live-runs` unless `LAB_RESULTS_DIR` is set. The [blind comparison](docs/blind-cause-evaluation.md) measured 50/50 grounded diagnoses with the contract and 47/50 with the previous recovery prompt.

The CLI also accepts `--env-file /path/to/an/existing/ignored/env-file`; the key stays server-side and is not copied into the project. Neither CI nor the browser tests make paid model calls.

The runner uses the Responses API, strict structured output, an eight-request investigation limit, bounded context, 4,096 maximum output tokens per request, disabled SDK retries and an atomic SQLite reservation ledger. See [cost controls](docs/cost-controls.md) for assumptions and limits. The runner does not change account billing, enable auto-recharge, or schedule recurring calls.

## Architecture

```mermaid
flowchart LR
    H[Fault harness] --> P[(PostgreSQL orders)]
    H --> W[Bounded worker]
    W --> I[Synthetic inventory HTTP service]
    P --> T[Scoped read-only tools]
    H --> O[Independent oracle]
    T --> A[AI investigator]
    A --> D[Structured diagnosis and citations]
    D --> O
    P --> O
    O --> R[Recorded results]
    R --> U[Next.js dashboard]
```

Fault configuration lives outside the tool-visible tables. Tools use a database role that cannot mutate the workload or SELECT the injected configuration. They accept no caller-supplied experiment ID or arbitrary SQL. The oracle and investigator run within the same trusted Python application, **not separate security sandboxes**. V3 will address stronger boundaries and adversarial cases.

## Verification

Offline contracts, evaluator and budget checks (database tests skip without the integration environment):

```bash
.venv/bin/pytest -q
```

Complete integration tests require the local PostgreSQL and inventory service, with both DSNs set:

```bash
.venv/bin/pytest -q
```

With the read-only API and built dashboard running:

```bash
cd dashboard
npx playwright install chromium
npm run test:browser
```

The browser suite checks desktop and mobile Chromium, keyboard access, WCAG A/AA axe checks, evidence navigation, no POST requests and explicit service errors. Mobile coverage is emulation, not a physical-device test. CI also builds and exercises the Compose topology.

## Evidence and next releases

- [Live development captures](evidence/runs): diagnoses, tool outputs, token counts, conservative cost estimates, source digests and before/after workload hashes.
- [Evaluation method and honest limits](docs/evaluation.md)
- [Four-release roadmap](docs/roadmap.md)
- [V1 verification record](docs/v1-verification.md)

V1 has no autonomous remediation, no public live agent, no multi-agent benchmark, no MCP security certification and no production-readiness claim. Each later capability needs its own measured evidence.

## V2 reliability evaluation

The offline incident fixtures and live comparison runner evaluate the V1 prompt against a recovery-guided prompt. The held-out scorecard records diagnosis accuracy, evidence coverage, handling of tool failures, elapsed time, and estimated API cost.

- [Evaluation protocol and reproduction command](docs/v2-evaluation.md)
- [Held-out scorecard and per-investigation traces](evidence/v2/)
