# Conflict follow-up evidence

The benchmarks in this directory ran on lab-authored synthetic cases at commit `f472835`. The two conflict cases came from `backend/reliability/escalation-fixtures`. The published `before.json` contains the eight targeted and broad read trials for those cases, with the recorded model diagnoses, tool traces, and grades.

Run `python -m backend.reliability.conflict_replay` to regrade the recorded trials and regenerate `replay.json`. The opt-in conflict guard uses only observed, in-window workload and deployment evidence. The replay uses the frozen rubric for grading after the guard has returned its answer. It measures these two cases with the recorded evidence held fixed. The revised answers are deterministic offline outputs.

`benchmarks.json` contains the earlier repeat, read-breadth, and handoff summaries. Fresh handoff cost and tokens cover the four escalations per arm. Accuracy and support cover the 12 incident outcomes per arm. The raw repeat and handoff runs are outside this published packet.
