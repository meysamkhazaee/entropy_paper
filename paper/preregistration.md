# Pre-registration: CC detection and SBFL cleansing on Defects4J (phase 5, method)

Date: 2026-12-04. Written and committed **before** any CC-detection method or baseline was run on Defects4J.
What had been seen on Defects4J at this point: the `manifest.json` counts (tests, failing, passing, CC, unique
traces, events, points, label status) of the 19-bug sample in `work/d4j_fix/run/results/defects4j`. No CC
prediction, no FL rank and no baseline result on any Defects4J bug had been computed. On Siemens, the phase-5
prototype results (`reports/phase5_prototype.md`) are known; Siemens is therefore a development benchmark only.

## 1. Research questions

- **RQ1 (CC detection).** Does the method detect coincidentally correct (CC) passing tests better than (a) the
  trivial baselines `all_pass` and `core_all`, (b) the heuristic baselines Tech-I and Tech-II (Masri & Assi 2010),
  (c) a coverage-only per-version unsupervised baseline, and how does it compare with the published TriCoCo
  (TSE 2024) and EVANS (ASE 2025) numbers?
- **RQ2 (FL effect).** Does treating the predicted CC tests (relabel, clean) improve statement-level SBFL
  (Ochiai, DStar with \*=2, Op2, Barinel) over the original test outcomes, and over the same treatment applied to the
  baselines' predictions?
- **RQ3 (ablation).** Which components contribute: execution-order (n-gram) evidence vs coverage only, the
  decision rule (fixed / Otsu / GMM / expected-ratio top-k), precision-oriented selection, iterative refinement,
  self-training.
- **RQ4 (generality).** Do the conclusions hold on Siemens (C, 127 versions with an exact oracle)?

## 2. Data and split

- **Defects4J population**: Defects4J v1.2 (Chart 1-26, Closure 1-133, Lang 1-65, Math 1-106, Mockito 1-38,
  Time 1-27; 395 bugs) minus the 7 bugs deprecated in Defects4J 3.0.1 (Closure-63, Closure-93, Lang-2, Lang-18,
  Lang-25, Lang-48, Time-21) = **388 bugs**. Our own traces (`defects4j_instrumenter`, efl-dataset-v3, test selection
  `relevant`, instrument scope `relevant`), produced into `work/d4j/results`.
- **Split** (`experiments/method/split.py`, `split.json`): per project, 20 % of the bug ids (rounded) drawn with
  `random.Random("20261204-<Project>").sample(sorted ids, k)`. The split does not depend on any data.
  - **Dev (77)**:
    Chart 7, 8, 12, 16, 20;
    Closure 1, 12, 16, 17, 20, 26, 30, 38, 56, 58, 65, 66, 68, 72, 73, 75, 78, 83, 87, 95, 108, 111, 112, 114, 120, 121;
    Lang 8, 14, 20, 22, 35, 39, 46, 51, 54, 55, 57, 59;
    Math 2, 6, 12, 16, 26, 27, 28, 43, 47, 51, 58, 62, 65, 69, 77, 78, 85, 86, 88, 91, 106;
    Mockito 5, 13, 21, 24, 32, 33, 34, 37;
    Time 2, 8, 17, 20, 22.
  - **Test (311)**: every other bug of the 388.
  - Bugs outside the population (e.g. Cli-12, Csv-9 of the sample) may be used for debugging only and are never
    reported as results.
- **Siemens**: `work/v3/siemens/results`, 132 versions, 127 with an exact oracle (`fault.json` status `ok` and at
  least one failing test). Development benchmark; results are reported but are not held out.
- **Inclusion per bug**: manifest status `ok` (at least one included failing test) and label status `ok` or
  `partial` (`unavailable` bugs have no CC labels and are excluded from CC and FL metrics). The number of bugs per
  reason of exclusion (not produced by the instrumenter, no failing test, labels unavailable, fault never executed)
  is reported. Sensitivity: label status `ok` only.
- **Ground truth**: CC = included passing test whose trace contains a point of at least one fault location
  (the `cc` column; TriCoCo definition; omissions use the labelled candidate lines). Faulty lines for FL = the
  (file, line) of every point in `fault_point_ids`.

## 3. Metrics

CC detection (only included tests; failing tests are never predicted):
- Precision, recall, F1 **pooled per project** (sum of TP/FP/FN over the bugs of a project), as in TriCoCo/EVANS.
- **Micro** (pooled over all bugs) and **macro** (mean over bugs; recall/F1 over bugs with at least one CC test,
  precision over bugs with at least one predicted test) P/R/F1.
- **MCC** micro (pooled confusion matrix) and macro (mean over bugs; 0 where undefined).

Fault localization, statement level = source line (file, line); a line is covered by a test if the test executes any
point on that line. Candidates = lines executed by at least one included test. Spectra from included tests only.
- Formulas: Ochiai, DStar (\*=2), Op2, Barinel.
- Treatments of predicted CC tests: **original** (none), **relabel** (treated as failing), **clean** (removed).
  Soft weighting is exploratory only.
- Rank of a line = tie-averaged position in descending suspiciousness (primary); worst-case ties as sensitivity.
- **Top-1/3/5/10**: number of bugs whose best-ranked faulty line has rank ≤ k. **MFR**: mean first faulty rank.
  **MAR**: mean over bugs of the mean rank of the executed faulty lines. **EXAM**: first faulty rank / number of
  candidate lines, averaged over bugs.
- FL population: included bugs with at least one executed faulty line.

Statistics:
- Per-bug paired comparisons: two-sided Wilcoxon signed-rank (`scipy.stats.wilcoxon`, `zero_method="wilcox"`,
  bugs with zero difference dropped; n with non-zero difference reported) on per-bug F1/MCC (CC) and on per-bug
  first-faulty rank (FL). Effect size: Cliff's delta between the two per-bug distributions, plus the count of bugs
  better / worse / equal.
