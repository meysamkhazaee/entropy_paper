# Phase 5 method: label-free CC detection by a per-version fault posterior (FPCC), pre-registered evaluation

Date: 2026-12-05. Pre-registration: `paper/preregistration.md` (committed 747a475 before any Defects4J method result;
frozen operating points in its addendum, commit 60169c5, before any test-split result). Code: `experiments/method/`
(umbrella) and `efl.ccd` (efl repository). Data: Defects4J v1.2 full run 2 (`work/d4j/results`, 388 bugs,
instrumenter 2.0.1), Siemens v3 (`work/v3/siemens/results`, 127 versions with label status `ok`). Intermediates:
`work/method/` (features, dev pickles, logs, `progress.md`).

**Bottom line.** The method is a clear improvement over the label-free baselines on Siemens and on *per-bug* metrics
on Defects4J, but on the pre-registered Defects4J test split its *pooled* F1 (0.33) is **below** the Tech-II (0.42),
coverage-similarity (0.40) and even all-passing (0.34) baselines, and far below the published TriCoCo/EVANS numbers.
Treating its predictions does **not** improve SBFL on Defects4J (relabel is much worse; the best "clean" point is
level with the original ranking). Execution-order (n-gram / entropy) evidence made things worse in every ablation.

## 1. Method (FPCC)

Under the TriCoCo/EVANS definition (a passing test is CC iff it executes a faulty statement), CC detection is the
question "how likely does this passing test execute the fault?". Per version, without CC labels:

1. Points with identical coverage over the unique traces form blocks.
2. Candidates: blocks executed by all failing tests (`core = 1`, fallback `ef > 0`) or by any (`core = 0`).
3. Fault posterior pi(e) ~ |e| * rank(e)^-gamma, rank = tie-averaged DStar*2 rank among candidates (in points).
4. CC probability p(t) = sum_e pi(e) [t executes e]; predict p(t) >= tau, or the nested set maximising the
   posterior-expected F1.

Frozen on the Defects4J dev split (76 eligible bugs, 87 configurations, `gridfinal.py`, `select_frozen.py`):
**FPCC-F1** gamma 1.25, core 1, tau 0.3; **FPCC-FL** gamma 2, core 0, expected-F1 decision, treatment clean.
`efl.ccd` implements it with a streaming v3 reader (defaults = FPCC-F1; 6 unit tests; exact parity with the
experiment code on 4 datasets x 3 configurations, `parity_efl.py`).

## 2. Harness and validation

- `extract.py` streams `traces.bin.zst` (16M-id chunks) into per-unique-trace unigram counts (n-grams optional);
  all 388 bugs extracted with peak RSS <= 1.01 GB per bug (Math-13: one 32e9-id trace). n-gram (2,3) features
  only for the 77 dev bugs (peak 5.3 GB).
- `harness.py`: line-level (file, line) spectra over included tests, Ochiai / DStar2 / Op2 / Barinel, tie-averaged
  ranks (worst-case also stored), relabel / clean (+ exploratory soft weights).
- `validate_harness.py`: an independent pure-Python recomputation from the hash-checked reference reader gives the
  same first-faulty rank and candidate count on 7 datasets (4 Defects4J, 3 Siemens).
- Original DStar on our traces, 382 labelled bugs: MFR 210.7 (worst-case ties 244.8), Top-1 18, Top-5 113, Top-10 157
  (published, 395 bugs, their traces: MFR 360.12, Top-1 13). Smaller ranks are expected: we instrument only the
  Defects4J "relevant" classes, so there are fewer candidate lines (median 1470).
- CC prevalence among passing tests: 19.5 % pooled (TriCoCo reports 58,524 / ~328k = 17.8 %), but very uneven:
  Chart 9 %, Lang 6 %, Math 9 %, Time 4 %, Closure 22 %, Mockito 25 % (all_pass precision per project).
- Exclusions: 6 bugs without labels (`cc = -1`: Chart-23, Closure-28, Lang-23, Lang-56, Math-104 in test; Math-12 in
  dev). Every labelled bug has an executed faulty line, so the FL population equals the CC population (306 test, 382
  all). Closure-119, Mockito-5/-15/-28 (fault not executed by a failing test) are kept; for them FPCC with core=1 can
  only find CC tests by accident.

## 3. Development (dev only)

Siemens (127, all dev): FPCC with core=1 was the first variant to beat "every passing test is CC" clearly:
gamma 1.5, tau 0.3: F1 0.799, MCC 0.60 (all_pass 0.688; previous best, enhanced EFL N=1, 0.746). A
precision-oriented relabel (tau 0.8, core 1) improved Siemens DStar MFR 9.32 -> 7.49 (51 better / 13 worse,
p < 0.001) - but this did not transfer to Defects4J (relabel with tau >= 0.7 on dev: MFR 110.8 -> 134+).

