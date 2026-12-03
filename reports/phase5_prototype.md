# Phase 5 prototype: LM cross-entropy CC detector, ceiling study, thesis-metric reconciliation

Date: 2026-12-02. Code: `experiments/phase5/` (entry `run_all.sh`, see its README). Figures and CSVs: `experiments/phase5/results/{ceiling,lmce,thesis_metric}/`. Intermediates (55 MB): `work/phase5/`.
Nothing under `efl/`, `benchmarks_datasets/`, `docs/` or `work/siemens/` was modified, and nothing was committed.

**Current numbers: "Update 2" and "Selective CC treatment" just below. "Update: re-run after the fault-mapping fix" and sections 0-3 are history on older datasets and are superseded.**
Compute: Python 3.12 + numpy/scipy/pandas, venv `work/phase5/.venv`, 8-10 worker processes with BLAS pinned to 1 thread each.

## Update 2: re-run after the marker, input and determinism fixes (2026-12-03)

Data: `reports/phase2_siemens.md` §11 (three data changes confounded, including an un-approved restore of missing replace inputs). 127 versions; predicate-level FL on all 127. Same protocol and code as the first update.

### CC detection with trivial baselines (`results/cc_baselines/cc_table.csv`)

CC prevalence among passing tests is 52.4 % pooled, 59.2 % mean per version. Macro values use the 122 versions with at least one CC test; precision per version uses versions with a non-empty set. MCC is 0 where undefined. p is the two-sided per-version Wilcoxon on F1 against "all passing".

| method | P / R / F1 micro | F1 macro | MCC micro [macro] | per-version P mean | F1 better/worse than all-CC, p |
|---|---|---|---|---|---|
| **trivial: every passing test is CC** | 0.524 / 1.000 / **0.688** | 0.708 | 0.000 [0.000] | 0.592 | |
| trivial: executes ≥ 1 predicate common to all failing tests | 0.524 / 1.000 / 0.688 | 0.708 | 0.000 [0.000] | 0.592 | identical to all-CC |
| same, ignoring predicates executed by every test | 0.528 / 1.000 / 0.691 | 0.712 | 0.094 [0.286] | 0.598 | 117/3, p < 1e-4 (tiny) |
| `core_all`: executes **all** predicates common to all failing tests | **1.000** / 0.387 / 0.558 | 0.501 | 0.481 [0.362] | 1.000 | 35/87, p < 1e-4 (worse) |
| enhanced EFL N=1 | 0.825 / 0.680 / 0.746 | 0.720 | 0.526 [0.504] | 0.836 | 66/56, **p = 0.26** |
| enhanced EFL N=2 | 0.855 / 0.627 / 0.723 | 0.689 | 0.524 [0.479] | 0.871 | 58/64, p = 0.80 |
| enhanced EFL N=5 | 0.874 / 0.548 / 0.674 | 0.624 | 0.490 [0.429] | 0.891 | 49/73, p = 0.02 (worse) |
| legacy EFL N=3 | 0.719 / 0.093 / 0.165 | 0.149 | 0.105 [0.074] | 0.696 | 6/116, worse |
| **LM-CE LOPO (all N)** | 0.554 / 0.783 / **0.649** | 0.679 | 0.101 [0.186] | 0.658 | 54/52, p = 0.27 |
| LM-CE LOPO N=2 | 0.569 / 0.793 / 0.663 | 0.694 | 0.149 [0.314] | 0.669 | 53/49, p = 0.90 |
| LM-CE LOPO N=1 (counts, no order) | 0.549 / 0.859 / 0.670 | 0.713 | 0.105 [0.229] | 0.695 | 52/48, p = 0.92 |
| **LM-CE LOPO, set of predicates (coverage only)** | 0.667 / 0.734 / **0.699** | 0.697 | 0.335 [0.355] | 0.746 | 54/52, p = 0.60 |
| LM-CE global best (optimistic) | 0.563 / 0.855 / 0.679 | 0.713 | | | |

Plain reading:

- **On F1, no detector we ran beats "every passing test is CC" significantly.** LM-CE (0.649, even its optimistic best 0.679) is *below* the trivial 0.688; enhanced N=1 (0.746) is above it but n.s. per version.
- **F1 is a poor criterion at this prevalence.** On MCC and precision, enhanced EFL clearly carries information (MCC 0.526 vs 0, per-version Wilcoxon p < 1e-4; pooled precision 0.825 vs 0.524). LM-CE's MCC is only 0.10.
- **LM-CE is now significantly worse than enhanced N=1** per version (F1 p = 0.019; n.s. vs N=2-5). On the previous data it was level; the parity claim does not hold on the corrected data.
- **Execution order does not help LM-CE.** With equal 108-configuration grids and LOPO, the coverage-only set model is numerically better than every N≥2 on micro F1 and MCC. Per version, vs the set model: N=2 F1 p = 0.70 / MCC p = 0.10; N=3 and N=4 worse in MCC (p < 1e-4); N=5 F1 p = 0.53 / MCC p = 0.079. The full grid (540 configurations) is worse in MCC (p < 1e-4). This ablation covers CC detection only, not FL.
- `core_all` has precision 1.0 **partly by definition**: CC means "executes a fault predicate", and in 126 of 127 versions some fault predicate is executed by every failing test. It is nevertheless label-free. It is empty in 18 versions.
- LOPO selection is **no longer stable**: `add N=2 tmax fo Otsu` in 3 folds, `add N=2 tmean fo Otsu` in 1, `wb N=5 tmax fo zero` (purified) in 2; see `results/lmce/lopo_choices.csv` (schedule2 held out: `add N=1 tmax fo zero`).

Pooled per-program precision (and mean per-version precision); TriCoCo and EVANS report pooled:

