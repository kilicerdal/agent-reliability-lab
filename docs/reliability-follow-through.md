# Reliability follow-through

The table tracks the 20 proposed improvements and distinguishes captured results, deterministic replays, and experiments that still need new data.

| Item | Implementation or evidence |
| --- | --- |
| 1. Recorded SQL regression | The V2 invoice-window regression regrades the original diagnosis and a cause-only mutation against the same recorded observations. |
| 2. Routing consequence | The SQL replay routes the original cause to dependency triage and the corrected cause to database triage. |
| 3. Consumer boundary | The read-only triage consumer validates the diagnosis contract and safely routes malformed, missing, and unsupported values to manual triage. |
| 4. Action scorecard | The SQL replay shows cause accuracy, citation support, queue, and remediation permission per response. |
| 5. Unknown path | A recorded correctly abstaining trial is serialized and sent through the consumer. The manual handoff keeps its evidence and next check. |
| 6. Outside-authored benchmark | The reviewer kit supports authoring, sealing, and offline grading. An outside author and their sealed cohort are still needed. |
| 7. Independent grader | The score sheet and agreement report identify per-trial disagreements. Two independent completed sheets are still needed. |
| 8. Known-to-known counterfactual | Deterministic cases switch the attributed impact between two known mechanisms while holding their onset fixed. |
| 9. Causal ordering | The attribution suite crosses all pairs of fault types with forward, reverse, and tied onset, including ambiguous impact. This tests the deterministic rule. |
| 10. Repeat stability | The verified blind capture identifies three historical recovery-arm cases with 1/2 passes and unstable cause labels. The ranking tool can freeze a bounded follow-up cohort. Fresh model repeats remain pending. |
| 11. Read breadth | The deterministic suite compares stop, one targeted read, and four-source reads across 12 matched cases. Correct decisions were 8/12, 8/12, and 12/12 respectively. The live runner accepts the 12-case escalation fixture directory for a fresh model-based comparison. |
| 12. Compact handoff | An opt-in third arm deduplicates exact same-source observations, preserves conflicts and provenance, and reports tokens, fresh reads, support, p95, and cost alongside full handoff and restart. Fresh compact-arm measurements remain pending. |
| 13. Narrow escalation | Replaying the same 12 recorded Luna starts reduced escalation from 4 to 3 and kept cause accuracy and citation support at 12/12. Estimated cohort cost fell from $0.059183 to $0.045151, with p95 unchanged at 18.907 s. These are historical replay results. |
| 14. Operator handoff usefulness | The reviewer kit now includes a scoring dimension and a blinded two-reader procedure. Human scores remain pending. |
| 15. Explanation audit | Lab-authored annotations audit all spans of the actual recorded SQL explanation. The current single-record audit verifies two descriptive spans and flags two causal inferences requiring multi-record review. |
| 16. Changing evidence window | A deterministic timeline changes the accepted cause between windows and returns unknown in the intervening gap. |
| 17. Delayed recovery | The local PostgreSQL and MCP [capture](../evidence/assurance/delayed-recovery.json) records one applied restart, an order still queued during the inventory fault, and completion after inventory was restored. |
| 18. Release comparison | The verified paired report lists each lost pass and gain and rejects mismatched trial sets. |
| 19. Guided replay | Open the static viewer at `#sql-routing-replay`, then follow its link to the source trial and trace. |
| 20. Offline reviewer command | Run `bash scripts/reviewer-check.sh` from a checkout with the locked dependencies installed. |

## Reproduce the offline checks

```sh
bash scripts/reviewer-check.sh
python -m backend.reliability.decision_challenge
python -m backend.reliability.escalation_replay evidence/assurance/live-escalation/runs.jsonl
python -m backend.reliability.repeat_stability evidence/cause-contract-blind \
  --fixtures backend/reliability/blind-cause-fixtures.json \
  --limit 3
```

For new live studies, the targeted-read runner takes `--fixtures DIRECTORY` and the handoff runner takes `--include-compact`. The existing cause-contract evaluator can run the cohort saved by `repeat_stability --write-cohort`. These live runs are separate from the zero-credit reviewer workflow.