Defects4J dev (76 bugs), pooled micro (`results/dev_ablations.txt`, `work/method/dev/d4jdev_gf77.pkl`):

| variant | P | R | F1 | MCC | F1 macro |
|---|---|---|---|---|---|
| all_pass / Tech-I / Tech-II / cov_sim | .13/.14/.20/.17 | 1.0/1.0/.85/.97 | .231/.250/.325/.293 | 0/.118/.231/.208 | .38/.44/.49/.50 |
| **FPCC-F1** (g 1.25, core 1, tau .3) | .589 | .392 | **.470** | .419 | .529 |
| + n-gram (2) tie-break of the ranks | .472 | .245 | .322 | .273 | .521 |
| ranks from 2-gram / 3-gram spectra | .212 / .188 | .98 | .349 / .316 | .299 / .252 | .48 |
| LLR (entropy ratio) of passing traces under fail- vs pass-n-gram models, n = 1/2/3 | .07-.08 | .22 | .107-.118 | **< 0** | .28-.32 |
| Beta-binomial likelihood posterior (lambda 0 / 1) | .600 / .187 | .038 / .921 | .072 / .311 | .128 / .226 | .45 / .57 |
| iterative refinement (2 soft-relabel rounds) | .163 | .996 | .281 | .192 | .43 |

The decision is unstable around the frozen point: gamma 1.5 or 2 with tau 0.3-0.5 collapses recall to ~0.07 (dev
F1 0.12). FL on dev: no (variant, treatment) helped meaningfully; the rule picked FPCC-FL (clean), MFR 111.9 vs
115.3, 20 better / 19 worse, p = 0.98.

## 4. Final results (frozen, evaluated once)

### 4.1 CC detection, Defects4J test split (306 bugs), pooled per project P / R / F1 (`results/test/`)

