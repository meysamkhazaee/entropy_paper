# OD flaky-test root-cause localization: held-out (test) results, frozen method (frozen_od.md), evaluated once

Data: IDoFT OD / OD-Vic / OD-Brit tests (NDOD excluded), status Accepted + Opened; tests with a polluter / state-setter
found by group testing, a stable alone outcome and executed ground truth. Dev = fastjson@e05e9c5e4b, hutool@12969f2,
light-4j@fcded16; everything else is test. Per-fix mean rank (mean over the tests of a fix, then over fixes);
Wilcoxon signed-rank over fixes. Full output: heldout_full.txt (produced by ../odtest.py).

| split | tests / fixes / projects | level | rrf_tlm_failonly | failpoint (stack trace) | Ochiai | count | diverge (RootFinder-like) |
|---|---|---|---|---|---|---|---|
| test (all) | 41 / 19 / 17 | line | 89.3 | **74.6** (7 better, 11 worse, p=0.27) | 103.5 (p=0.16) | 301.8 (p=0.067) | 447.4 (p=0.010) |
| | | method | 11.3 (Top-1 7) | **10.8** (Top-1 5; 9 better, 6 worse, p=0.55) | 18.4 (p=0.089) | 27.3 (p=0.068) | 64.6 (p=0.076) |
| | | class | 3.3 | 3.1 | 3.1 | 3.8 | 4.5 |
| test, Accepted | 29 / 14 / 12 | line | **58.3** | 63.2 (p=0.97) | 96.3 (p=0.20) | 288.4 (p=0.29) | 304.9 (p=0.023) |
| | | method | **4.8** | 9.1 (p=0.33) | 13.5 (p=0.054) | 19.1 (p=0.050) | 55.5 (p=0.060) |
| | | class | 1.7 | 2.6 (p=0.14) | 2.9 (p=0.041) | 3.1 (p=0.041) | 5.7 |
| test, Opened | 12 / 5 / 5 | line | 176.2 | **106.7** | 123.8 | 339.3 | 846.4 |
| | | method | 29.4 | **15.7** | 31.8 | 50.4 | 90.0 |

Conclusion: the frozen method beats the spectrum (SBFL, count) and divergence (RootFinder-like) baselines on most
fixes, significantly only in some comparisons; it does not beat the failure point (stack trace): on all test fixes the
stack trace is better at line level and equal at method level. Opened (unmerged) fixes are worse for every method.