- Multiplicity: **Holm** within each family (CC family: method vs each baseline on F1 and MCC; FL family: the
  4 formulas x 2 treatments for each frozen operating point); Bonferroni reported alongside.
- Published numbers are compared descriptively only (different traces, 388 vs 395 bugs, possibly different test
  sets and tie handling); no significance test against them.

## 4. Baselines (all per bug, no CC labels)

- `all_pass`: every passing test is CC.
- `core_all`: passing tests that execute every point executed by all failing tests (as in `efl_evaluation`).
- **Tech-I** (Masri & Assi 2010): CCE = elements with fT(e) = 1 and 0 < pT(e) ≤ θ; a passing test is CC if it
  executes any CCE. θ = 0.8 (middle of the range recommended by the authors; not tuned).
- **Tech-II** (same paper): rank Tech-I's CC tests by (mean Tarantula weight of their CCEs + fraction of CCEs they
  cover) and keep the top k = 60 % (the authors' example operating point; not tuned).
- **Coverage-only unsupervised baseline** (`cov_sim`): each passing test is scored by its maximum Jaccard similarity
  to a failing test over the lines executed by at least one failing test; two-class Otsu threshold per bug.
- Elements for the baselines are points (Siemens: predicates; Defects4J: bytecode line entries).
- TriCoCo re-implementation is a stretch goal; if done, its exact deviations from the paper are documented and it is
  reported as "TriCoCo (our re-implementation)", never mixed with the published numbers.

## 5. Method development rules

- The method must work per bug without CC labels (failing/passing outcomes and traces only).
- Candidate components (each evaluated as an ablation on dev): fail-enriched n-gram (execution-order) evidence,
  coverage similarity to failing tests, likelihood/entropy ratio of passing traces under failing- vs passing-trace
  n-gram models restricted to suspicious elements, adaptive thresholds (Otsu, GMM, top-k by an expected CC ratio),
  precision-oriented selection, relabel vs clean vs soft weighting, iterative refinement, PU-style self-training.
- **Hyperparameters, component choices and thresholds are chosen on Siemens and the Defects4J dev split only.**
  The test split is not opened for any method or baseline result before freezing.
- Two operating points are frozen at the end of development:
  - **F1 point**: the variant with the highest pooled micro F1 on Defects4J dev (ties: higher MCC).
  - **FL point**: the (variant, treatment) with the lowest DStar MFR on Defects4J dev, among those whose dev MFR is
    not worse than original.
  The frozen configuration (code commit, config, treatment) is recorded in an addendum to this file and committed
  **before** the test split is evaluated. The test split is then evaluated once.
- Anything changed after seeing test results is labelled post hoc and reported together with the frozen result.
- Primary endpoints: (1) per-bug F1 and MCC of the F1 point vs `all_pass`, `core_all`, Tech-I, Tech-II, `cov_sim` on
  test; (2) per-bug DStar first-faulty rank of the FL point vs original on test. Everything else is secondary.
- Results are also reported on all 388 bugs (dev + test) for comparability with the published tables, labelled as
  such (dev bugs were used for tuning).

## 6. Deviations

Any deviation from this plan is listed here with its date and reason.

- 2026-12-05. Data: all Defects4J numbers use the final full run ("run 2", `defects4j_instrumenter` 2.0.1, ef58d43,
  388/388 bugs). Early dev explorations on run-1 data and on the 19-bug sample (`work/d4j_fix`) are superseded and not
  used for selection. Siemens is read from `work/v3/siemens/results` (content-identical to the native v3 run).
- 2026-12-05. Siemens population: section 2 says 127 versions with `fault.json` status `ok`; the general inclusion rule
  would also admit totinfo-2 (status `partial`). Siemens is reported on the 127 (`ok`) as stated.
- 2026-12-05. Bugs whose fault is not executed by any failing test (Closure-119, Mockito-5, -15, -28 per the dataset
  report) stay in the CC metrics (their CC labels are valid); in FL they count when a faulty line is executed by some
  test, otherwise they leave the FL population (count reported). Bugs with `cc = -1` are excluded (label status
  `unavailable`).
- 2026-12-05. Feature extraction keeps only unigram coverage/counts for all bugs (the n-gram ablations need trigram
  vocabularies that exceeded the memory cap on large Closure bugs); n-gram ablations are run on dev bugs only.

## 7. Addendum: frozen method (2026-12-05, before any test-split result)

Selection on the Defects4J dev split (76 eligible bugs; Math-12 has no labels) over the 87 configurations of
`experiments/method/gridfinal.py` (rank fault posterior "FPCC", DStar*2 ranks; gamma in {0.75,1,1.25,1.5,2}, core in
{0,1}, decision in {expected-F1, tau 0.3/0.5/0.7/0.8/0.9}, plus capped variants), with the rule of section 5
(`select_frozen.py`, written `frozen.json`):

- **FPCC-F1**: gamma = 1.25, core = 1 (elements executed by all failing tests), p(t) >= 0.3.
  Dev: pooled P/R/F1 0.589/0.392/0.470, MCC 0.419 (all_pass 0.231, Tech-II 0.325, cov_sim 0.293).
- **FPCC-FL**: gamma = 2, core = 0, decision = posterior-expected F1, treatment **clean**.
  Dev DStar MFR 111.9 vs original 115.3 (20 better / 19 worse, p = 0.98): the FL gain on dev is negligible.
- Both points are implemented in `efl.ccd` (efl repository; defaults = FPCC-F1) and match the experiment code exactly
  (`parity_efl.py`).
- Evaluation then runs once: `final.py test`, `final.py all`, `final.py siemens`.