| method | Chart | Closure | Lang | Math | Mockito | Time | micro |
|---|---|---|---|---|---|---|---|
| all_pass | .07/1.0/.14 | .24/1.0/.38 | .08/1.0/.15 | .08/1.0/.16 | .25/1.0/.40 | .05/1.0/.10 | .21/1.0/.34 |
| core_all | .14/.06/.08 | .45/.04/.07 | .20/.26/.23 | .45/.13/.21 | .91/.12/.21 | .50/.00/.01 | .46/.04/.08 |
| Tech-I | .10/1.0/.17 | .25/.97/.39 | .21/.93/.35 | .17/.95/.29 | .27/.96/.42 | .06/1.0/.12 | .23/.97/.37 |
| Tech-II | .16/.99/.27 | .31/.74/.44 | .25/.65/.36 | .22/.74/.34 | .31/.66/.42 | .10/.92/.18 | .29/.74/**.42** |
| cov_sim | .22/1.0/.35 | .29/.79/.43 | .21/.80/.33 | .27/.80/.40 | .29/.87/.43 | .07/.95/.13 | .26/.80/.40 |
| **FPCC-F1** | .20/.38/.26 | .47/.24/.32 | .37/.54/.44 | .54/.44/**.49** | .41/.46/.43 | .33/.36/.34 | .45/.26/.33 |
| TriCoCo (published, 395 bugs) | .90/.59/.71 | .76/.35/.48 | .96/.48/.64 | .93/.30/.46 | .72/.32/.44 | .55/.63/.58 | |
| EVANS (published, 395 bugs) | .73/.70/.71 | .67/.70/.68 | .66/.68/.67 | .77/.73/.75 | .77/.75/.76 | .69/.41/.52 | |

Overall test: FPCC-F1 micro P/R/F1 .455/.261/.332, MCC .224 (Tech-II .289/.738/.415, MCC .212; cov_sim MCC .178);
macro F1 .471 (best; Tech-II .407, cov_sim .428), macro MCC .376 (best; Tech-II/cov_sim .278).
Per-bug Wilcoxon (primary endpoint, Holm within FPCC-F1's family of 10 tests), per-bug F1 (no-CC-no-prediction = 0):
FPCC-F1 mean .417 vs all_pass .300 (p_holm < 1e-3), core_all .140 (< 1e-3), Tech-I .343 (.018), Tech-II .361
(.044, Cliff's d .07), cov_sim .379 (.15, n.s.); per-bug MCC better than every baseline (p_holm <= 1e-4).
So FPCC wins on most bugs but loses the pooled numbers, which are dominated by a few Closure/Mockito bugs with
thousands of CC tests whose faults it ranks poorly (low recall). Against the published numbers it is lower on
every project except Math (F1 .49 vs TriCoCo .46; EVANS .75); precision is about half of TriCoCo's.

All 388 (382 labelled; dev bugs were used for tuning): FPCC-F1 micro .472/.276/.348, MCC .251; Tech-II .401;
cov_sim .378; all_pass .326 (`results/all/`).

### 4.2 FL effect, Defects4J test (306), line level, tie-averaged

| | Top-1 | Top-5 | Top-10 | MFR | MAR | better / worse | p (Holm, 8 tests) |
|---|---|---|---|---|---|---|---|
| original DStar | 14 | 92 | 125 | 234.3 | 581.8 | | |
| FPCC-FL clean, DStar | 9 | 77 | 126 | 235.0 | 579.1 | 64 / 77 | 0.21 (0.69) |
| FPCC-FL relabel, DStar | 9 | 70 | 98 | 421.5 | 693.5 | 95 / 142 | < 1e-3, worse |
| FPCC-F1 clean, DStar | 0 | 51 | 107 | 251.5 | 583.0 | 93 / 128 | 0.010 (0.021), worse |
| FPCC-F1 relabel, DStar | 0 | 31 | 55 | 697.0 | 930.3 | 88 / 185 | < 1e-3, worse |
| Tech-II clean / relabel, DStar | 3 / 3 | 44 / 20 | 73 / 31 | 338.0 / 2033.7 | | 68 / 198, 42 / 248 | worse |

Ochiai, Op2 and Barinel behave the same (`results/test/fl_tests.csv`). No baseline improves FL either; `core_all`
relabel is also worse (DStar 274.0). The published relabel/clean gains (DStar MFR 360 -> 208-242) are **not**
reproduced by any label-free method on our traces. Plausible reasons: our rankings start much better (MFR 234),
most bugs have one failing test so relabelling tens of tests swamps it, and our CC precision (.45) is far below the
~.9 that the TriCoCo ceiling study (and our phase-5 Siemens ceiling) says is needed.

### 4.3 Siemens (127, development benchmark, not held out)

FPCC-F1: P/R/F1 .737/.853/**.791**, MCC .529 (all_pass .688, Tech-I .715, cov_sim .721, core_all .558 / MCC .481);
per-bug F1 and MCC better than every baseline (p_holm <= 4e-4). FL with the Defects4J-frozen points: no gain
(FPCC-FL clean DStar 9.78 vs 9.32, 10 better / 25 worse; relabel worse). The Siemens-tuned relabel point
(tau 0.8, DStar 7.49) is a dev result only.

## 5. Protocol differences to the published numbers

388 vs 395 bugs (7 deprecated in Defects4J 3.0.1); our own traces with "relevant" test selection and relevant-class
instrumentation (different test sets, ~19.5 % CC, fewer candidate lines); bytecode line points mapped to source
lines; omission faults use the same Pearson et al. candidate lines; tie-averaged ranks (published tie handling not
stated); 6 unlabelled bugs excluded; published numbers are pooled over all 395 bugs including any they used for
tuning, ours over the held-out 306. No significance test against published numbers.

## 6. What this means / open issues

- The FPCC posterior is a sound, cheap, label-free detector with high per-bug precision and the best macro/per-bug
  scores among the label-free baselines, and the best Siemens result so far; it is not competitive with TriCoCo/EVANS
  on pooled per-project F1 and gives no FL gain on Defects4J. It cannot claim to beat recent published work.
- Recall is bounded by the SBFL rank of the fault: bugs whose fault ranks badly (Closure-12/-66: ranks 291-1125)
  lose almost all CC tests, and these bugs carry most CC tests in the pooled count.
- Execution order did not help anywhere (consistent with the phase-5 prototype): the "entropy" component of EFL
  should be presented as a negative ablation, not as the method.
- TriCoCo was not re-implemented (stretch goal not done); EVANS/TriCoCo are compared only through published tables.
- Untested ideas: per-bug selective application (prototype said no), combining FPCC with a learned coverage model
  (PU learning), method-level granularity.

## Reproduce

```bash
cd experiments/method
./extract_sched.sh                                   # all 388 (unigram), resumable, logs peak RSS
../../work/method/.venv/bin/python gridfinal.py d4jdev gf77 && ../../work/method/.venv/bin/python select_frozen.py ../../work/method/dev/d4jdev_gf77.pkl --write
for w in test all siemens; do ./cap.sh ../../work/method/.venv/bin/python final.py $w --jobs 8; done
../../work/method/.venv/bin/python figures.py test   # results/test/cc_project.png
```
