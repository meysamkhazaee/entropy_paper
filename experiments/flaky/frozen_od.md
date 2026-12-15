# OD study: split fixed before any OD localization result was seen (2026-12-07)

Dev (method choice allowed): fastjson@e05e9c5e4b, hutool@12969f2 (hutool-core, hutool-json), light-4j@fcded16 (all modules).
Test: every other project in projects_od.json and junit-quickcheck / hippo4j OD tests. Methods for the test set are
frozen in this file (section "Frozen") before any test-set evaluation.

Protocol: od.py (discover: alone x3 + up to 150 nearest candidate tests/classes as predecessors, one JVM per pair,
untraced; trace: alone + up to 10 flippers + up to 30 non-flippers, EFL agent, no NonDex; at most 5 tests per fix PR,
CSV order). Ground truth and metrics as in frozen.md.
light-4j setup failed (build); dev = fastjson + hutool only.
Update: light-4j built after fetching its commit (unreachable in the clone); it is dev as originally planned. No OD result of any project had been inspected at this point except fastjson's first (flawed, pre-fix) pipeline run.

## Frozen (2026-12-07, after dev only: fastjson + light-4j, 9 usable tests / 5 fixes; hutool had no flipper)

- Roles: OD_ROLES=effect - the sequence models contrast the runs whose predecessor changed the outcome (target) with
  the runs whose outcome equals the alone outcome (reference). Same as failing-vs-passing for victims; swapped for brittle
  tests. Chosen on dev because with outcome roles the brittle tests' model was trained on the state-setter runs
  (fastjson method rank 242/161 -> 8/1). The failure-point baseline always uses the actual failing runs.
- Primary (line, method and class level): rrf_tlm_failonly (the ID study's primary, unchanged; k = 10).
  Dev per-fix mean rank (effect roles): method 4.8 vs failpoint 12.2, Ochiai 73.3, diverge 83.2; line 171.7 vs
  failpoint 147.4 (worse on dev); class 1.6 vs failpoint 1.5.
- Secondary (reported, not primary): tlm (diff) and failpoint/count/ochiai/dstar/tarantula/diverge baselines.
- Test set: all other projects in projects_od.json + junit-quickcheck + hippo4j; evaluated once with these settings.
