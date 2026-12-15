# Held-out evaluation of the frozen methods (frozen.md), 2026-12-06

Test set: 11 projects / 12 snapshots, 48 usable tests, 27 distinct fixes (excluded: ground truth never executed - 15
commons-collections PR 341 tests + 1 junit-quickcheck; no passing run - 4 esper, 4 zerocode; not runnable / no runs -
rest-assured 3, junit-quickcheck-gen 2, typescript-generator 1, commons-collections 5).

Per-fix mean rank / #fixes Top-1 / Top-5 (Wilcoxon signed-rank per fix, frozen primary vs baseline):

| level | frozen primary | failpoint | count | Ochiai (SFFL) | diverge (RootFinder-like) |
|---|---|---|---|---|---|
| line (rrf_tlm_failonly) | 98.1 / 6 / 11 | 103.5 / 6 / 10 (p=0.85) | 134.1 / 7 / 9 (p=0.14) | 228.1 / 0 / 0 (p<0.001) | 211.2 / 0 / 7 (p=0.007) |
| method (tlm) | 41.8 / 5 / 12 | 29.9 / 7 / 18 (worse, p=0.01) | 27.4 / 13 / 17 (worse, p<0.001) | 67.7 / 0 / 3 (p=0.005) | 57.1 / 4 / 12 (p=0.25) |
| class (tlm) | 10.3 / 7 / 19 | 7.2 / 11 / 21 (worse, p=0.02) | 8.8 / 14 / 21 | 22.2 / 1 / 9 (p=0.002) | 14.1 / 5 / 18 (p=0.81) |

Conclusion: the sequence-model scores beat the published spectrum/divergence baselines but do not beat the
stack-trace proxy (failure point) or the execution-count spectrum on held-out ID tests. Post-hoc fusions
(failpoint + count + model, rrf3_*) computed afterwards on dev+test do not beat failpoint either (exploratory only).