| program | all-CC | enhanced N=1 | legacy N=3 | LM-CE LOPO | LM-CE set |
|---|---|---|---|---|---|
| printtokens | 0.272 (0.272) | 0.666 (0.628) | 0.234 (0.278) | 0.278 (0.287) | 0.508 (0.515) |
| printtokens2 | 0.383 (0.385) | 0.764 (0.583) | 0.406 (0.450) | 0.391 (0.394) | 0.536 (0.500) |
| replace | 0.436 (0.436) | 0.737 (0.779) | 0.493 (0.459) | 0.467 (0.464) | 0.528 (0.543) |
| schedule | 0.641 (0.639) | 0.841 (0.848) | 0.778 (0.629) | 0.611 (0.609) | 0.765 (0.775) |
| schedule2 | 0.943 (0.942) | 0.996 (0.996) | 0.940 (0.973) | 0.925 (0.908) | 0.982 (0.945) |
| tcas | 0.665 (0.664) | 0.928 (0.907) | 1.000 (1.000) | 0.867 (0.861) | 0.936 (0.922) |
| totinfo | 0.695 (0.680) | 0.939 (0.870) | 0.642 (0.755) | 0.666 (0.674) | 0.887 (0.773) |

### Ceiling, FL and thesis metric

- Raw MFR: Ochiai 8.82, DStar2 8.72, Tarantula 11.70, Op2 6.80 (predicate level; phase 2's 8.05 is line level).
- Ceiling, Ochiai: relabel p=1, r=0.1 -> 3.27; hard p=1, r=1 -> 5.17. Bonferroni-significant relabel needs p ≥ 0.9 (random FPs) or p = 1.0 (similar FPs). Hard needs p ≥ 0.8 at r ≥ 0.9 (random) or p ≥ 0.9 at r = 1 (similar).
- **The ceiling assumes the true positives are a random sample of CC tests.** `core_all` violates that: precision 1.0 at recall 0.39, yet relabelling gives Ochiai 8.04, not about 3. High precision is therefore *not sufficient* for the ceiling gain; which CC tests are found matters.
- LM-CE LOPO (FL-selected): Ochiai 9.53 vs 8.82 (n.s., p = 0.083); DStar2 10.06 vs 8.72 (**worse**, p = 0.032). CC-selected hard cleansing is much worse (15.20). Enhanced N=1 hard cleansing 10.54 (worse, p = 0.013).
- LM-CE vs enhanced N=1 hard cleansing, Ochiai: -1.00, p = 0.066; no longer significant.
- Top-q relabel LOPO Ochiai 10.43 (worse, p = 0.041).
- Optimistic global best FL, Ochiai: 7.87 (uncorrected p = 0.009, chosen on the same data).
- Thesis `ranked_best` legacy N=3: 128/130 = 0.985 (unchanged).
- Best threshold-free macro AUC 0.733.

## Selective CC treatment (2026-12-03, `selective.py`, `results/selective/`)

**Question.** Can CC treatment be applied only to versions where a label-free signal says the prediction is precise, with raw SBFL elsewhere?

**Setup.** 14 signals x 20 prediction sets x 3 treatments (relabel, hard, soft0.5) x 10 thresholds + "never" = **8,401 policies searched per fold and formula** (4 formulas). Selected by LOPO on mean first-fault rank. Ranks are predicate level, 127 versions; Bonferroni over the 4 formulas.

**Leakage checks.** (1) Flipping every CC label in 4 versions leaves signals, sets and ranks unchanged (`leaktest`). (2) Destroying the held-out program's outcomes leaves the selected policy unchanged, for every fold and formula (asserted in `analyse`). **Caveat:** the LM-CE family (N=2, tmean, fo, Otsu, add/kn) was fixed from LOPO results on the *previous* data, which used all programs. It wins only 1 of 7 folds on the new data, so the family itself is not strictly held-out.

**Signals vs true per-version precision (Spearman).** LM-CE add: Jaccard with enhanced N=1 +0.46, bimodality +0.33, Otsu eta +0.26, margin -0.14. Enhanced N=1: margin -0.39, Otsu eta +0.33 (kn: +0.35), bimodality +0.32, Jaccard +0.26. Margin has the opposite sign to the one hypothesised. Correlations are moderate; none isolates P ≥ 0.9.

**Prediction sets (pooled P / R; mean per-version P; share of versions P ≥ 0.9).** all passing 0.524 / 1.000; 0.592; 31 %. LM-CE add 0.582 / 0.813; 0.681; 47 %. LM-CE ∩ enhanced N=1 0.836 / 0.624; 0.845; 72 %. GMM ≥ 0.9 / 0.95 / 0.99 (add) 0.578 / 0.571 / 0.505. Top-k (add, 0.25 x #failing) 0.480, *below* the trivial precision. Enhanced N=2 alone 0.855 / 0.627; 0.871; 73 %. Intersection, posterior and top-k do not beat it. Pooled per-program precision is in `prediction_set_precision.csv`.

| formula | raw MFR / MAR / Top-1 / Top-5 | **selective LOPO** | p two-sided (Bonf.) | Cliff's d | coverage | pooled / mean P of applied sets | better / worse |
|---|---|---|---|---|---|---|---|
| Ochiai | 8.82 / 15.04 / 0.213 / 0.528 | 10.74 / 16.47 / 0.197 / 0.496 | 0.0004 (0.0016) **worse** | -0.06 | 49 % | 0.879 / 0.802 | 13 / 39 |
| DStar2 | 8.72 / 14.95 / 0.221 / 0.528 | 9.30 / 15.46 / 0.197 / 0.528 | 0.040 (0.16) | -0.03 | 43 % | 0.865 / 0.848 | 16 / 31 |
| Tarantula | 11.70 / 17.40 / 0.189 / 0.488 | 11.41 / 17.15 / 0.189 / 0.504 | 0.50 (1.0) | +0.02 | 17 % | 0.872 / 0.888 | 10 / 6 |
| Op2 | 6.80 / 13.85 / 0.252 / 0.583 | 9.26 / 16.31 / 0.228 / 0.551 | 0.81 (1.0) | -0.04 | 23 % | 0.825 / 0.939 | 8 / 4 |

Top-3 / Top-10 and EXAM are in `selective_results.csv`. Negative Cliff's d means worse than raw. All worsened versions are treated ones (39, 31, 6, 4); untreated versions equal raw by construction.

**Sensitivity subset** (76 versions, one exact_line/enclosing_statement change): Ochiai 8.55 vs 6.97 (p = 0.032, Bonf. 0.13), DStar2 7.13 vs 6.83 (p = 0.25), Tarantula 9.99 vs 9.96, Op2 9.35 vs 5.18 (p = 0.37). Same direction.

**Optimistic global best (chosen on all data, not a result):** Ochiai 8.35 (p = 0.52), DStar2 8.02 (p = 0.70), Tarantula 10.88 (p = 0.16), Op2 6.49 (p < 1e-4, Bonf. 0.0005; 30 better / 2 worse). **The Op2 policy does not survive LOPO** (9.26), so it is selection noise over 8,401 candidates.

**Always-on soft0.5** is the only harmless treatment (Ochiai +0.09 to +0.14, n.s.) and gains nothing.

**Post-hoc: `core_all`** (no training, no threshold; `core_all_fl.py`). I tested this *after* seeing its precision, as 12 (formula, treatment) tests.

| rule | Ochiai MFR (8.82) / Top-1 / Top-5 | DStar2 MFR (8.72) / Top-1 / Top-5 | Op2 (6.80) | Tarantula (11.70) |
|---|---|---|---|---|
| relabel | 8.04 / 0.252 / 0.575; 33 better, 20 worse, p = 0.11 | 7.79 / 0.252 / 0.575; 40 / 15, p = 0.014 (Bonf. 0.17) | 6.77 | 11.99 |
| hard | 8.54 / 0.260 / 0.543, p = 0.97 | 8.40 / 0.260 / 0.543, p = 0.76 | 6.80 | 10.89 |

It improves the mean for Ochiai/DStar2 but is **not significant after correction** (Cliff's d ≤ 0.07). It is the only promising direction here and needs a fresh benchmark.

**Conclusion.** Selective treatment fails. The LOPO policy never significantly beats raw SBFL, is significantly worse for Ochiai, and harms 39 versions for 13 gained. Recommendation: do not put selective treatment in the paper as a method; report it as a negative result. Report CC detection with MCC, precision and the all-CC baseline, not F1 alone. If one follow-up is pursued, pre-register the training-free `core_all` relabel rule on Defects4J, with the coverage-only baselines above.

## Update: re-run after the fault-mapping fix (2026-12-02)

The unreachable-`IfMerge` oracle bug (section 0, "Data finding") is fixed in `siemens_instrumenter` v1.3.0 (`8bb218e`); see `reports/phase2_siemens.md` §10. Fault predicates are now mapped structurally from the changed statement:

- a changed condition maps to its branch predicates plus the predicate under which it is evaluated;
- a merge marker is never chosen over a statement-level predicate;
- `#define`/global changes map to their use sites;
- comment-only hunks are ignored.

68/132 versions got new fault predicates, and 25 changed `cc` labels. The pipeline was re-run unchanged with `JOBS=10 ./run_all.sh`, using the same LOPO protocol and exclusions, on the regenerated `work/siemens/01-instrumentation` and EFL outputs. The old intermediates are kept in `work/phase5/pre-fix/`, and `results/` was overwritten.

Population changes:

- The 5 never-executed versions now have executed fault predicates, so the **predicate-level FL population is 127, not 122**.
- The CC population is still 127.
- Fault predicate sets are larger (2.08 vs 1.31 predicates per version), so raw SBFL ranks are better than before.
- The phase-5 venv (`work/phase5/.venv`) was used, because the efl venv has no numpy/scipy/pandas.

### Before / after

| Quantity | before | after |
|---|---|---|
| FL population (predicate level) | 122 | 127 |
| raw Ochiai MFR / Top-5 (predicate level) | 13.74 / 0.443 | 9.17 / 0.512 |
| raw DStar2 MFR | 13.61 | 9.07 |
| **Ceiling, relabel, Bonferroni-significant: min precision (random FPs)** | p ≥ 0.8 at every recall | **p ≥ 0.9** (0.8 only at r = 0.1) |
| Ceiling, relabel, min precision (similar FPs) | p ≥ 0.9 | **p = 1.0** (0.9 only at r = 0.1) |
| Ceiling, hard, min precision at r = 1.0 (random / similar) | 0.6 / 0.7 | 0.7 / 0.8 |
| Ceiling, Ochiai MFR at relabel p=1, r=0.1 / hard p=1, r=1 | 3.70 / 8.47 | 3.13 / 5.10 (raw 9.17) |
| OLS slope of gain on precision / recall (relabel, random) | 2.06 / 0.01 | 3.47 / 0.005 |
| **LM-CE LOPO CC (127 versions): P / R / F1 micro [F1 macro]** | 0.508 / 0.743 / **0.604** [0.642] | 0.607 / 0.788 / **0.686** [0.698] |
| LM-CE global best CC (optimistic), `add, N=2, tmean, fo=1, otsu` | F1 0.624 [0.668] | F1 0.698 [0.722] |
| enhanced EFL N=1 CC: P / R / F1 micro [macro] | 0.655 / 0.655 / 0.655 [0.640] | 0.771 / 0.665 / 0.714 [0.690] |
| LM-CE vs enhanced N=1, per-version F1 (two-sided Wilcoxon) | p = 0.051 (n.s.) | p = 0.34 (n.s., mean ΔF1 +0.009) |
| LM-CE vs enhanced N=3 / N=5 | p = 0.11 / 0.024 | p = 0.047 / 0.011 (LM-CE better) |
| best macro AUC of s(t) | 0.72 | 0.73 (wb, pooled, N=5) |
| **FL: LM-CE LOPO (FL-selected) Ochiai MFR vs raw** | 13.77 vs 13.74 (+0.03, n.s.) | **10.09 vs 9.17 (+0.93, n.s., two-sided p = 0.09; 23 better / 26 worse)** |
| FL: LM-CE LOPO (FL-selected) DStar2 MFR vs raw | 13.83 vs 13.61 (n.s.) | **13.70 vs 9.07: significantly worse** (two-sided p = 1e-4) |
| FL: LM-CE LOPO vs enhanced N=1 hard cleansing (Ochiai) | −1.96 ranks, p = 5e-4, δ = 0.13 | −2.32 ranks, p = 0.001, δ = 0.13 |
| FL: LM-CE LOPO vs enhanced N=1 hard cleansing (DStar2) | −1.70, p = 0.001 | +1.74, n.s. |
| FL: enhanced N=1 hard cleansing vs raw (Ochiai) | +1.99 (worse) | +3.25 (worse, two-sided p = 2e-4) |
| FL: LM-CE global best (optimistic), Ochiai | 12.57 (−1.18, n.s.) | 8.35 (−0.82, n.s., p = 0.09) |
| Top-q relabel (LOPO) Ochiai / best top-q micro precision | 14.81 (worse) / 0.68 | 8.95 (−0.22, n.s.) / 0.77 (wb, N=5, pooled, q=0.5 %; still < 0.9) |
| Top-q hard (LOPO) Ochiai | 13.54 (−0.20, p = 0.009) | 9.17 (−0.00, n.s.) |
| Realised relabel ΔMFR, enhanced N=1 / N=3 (Ochiai) | +16.0 / +10.9 | +16.8 / +12.0 |
| Thesis metric `ranked_best`, legacy N=3 (thesis: 0.947) | 118/130 = 0.91 | **128/130 = 0.985** |
| Thesis metric, fault executed by a failing test (upper bound) | 119/130 | 128/130 |
| Legacy N=3 Top-5 / Top-10 over any target | 0.45 / 0.61 | 0.55 / 0.71 |

LOPO choices after the fix:

- **CC objective:** again the same family in all 7 folds, **N=2, tmean, fail-observed, Otsu, no purification**. Smoothing is `add` in 4 folds and `kn` in 3.
- **FL objective, Ochiai:** WB with the logistic soft weight w=1 in every fold, but N, variant and decision vary by fold.
- **FL objective, DStar2:** the selected treatment is unstable across folds (hard cleansing for held-out schedule, `soft_gmm` for schedule2). That drives its significant degradation.

Held-out micro F1, LM-CE vs enhanced N=1:

| program | LM-CE | enhanced N=1 |
|---|---|---|
| printtokens | 0.45 | 0.48 |
| printtokens2 | 0.57 | 0.76 |
| replace | 0.61 | 0.62 |
| schedule | 0.77 | 0.82 |
| schedule2 | **0.92** | 0.76 |
| tcas | 0.78 | 0.79 |
| totinfo | 0.79 | 0.78 |

**What changes in the conclusions:**

1. **Ceiling.** The precision bar is *higher* than first reported. Relabelling needs per-set precision ≥ 0.9 with random FPs and essentially 1.0 with similar FPs to be Bonferroni-significant, and hard cleansing needs r = 1.0 with p ≥ 0.7-0.8. Precision still dominates recall (relabel slope_p 3.47 vs slope_r 0.005). The raw baseline is stronger now (MFR 9.17), so the attainable headroom is smaller in absolute ranks: relabel at p = 1 reaches 2.8-3.1.
2. **LM-CE as a CC detector improves** to micro F1 0.686 / macro 0.698 under LOPO. It is on par with enhanced EFL N=1 (n.s.) and significantly better than enhanced N=3-5 and legacy. Both detectors gain from the corrected labels. The schedule/schedule2 versions with the broken oracle were exactly the ones where every predicted CC test counted as a false positive.
3. **LM-CE for FL is still not a win.**
   - Ochiai with the LOPO-selected soft weighting is n.s. vs raw (+0.93 ranks).
   - DStar2 with fold-unstable treatment choice is significantly worse.
   - It is still significantly better than enhanced EFL's own hard cleansing for Ochiai (−2.3 ranks).
   - No CC treatment from any detector significantly improves raw Ochiai or DStar2.
4. The **thesis "detected" figure** is now reproduced almost exactly by the near-trivial definition: 0.985 vs 0.947. The schedule/schedule2 shortfall in Part 3 was the oracle bug. This reinforces the point that it measures "fault executed and present in EFL's output", not localisation.

## 0. Setup and populations

- **Data:** efl-dataset-v2 Siemens traces (`traces.tsv.gz`), `summary.json` `fault_predicate_ids` and the ground-truth `cc` column.
- **EFL baselines:** legacy and enhanced, N = 1..5. Their `analysis_summary.json` files were cached at the start into `work/phase5/efl_cache/*.json.gz` (`extract_efl.py`).
- **CC population:** the 127 exact-oracle versions, the same exclusion as in phase 2 (printtokens v4/v6, totinfo v2, replace v32, schedule2 v9).
  Micro P/R of the EFL predicted sets reproduce phase 2 exactly (e.g. legacy N=1 0.589/0.121, enhanced N=1 0.655/0.655).
- **FL population:** 122 versions. FL is at **predicate level**:
  - candidates are the executed predicates;
  - rank is the tie-averaged rank of the first fault predicate;
  - MFR is the mean of that rank;
  - Top-k means rank ≤ k.

  Raw Ochiai gives MFR 13.74 and Top-5 0.443; raw DStar2 gives MFR 13.61.
- **Statistics:** Wilcoxon signed-rank, paired per version, one-sided "treatment better" unless stated. Cliff's δ > 0 means the treatment ranks better.
- **Data finding (fixed in siemens_instrumenter v1.3.0, see the Update section):** in 5 versions the `summary.json` fault predicate is **never executed by any test**, although tests fail. These are schedule v1, v4, v6 and schedule2 v2, v3. In all five the fault predicate is an `IfMerge` block a few lines *above* the changed line, e.g. schedule v1 maps changed line 105 (`for (...)`) to P11 `IfMerge` at line 103. So the fallback "resolve basic-block fault predicate from summary.json" picks an unreachable merge block. As a result these versions have `cc = 0` for every test, which is probably wrong. I excluded them only from predicate-level FL, where their rank is undefined; their CC labels are used as given.

## PART 1: ceiling / noise study (`ceiling.py`)

**Method.** For each version, precision p ∈ {0.3..1.0}, recall r ∈ {0.1..1.0} and seed ∈ {0..4}:

- TP = round(r·|CC|) tests sampled from the true CC tests.
- FP = round(TP·(1−p)/p) tests from the non-CC passing tests, either uniformly (**random**) or as the non-CC tests with the highest Jaccard coverage similarity to any failing test (**similar**, the "hard negatives" that a real detector confuses).

Treatments on the spectrum:

- **hard:** drop the predicted CC tests.
- **relabel:** count them as failing.
- **soft0.5:** weight their passing contribution by 0.5.

Soft w=1 is identical to hard for a binary set, so it is not repeated. The formulas are Ochiai, DStar2, Tarantula and Op2. The rank is averaged over the 5 seeds per version, then a Wilcoxon test against raw. Significance uses Bonferroni over the 80 grid cells (p < 0.05/80).

Outputs:

- `results/ceiling/heatmap_{random,similar}_{ochiai,dstar2,tarantula,op2}.png`: cells are ΔMFR % vs raw, `*` p<0.05, `**` Bonferroni. The EFL sets are drawn at their micro P/R, labelled with their *realised* ΔMFR.
- `ceiling_cells_*.csv`: all cells.
- `ceiling_frontier_*.csv`: minimum significant p per r and minimum r per p, plus OLS slopes.
- `efl_overlay.csv`.

### Ochiai MFR over the grid, random FPs (raw = 13.74)

| precision \ recall | 0.1 | 0.3 | 0.5 | 0.7 | 0.9 | 1.0 |
|---|---|---|---|---|---|---|
| **hard** p=0.5 | 14.5 | 14.8 | 15.6 | 15.9 | 15.3 | 12.5 |
| hard p=0.7 | 13.9 | 14.4 | 14.3 | 14.0 | 13.1 | 10.3 |
| hard p=0.9 | 13.7 | 13.5 | 13.8 | 13.2 | 12.1 | 9.5 |
| hard p=1.0 | 13.6 | 13.3 | 13.1 | 12.5 | 11.3 | **8.5** |
| **relabel** p=0.5 | 15.2 | 14.7 | 15.1 | 15.0 | 15.1 | 15.1 |
| relabel p=0.7 | 9.3 | 9.6 | 9.8 | 9.7 | 9.6 | 9.5 |
| relabel p=0.8 | 7.0 | 7.1 | 7.2 | 7.1 | 6.9 | 7.0 |
| relabel p=1.0 | **3.7** | 3.2 | 3.1 | 2.9 | 2.9 | 2.9 |
| soft0.5 p=1.0 | 13.7 | 13.6 | 13.4 | 13.3 | 13.2 | 13.1 |

### Minimum (p, r) for a Bonferroni-significant improvement (Ochiai; other formulas in the frontier CSVs)

| treatment | random FPs | similar FPs |
|---|---|---|
| hard | p ≥ 0.6 **at r = 1.0** only; p = 1.0 needs r ≥ 0.2 (gain small until r ≥ 0.8); p = 0.9 needs r ≥ 0.7 | p ≥ 0.7 at r = 1.0; p = 0.9 needs r = 1.0 |
| relabel | **p ≥ 0.8 at any recall (r ≥ 0.1)**; p = 0.7 gives −25…−31 % but only at p<0.05 | p ≥ 0.9 at any recall (p = 0.8 gives −35…−39 %, p<0.05) |
| soft0.5 | p ≥ 0.9 at r ≥ 0.5, p ≥ 0.3 at r = 1.0; gains ≤ 5 % everywhere | similar; ≤ 5 % |

DStar2 behaves like Ochiai. Op2 and Tarantula need p = 1.0 for relabel.

### Precision vs recall

In this grid **the gain depends far more on precision than on recall.** This replicates TriCoCo RQ2 (TSE 2024), which already showed with synthetic precision/recall that FL is more sensitive to precision; what this adds is the similar-FP model, the relabel/hard/soft contrast and the N=127 Siemens data. An OLS fit of relative MFR gain on (p, r) over the grid, Ochiai, random FPs, gives:

- hard: slope_p = 0.49, slope_r = 0.12;
- relabel: slope_p = 2.06, slope_r = 0.01;
- similar FPs: slope_p = 0.57 / 2.34, slope_r = 0.11 / 0.12.

Recall matters in only one place: hard cleansing has a cliff at r = 1.0. Removing *every* CC test zeroes `ep` of the fault predicate, so the fault predicate jumps to the top. Below r ≈ 0.8, hard cleansing at p ≤ 0.8 makes Ochiai *worse*, by up to +38 %. Relabel at p ≥ 0.8 roughly halves MFR already at r = 0.1, because every true CC test executes the fault predicate and adds `ef` to it. Below p = 0.6 relabel is strongly harmful (+10 to +100 %).

### Where the existing EFL predictions land (realised, Ochiai, 122 versions)

| EFL set | micro P | micro R | hard ΔMFR | relabel ΔMFR | soft0.5 ΔMFR |
|---|---|---|---|---|---|
| legacy N=1 / 3 / 5 | 0.59 / 0.68 / 0.73 | 0.12 / 0.09 / 0.08 | +0.27 / +0.10 / +0.11 | +5.8 / +1.4 / +1.0 | +0.03 |
| enhanced N=1 / 3 / 5 | 0.66 / 0.65 / 0.67 | 0.65 / 0.52 / 0.48 | +1.99 / +1.36 / +0.88 | **+16.0 / +10.9 / +9.2** | +0.12 / +0.13 / +0.15 |

None of these is significantly better than raw.

**Hard cleansing:** enhanced EFL sits in the region that the "similar-FP" grid predicts to be harmful, at about +10-15 %, and that is what it gets: +6 to +14 %.

**Relabel:** enhanced EFL is far worse than either synthetic model predicts. At P ≈ 0.65 the random grid predicts −25 % and the similar grid about −10 %, but the realised effect is +67 to +116 %.

The reason is that precision is very heterogeneous across versions. Enhanced N=1 has per-version precision ≥ 0.8 on 75 versions but < 0.3 on 23, and 0 on 11, some of them versions with zero true CC. Relabelling hundreds of FPs in those versions destroys the ranking and dominates the mean. **So the practical target is *per-version* precision ≥ 0.8, not micro precision.**

## PART 2: LM cross-entropy CC detector (LM-CE) (`lm.py`, `lmce.py`, `lmce_analyse.py`)

### Method

**Tokens and models.** Tokens are the predicate ids plus `<s>` (N−1 pad copies) and `</s>`. Identical traces with the same status are deduplicated, and their multiplicities are kept as weights. Every predicted position has exactly one N-gram, so a trace is a sparse N-gram count vector. A model is a weight vector over unique traces, and all count statistics are sparse mat-vecs.

**Smoothing.** P_0 = 1/|V| and |V| = #predicates + 1.

- **Interpolated Kneser-Ney (KN):** `P_j(w|h) = [max(a_j(hw) − D_j, 0) + D_j·B_j(h)·P_{j−1}(w|h')] / A_j(h)`.
  - a_j is the raw count at j = N or for `<s>`-initial grams, otherwise the continuation count N1+(·hw).
  - A_j(h) = Σ_w a_j(hw), B_j(h) = #{w : a_j(hw) > 0}, and D_j = n1/(n1 + 2·n2).
  - If A_j(h) = 0, back off to P_{j−1}.
- **Witten-Bell (WB):** `P_j = (c(hw) + B_j(h)·P_{j−1}) / (c(h) + B_j(h))`.
- **Additive (add, order N only):** `P = (c(hw) + 0.1) / (c(h) + 0.1·|V|)`.

**Score.** `H_M(t) = −(1/|t|) Σ_i log2 P_M(w_i | h_i)` and `s(t) = H_P(t) − H_F(t)`. Higher s means more failure-like.

- H_P uses M_P (passing traces) with **exact leave-one-out**. One copy of t is subtracted from the raw counts and from type existence, and therefore from the KN continuation counts and from A and B. Only D_j stays at its full-corpus value. Against brute-force retraining the error is max |Δlog P| = 0.
- **pooled:** M_F is trained on all failing traces.
- **tmax / tmean:** one M_F per unique failing trace (the target, at most 100 targets), and s = max_f or mean_f of (H_P − H_{F_f}).
- **fail-observed (fo = 1):** only N-grams that occur in the failing training traces contribute to both sums. The normalisation stays 1/|t|.

**Iterative purification.** M_P is retrained without the currently predicted CC tests, and all tests are rescored until the predicted set is stable (at most 5 rounds).

**Decision**, made per version on the passing tests' scores:

- s > 0 (`zero`);
- Otsu (256-bin histogram);
- 2-component 1-D GMM, posterior of the high-mean component > 0.5.

**CC probability for soft weighting:** the GMM posterior, or `sigmoid((s − θ)/τ)` with θ = the decision threshold and τ = std(s)/4.

**FL treatments:** hard cleanse of the predicted set, and soft `w_pass(t) = 1 − w·prob(t)` for w ∈ {1, 0.5}. Formulas: Ochiai and DStar2.

**Grid:** 3 smoothings × N 1..5 × 3 variants × fo {0,1} × 3 decisions × purify {0,1} = **540 configurations**, each with 5 FL treatments × 2 formulas.

**Honest selection.** Leave-one-program-out (LOPO): the configuration is chosen on 6 programs and reported on the 7th, and the 7 held-out parts are concatenated.

- Objective (a) is CC micro F1.
- Objective (b) is the (configuration, treatment) pair with the lowest mean rank of that formula.
- The single best configuration over all data is reported separately and labelled **optimistic**.

### LOPO choices (`results/lmce/lopo_choices.csv`)

- **CC objective:** the same family in all 7 folds, **N = 2, tmean, fail-observed, Otsu, no purification**. Smoothing is `add` in 5 folds and `kn` in 2 (tcas, totinfo held out). Training micro F1 was 0.58-0.66.
- **FL objective:** **WB, tmax, no fo, GMM decision, soft weighting with the logistic probability, w = 1**. N = 1 in 6 folds; N = 4/5 when replace is held out.

### CC detection (127 versions, `cc_comparison.csv`, `lopo_per_program.csv`, figure `cc_pr_scatter.png`)

| method | P micro | R micro | **F1 micro** | F1 macro | per-version F1 vs LM-CE (Wilcoxon, two-sided) |
|---|---|---|---|---|---|
| **LM-CE LOPO (held-out)** | 0.508 | 0.743 | **0.604** | **0.642** | |
| LM-CE global best (optimistic) `add, N=2, tmean, fo=1, otsu` | 0.518 | 0.785 | 0.624 | 0.668 | |
| enhanced EFL N=1 | 0.655 | 0.655 | 0.655 | 0.640 | p = 0.051, mean ΔF1 +0.002, Cliff's δ −0.04 (n.s.) |
| enhanced EFL N=3 | 0.650 | 0.516 | 0.575 | 0.560 | p = 0.11 |
| enhanced EFL N=5 | 0.668 | 0.477 | 0.557 | 0.538 | p = 0.024 (LM-CE better) |
| legacy EFL N=3 | 0.679 | 0.090 | 0.158 | 0.142 | p = 1e-20 (LM-CE better, δ = 0.80) |

Per program, held-out micro F1 for LM-CE vs enhanced N=1:

| program | LM-CE | enhanced N=1 |
|---|---|---|
| printtokens | 0.45 | 0.48 |
| printtokens2 | 0.48 | 0.73 |
| replace | 0.53 | 0.60 |
| schedule | 0.56 | 0.59 |
| schedule2 | 0.63 | 0.50 |
| tcas | 0.77 | 0.76 |
| totinfo | 0.79 | 0.78 |

Threshold-free separability is limited. The best macro AUC of s(t) against the ground-truth CC labels is **0.72** (pooled, WB, N = 5, no fo; `auc_by_order.csv/png`). Unigram-level per-target scores without fo are anti-correlated with CC (AUC 0.40-0.48).

Ablation (`ablation.csv`):

- N = 2 is best for F1; AUC rises up to N = 3-5.
- tmean > tmax > pooled.
- fail-observed helps F1, from 0.57 to 0.62.
- Otsu ≈ GMM ≫ s>0. The s>0 threshold over-predicts heavily.
- Purification does not help: the best F1 with and without it is 0.619 vs 0.624.
- The smoothing method barely matters: 0.622-0.624.

### FL gain on SBFL (FL population 122, `fl_comparison.csv`, `fl_global_best.csv`)

| method (Ochiai) | MFR | Δ vs raw | Top-1 / Top-5 | Wilcoxon vs raw (one-sided) | Cliff's δ |
|---|---|---|---|---|---|
| raw Ochiai | 13.74 | | 0.098 / 0.443 | | |
| **LM-CE LOPO, FL-selected (soft_sig w=1)** | **13.77** | +0.03 | 0.098 / 0.475 | p = 0.78 (n.s.; 22 better, 25 worse) | 0.006 |
| LM-CE LOPO, CC-selected, hard | 18.91 | +5.17 | 0.041 / 0.262 | significantly **worse** (two-sided p = 1e-7) | −0.24 |
| LM-CE LOPO, CC-selected, soft_gmm w=0.5 | 14.03 | +0.29 | | n.s. | −0.01 |
| LM-CE LOPO, CC-selected, soft_sig w=0.5 | 13.90 | +0.16 | | n.s. | −0.01 |
| LM-CE global best (optimistic) `wb, N=1, tmax, gmm, soft_sig w=1` | 12.57 | −1.18 | 0.098 / 0.500 | p = 0.12 (n.s.) | 0.04 |
| enhanced EFL N=1 hard | 15.73 | +1.99 | 0.041 / 0.393 | worse (two-sided p = 4e-4) | −0.12 |
| enhanced EFL N=4 hard | 14.60 | +0.86 | | worse (two-sided p = 0.011) | −0.04 |
| legacy EFL N=3 hard | 13.84 | +0.10 | | n.s. | −0.01 |

LM-CE LOPO (FL-selected) **vs enhanced EFL hard cleansing**, paired:

| enhanced N | Ochiai: MFR difference, p, Cliff's δ | DStar2: MFR difference, p |
|---|---|---|
| N=1 | −1.96 ranks, p = 5e-4, δ = 0.13 | −1.70, p = 0.001 |
| N=2 | −1.64, p = 0.010 | |
| N=3 | −1.34, p = 0.007 | |
| N=4 | −0.83, p = 0.025 | |
| N=5 | −0.85, p = 0.012 | |

Against legacy, LM-CE is n.s. at every N. For DStar2 the picture is the same: LM-CE 13.83 vs raw 13.61, n.s.

So LM-CE does not hurt the way EFL-predicted cleansing does, but it **does not improve raw SBFL**.

### PART 2b: precision-first use of the score (`lmce_topk.py`, `topk_fl.csv`, `topk_relabel_vs_precision.png`)

Following Part 1, only the top-q % most failure-like passing tests were relabelled or cleansed, with q ∈ {0.5, 1, 2, 5, 10, 20} %.

The configurations were KN/WB × N 1..5 × 3 variants × fo, with no purification, and everything was selected by LOPO.

- **Precision is the problem.** The best micro precision of any top-q set is **0.68**, at q = 0.5 % with WB, N = 5. The overall CC base rate among passing tests is 0.43, and Part 1 says ≥ 0.8 is needed.
- **LOPO relabel top-q:** Ochiai MFR 14.81 (+1.07, worse, two-sided p = 0.03). The optimistic global best is 12.56 (−1.18, n.s.).
- **LOPO hard top-q (q = 20 %):** Ochiai 13.54 (−0.20). That is significant one-sided (p = 0.009; 23 better, 11 worse), but the effect is negligible (Cliff's δ = 0.01).

### Runtime (`runtime.csv`, `runtime_corpus_build_by_N.csv`)

Python, one core per version:

- **Full 540-configuration grid** (including purification and all FL treatments): replace median 301 s per version (max 415 s), printtokens/printtokens2 233/244 s, schedule2 150 s, schedule 112 s, totinfo 32 s, tcas 0.9 s. The whole run took about 80 min wall on 8 processes.
- **One configuration end to end:**
  - corpus build ≤ 4.2 s (printtokens2) and ≈ 2.2 s for replace (dedup plus N-gram encoding of up to 4.6 M tokens);
  - model statistics ≤ 0.8 s;
  - scoring and decision ≤ 0.6 s;
  - total **≤ ~5 s per version**, with peak RSS around 0.3-0.7 GB per process.

  For comparison, enhanced EFL C++ needs 1.1-2.5 s per dataset. A C++ port would be well under that, because the exact-LOO statistics are linear-time hash-map updates.
- The ceiling study took about 2 min (8 processes) for random FPs only, and roughly 15 min on 2 processes with both FP modes.

## PART 3: thesis metric reconciliation (`thesis_metric.py`, `results/thesis_metric/definitions.csv`)

The old thesis table reports 143/151 detected (0.947). Our denominators are the 130 analysed versions:

| program | ours | thesis |
|---|---|---|
| printtokens | 7 | 11 |
| printtokens2 | 10 | 10 |
| schedule | 9 | 10 |
| schedule2 | 9 | 10 |
| totinfo | 23 | 23 |
| tcas | 41 | 51 |
| replace | 31 | 36 |

The thesis counted **21 more "faults"** than the SIR versions we have. It most likely counted multi-location faults separately, or used another version set; this cannot be resolved from the outputs.

Legacy EFL N=3, per-version rates:

| definition of "EFL detected the fault" | detected | rate |
|---|---|---|
| fault predicate in the max-score candidate n-grams of ANY failing target (`cand_any`) | 38/130 | 0.29 |
| ... of the best target (`cand_best`) | 24/130 | 0.18 |
| fault predicate in Top-1 / Top-5 / Top-10 of the best target's predicate ranking | 2 / 35 / 40 | 0.02 / 0.27 / 0.31 |
| fault predicate in Top-5 / Top-10 of ANY target's ranking | 59 / 79 | 0.45 / 0.61 |
| **fault predicate appears anywhere in the best target's ranking (`ranked_best`)** | **118/130** | **0.91** |
| some failing test executes a fault predicate (upper bound of every definition) | 119/130 | 0.92 |

For comparison, enhanced EFL N=1 gives `cand_any` 55/130 (0.42) and Top-10 over any target 89/130 (0.68).

**Only a near-trivial definition reproduces the thesis level.** "The fault predicate is part of an n-gram that EFL outputs/ranks", which is essentially "the failing trace executes the fault", gives 0.91 against 0.947. Per program it gives:

| program | ranked_best | thesis |
|---|---|---|
| printtokens2 | 10/10 | 10/10 |
| totinfo | 23/23 | 20/23 |
| tcas | 41/41 | 48/51 |
| replace | 27/31 | 35/36 |
| schedule | 6/9 | 10/10 |
| schedule2 | 6/9 | 10/10 |
| printtokens | 5/7 | 10/11 |

Two known issues explain the shortfall. In schedule/schedule2 it is exactly the unreachable-`IfMerge` oracle bug described in section 0. In printtokens it is v4/v6, which are header-only data faults with no fault predicate. Any definition that measures localisation (candidates or Top-k) gives 0.02-0.61, far below 0.947.

So the thesis number is reproducible only as **"fault executed and present in EFL's n-gram output"**, which is not a fault-localisation metric. It is roughly "Top-∞", where Top-10 is about 0.31 for the best target. I could not reproduce the exact per-program counts because the denominators differ.

## Conclusions

1. **Ceiling.** CC-aware SBFL has a large ceiling: relabel at p = 1 takes Ochiai MFR from 13.7 to 2.9-3.7. Reaching it requires **precision ≥ 0.8 (random FPs) or ≥ 0.9 (realistic, similar FPs), and it must hold per version**. Recall is almost irrelevant for relabelling (r = 0.1 suffices). Hard cleansing needs recall close to 1.0 together with p ≥ 0.6-0.7, and is harmful elsewhere. Soft weighting is safe but gains ≤ 5 %.
2. **LM-CE as a CC detector.** It is a principled, position-invariant entropy score with exact LOO. Under honest LOPO it reaches **micro F1 0.604 / macro F1 0.642**. That is on par with enhanced EFL N=1 per version (macro 0.640, p = 0.051 n.s.) and far above legacy (0.16). Its threshold-free separability is only AUC ≈ 0.72, and its best top-0.5 % precision is 0.68.
3. **LM-CE for FL.** None of the detectors we ran (LM-CE, legacy/enhanced EFL) clears the precision bar in every version, so **no CC treatment significantly improves raw Ochiai/DStar2**. LM-CE with LOPO-selected soft weighting is neutral (13.77 vs 13.74). It is significantly better than enhanced EFL's own cleansing (−1.96 ranks vs N=1, p = 5e-4, small effect), because it degrades gracefully instead of hurting.
4. **The bottleneck.** Ground-truth CC means "executes the fault predicate". A passing test executes the fault predicate whether or not its trace *looks* failure-like, so any failure-likeness score, including EFL's, is capped well below the precision needed. ~~A detector that reaches per-version precision ≥ 0.8 essentially has to know the fault location, so CC detection and FL are nearly circular.~~ *Withdrawn: `core_all` (Update 2) has precision 1.0 without knowing the fault location, and TriCoCo reports pooled precision .90/.96/.93 on Chart/Lang/Math.*

## What to port into efl

- **Port (superseded by Update 2: do not port, order adds nothing and LM-CE is below the all-CC baseline):** the `lm.Corpus` exact-LOO n-gram LM, about 150 lines; KN or WB, both fine. Use the **tmean + fail-observed, N = 2, Otsu** configuration for CC prediction, since it was LOPO-stable in 7/7 folds. Its CC F1 matches enhanced EFL, it is principled (cross-entropy difference), it has no position dependence, and it is cheap.
- **Change in the evaluator / pipeline:**
  - Use CC predictions only through **soft weighting with w ≤ 0.5**, or with the calibrated probability, never through relabelling. Relabel is the most harmful option for every realistic detector (+67…+116 % MFR with enhanced EFL).
  - Hard cleansing should be optional and off by default.
  - Report per-version precision, not only micro.
- **Do not port:** iterative purification (no gain); per-target max (worse than mean); additive smoothing as anything but a baseline.
- **For the paper:**
  - Report the ceiling grid as a replication/extension of TriCoCo RQ2 (precision dominance is theirs), not as a new finding.
  - Be explicit that predicted-CC cleansing does not significantly beat raw SBFL on Siemens for any detector tested.
  - Replace the thesis "detected fault" column by Top-k / EXAM, or describe it explicitly as "fault executed and present in n-gram output".
- **Before the line-level re-run:** fix the instrumenter's unreachable-`IfMerge` fault-predicate fallback (5 versions), because it also corrupts the `cc` ground truth there. *Done (siemens_instrumenter `8bb218e`, efl `1cc2216`); see the Update section.*
