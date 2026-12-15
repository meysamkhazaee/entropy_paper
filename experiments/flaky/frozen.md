# Frozen choices for the flaky root-cause localization study (fixed on dev before any test-set evaluation)

Dev projects (used to choose everything below): commons-lang@7c32e52765, JSON-java@8353b9c3f0, fastjson@e05e9c5e4b
(41 tests, 14 distinct fixes). Every other project in projects.json is test data. commons-collections@371313a2e4
was evaluated once with the n-gram variants only (no transformer, no fusion) before this freeze; it is kept in the
test set and this is reported.

Data: per test, 1 run without NonDex (seed 0), 10 NonDex FULL runs (seeds 1-10), 50 NonDex runs that shuffle one
random window of invocations (seeds 11-60; width 2^u - 1, u uniform over 0..floor(log2 n); start uniform), each run
traced by the EFL agent. Ground truth: lines of the accepted IDoFT fix PR (src/main only if the PR touches src/main;
for pure insertions the lines around the insertion point). Tests whose ground truth is never executed are excluded
(reported).

Primary method (method level): `tlm` - per test, a 2-layer causal transformer (tlm.py, 300 steps, seed 1) trained on
the passing runs with an end-of-run token; score of a point = mean surprisal over its occurrences in failing runs minus
the same over passing runs (the end-of-run surprisal is added to the last executed event); line score = max over its
points, method score = max over its lines.

Primary method (line level): `rrf_tlm_failonly` - reciprocal-rank fusion (k = 10, tie-averaged ranks over executed
lines) of the failure-point score and the transformer's mean surprisal in failing runs.

Baselines: Ochiai / DStar / Tarantula over runs (SFFL, Gruber & Fraser 2023), execution-count spectrum (Welch t),
first divergence from the closest passing run (RootFinder-like), failure point (stack-trace proxy), n-gram (n = 3)
versions of the sequence methods.

Metrics: tie-averaged rank of the best ground-truth element at line / method / class level, per test and averaged per
fix (mean over the tests of the same fix, then over fixes); Top-1/3/5/10 per fix.
