# Reproduce the recorded evidence

Use the published captures and offline graders to recheck the reported counts with zero API credits. Install the current Python dependencies from `requirements.lock.txt` and run the commands from the repository root. The commits identify where the recorded evidence entered the repository. Each capture can also record its fixture digest, protocol digest, and returned model identifiers.

| Experiment | Frozen inputs and captures | Evidence commit | Expected result |
| --- | --- | --- | --- |
| V1 investigation | [Four traces](../evidence/runs) | `49aa7f6` | Four internally consistent captures |
| V2 held-out recovery | [Fixtures](../backend/reliability/incidents.json), [captures](../evidence/v2) | `bf19343` | 19/24 vs 23/24 strict passes and 13/18 vs 17/18 recoveries |
| V3 approval | [Approval and access captures](../evidence/v3) | `982382d` | Recorded permissions, approval, and restart assertions pass |
| Blind cause contract | [Fixtures](../backend/reliability/blind-cause-fixtures.json), [captures](../evidence/cause-contract-blind) | `c645149` | 47/50 vs 50/50 strict passes |
| Sol vs. Luna recovery | [Manifest, traces, and summary](../evidence/assurance/live-recovery) | `27db587` | 32 verified grades with 16/16 citation-supported Sol runs and 7/16 Luna runs |
| Database-scoped approval | [Scoped approval capture](../evidence/assurance/database-boundary.json) | `27db587` | 13/13 recorded checks |
| Citation review, fixed cap and matched budget | [Fixed cap](../evidence/assurance/citation-review-fixed-cap), [matched budget](../evidence/assurance/citation-review-matched-budget) | `100fcb5` | 32 verified trials per experiment |
| Paired citation review | [Frozen inputs, key, and capture](../evidence/assurance/citation-review-paired) | `a1b2150` | 24 verified paired trials, 12/12 supported per model before and after |
| Earlier blind citation review | [Frozen inputs, key, and capture](../evidence/assurance/citation-review-blind) | `a1b2150` | 20/20 to 17/20 supported diagnoses per model |

```sh
python scripts/check-evidence.py
python -m backend.reliability.verify
python -m backend.controls.verify
python -m backend.reliability.paired_report --fixtures backend/reliability/blind-cause-fixtures.json --evidence evidence/cause-contract-blind
python -m backend.reliability.verify_recovery evidence/assurance/live-recovery
python -m backend.reliability.verify_recovery evidence/assurance/citation-review-fixed-cap
python -m backend.reliability.verify_recovery evidence/assurance/citation-review-matched-budget
python -m backend.reliability.verify_paired_citations evidence/assurance/citation-review-paired
```

The [release scorecard](release-scorecard.md) gives the main results and the boundaries of the evidence. Public replay is static. The recorded results come from lab-authored synthetic incidents, with an independently authored cohort still pending.

The [scoped stress fixtures](../backend/reliability/quality-fixtures) and [selective capture](../evidence/assurance/selective-stress) include sealed input digests, model identifiers, and all 32 traces. Regenerate the detailed summary with `python -m backend.reliability.quality_report evidence/assurance/selective-stress`. The [controlled citation challenge](../evidence/assurance/citation-challenge) used the public reviewer-kit example.

## Download the V4.2 release evidence

The [V4.2.0 release](https://github.com/kilicerdal/agent-reliability-lab/releases/tag/v4.2.0) includes a source-pinned evidence ZIP, per-file manifest and SHA256SUMS. It contains selected source/graders, frozen synthetic captures and the published reproduction guide. The web dashboard and local private records are excluded. Extract it, install its `requirements.lock` with Python 3.13 and use the replay commands above; no API key is needed.

The archive was verified against the exact Git tag's published objects, and the paired-citation, live-escalation and evidence-handoff replay commands completed after extraction with network connections forbidden. This packages existing results; it is not a fresh model evaluation.

To rebuild from a checkout with the tag fetched:

```sh
python tools/package_release.py --ref v4.2.0
```

The builder reads Git objects rather than local working files, rejects unsafe paths, verifies payload hashes after ZIP creation, and uses stable archive timestamps. Keep the release tag and its frozen evidence unchanged.

Run `bash scripts/reviewer-check.sh` to regrade the core captures and run the offline SQL cause-label, consumer triage, and reviewer-kit checks together. Set `LAB_PYTHON=.venv/bin/python` to use the project virtual environment.

To compare two verified releases on the same frozen cause-contract fixture, use
`python -m backend.reliability.release_diff OLD_CAPTURE NEW_CAPTURE --fixtures FIXTURES`.
The report shows each lost pass before gains and rejects incomplete or mismatched trial pairs.
Add `--fail-on-regression` to return status 1 when any trial loses a pass. Pull request CI uses this gate to compare the blind cause-contract capture against the PR base.

See [reliability follow-through](reliability-follow-through.md) for the twenty-item status and reproduction commands.

### Changing incident windows and read breadth

Run `python -m backend.reliability.window_read_challenge` to regenerate the [scripted tool replay](../evidence/assurance/window-read-challenge/replay.json). The order-delay timeline records the early database lock, an evidence gap, and the later worker stoppage. Later reads retain earlier observations, so the report shows which records the incident window excludes from citations.

The four matched read cases share the initial workload observation. The queue read can supply a missing lock record or reveal a competing cause. The health read adds an unrelated cache observation in the noise case. The replay measures cause accuracy and tool read count with no model calls. It does not estimate live model latency or cost.

### Escalation decisions and recovery sequences

The recorded viewer’s escalation incident selector shows Luna’s confidence, competing causes, missing corroboration, proposed follow-up, and tool reads. A proposed read is shown separately from any follow-up that actually ran. Use the complete trace download to inspect the raw observations.

Run `python -m pytest -q backend/tests/test_agent.py` to exercise scripted recovery sequences without an API key. The tests cover stale and partial records returned after a successful retry, a subsequent independent read, and exhaustion of the retry allowance after two consecutive retryable timeouts on the same tool and arguments.

### Verify the comparison manifest

Run `python -m backend.reliability.evidence_manifest` before regrading. The [comparison manifest](../evidence/comparison-manifest.json) lists offline commands and SHA-256 digests for sixteen comparisons, including their checked-in traces, inputs, and grader files. It identifies the files used for reproduction at this checkout. Historical capture manifests retain their original run metadata. CI verifies the inventory and digests before running the existing graders.

When intentionally updating a covered input, report, or grader, review the diff and regenerate the manifest with `python -m backend.reliability.evidence_manifest --generate > evidence/comparison-manifest.json`.

### Run the full release audit

```sh
python -m backend.reliability.release_audit --output release-audit.json
```

The audit verifies the manifest first and then runs every registered offline comparison. It checks regenerated JSON against the committed report when the grader emits one, and records pass or fail separately for every comparison. The command exits with status 1 on a digest mismatch, grader failure, timeout, or changed result. Choose a new output path for each run. Without `--output`, the command writes JSON to stdout.

GitHub Actions uploads the same report as the `release-evidence-audit` artifact, including when a check fails. The static viewer offers the comparison manifest for download alongside the recorded evidence.

### Conflict guard and controls

Run `python -m backend.reliability.conflict_replay --with-controls` to regrade eight recorded conflict trials and sixteen known-cause or healthy controls. The gate requires all eight revised conflict trials to pass citation support and the explanation audit, and all sixteen control diagnoses to remain unchanged and supported. CI exercises the same command through its regression tests. Omit `--with-controls` to regenerate only the public conflict replay.

### Conflict challenge matrix

Run `python -m backend.reliability.conflict_challenge` to regenerate the [54-case report](../evidence/assurance/conflict-challenge/summary.json). The suite pairs three fault types in both orders and tests nine conditions, including out-of-window evidence, cross-service and cross-environment records, an observation attached to the wrong tool, and a competing mechanism discovered on the third read. Expected guard outcomes are specified in the fixtures. This scripted benchmark measures the evidence guard with zero model calls.

### Multi-step recovery

Run `python -m backend.reliability.multistep_recovery` to regenerate the [eight scripted trials](../evidence/assurance/multistep-recovery/replay.json). The harness uses the recovery loop, scoped evidence rules, escalation policy, and citation grader with synthetic tool responses. It records each tool result, initial confidence, handoff, final diagnosis, and per-trial checks. No model calls are made.

All eight cases met their expected cause, citation, escalation, and retry outcomes. Five escalated to a queue read and three ended in `unknown`. The strict grader passed seven. In the eighth case the script attempted a third log read after two timeouts. The loop blocked it and the grader correctly counted the denied call as a strict failure. The benchmark verifies the policy and tool loop on these fixtures.
