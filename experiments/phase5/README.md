# Phase 5 prototype: LM cross-entropy CC detector and ceiling study

This directory holds the code for the phase-5 report (`reports/phase5_prototype.md`).
It reads the Siemens efl-dataset-v2 in `work/siemens/01-instrumentation/results` and does
not modify it. All fault-localisation (FL) numbers are computed at **predicate level**
(fault = any `summary.json` `fault_predicate_ids`; tie-averaged rank of the first fault
predicate among executed predicates). They are for relative comparison only.

## Run

```bash
./run_all.sh              # full pipeline, JOBS=8 worker processes by default
JOBS=10 ./run_all.sh
```

To run one step, call it with the venv python (`$EP_ROOT/work/phase5/.venv/bin/python`) from this directory:

| Step | Script | Wall time (8-10 procs) | Output |
|---|---|---|---|
| 1 | `extract_efl.py` caches `detected_cc`, candidates and the predicate ranking of every failing target from the legacy/enhanced EFL `analysis_summary.json` files | ~2 min | `work/phase5/efl_cache/*.json.gz` |
| 2 | `ceiling.py` runs PART 1 (synthetic predicted-CC sets, p x r grid, 5 seeds, random and "similar" FPs). `python ceiling.py analyse` re-runs only the analysis | ~5 min | `results/ceiling/` |
| 3 | `lmce.py [prog \| prog/vK ...]` runs PART 2 for each version: all 540 LM-CE configurations, plus EFL rows on the same footing. It resumes: versions that are already done are skipped | ~1.5 h | `work/phase5/lmce_versions/*.pkl` |
| 4 | `lmce_analyse.py` does the PART 2 analysis: LOPO selection, global best, comparisons and figures | ~1 min | `results/lmce/` |
| 5 | `lmce_topk.py` runs PART 2b: relabel or cleanse only the top-q % most failure-like passing tests (LOPO). `python lmce_topk.py analyse` re-runs only the analysis | ~10 min | `work/phase5/lmce_topk/`, `results/lmce/topk_*` |
| 6 | `thesis_metric.py` runs PART 3 (reconciling the old "detected fault" metric) | seconds | `results/thesis_metric/` |
| 7 | `cc_baselines.py` (trivial CC baselines, MCC, per-program tables, coverage-only ablation) and `core_all_fl.py` (FL effect of the core_all rule) | ~5 min | `work/phase5/cc_baselines_versions/`, `results/cc_baselines/` |
| 8 | `selective.py` runs PART 4, selective CC treatment: label-free per-version reliability signals, precision-raising prediction sets (LM-CE ∩ enhanced EFL, GMM posterior ≥ c, top-k), and a policy "apply relabel/hard/soft only if signal ≥ τ, else raw SBFL" chosen by LOPO. `python selective.py analyse` re-runs only the analysis | ~3 min | `work/phase5/selective_versions/`, `results/selective/` |

## Modules

* `common.py` handles paths, data loading (`Version`), the weighted SBFL formulas (Ochiai, DStar2, Tarantula, Op2), the
  tie-averaged predicate rank, the Wilcoxon (one-sided, improvement) test and Cliff's delta.
  The excluded versions are printtokens v4/v6, totinfo v2 (no exact oracle) and replace v32 / schedule2 v9 (no failing test).
* `lm.py` contains the vectorised n-gram LMs (interpolated Kneser-Ney, Witten-Bell, additive) with **exact
  leave-one-out**. A trace is represented by its N-gram count vector. A model is a weight
  vector over unique traces, so every count statistic is a sparse mat-vec. The LOO correction
  subtracts one copy of the scored trace from raw counts, type existence, KN continuation
  counts and the context totals and type counts. Only the discounts are kept at their full-corpus values.
  It was checked against brute-force retraining: max |Δlog P| = 0.
* `lmce.py` holds the scoring variants (pooled / per-target max / mean, fail-observed mask), the
  decisions (s>0, Otsu, 2-GMM), iterative purification, the probabilities for soft weighting and the
  FL treatments.
* `plotstyle.py` is the shared figure style.

## Porting notes

The parts that matter for `efl` are `lm.Corpus.stats / logp / logp_loo` (about 150 lines of numpy,
straightforward to port to C++ with hash maps), the decision `gmm2`/`otsu`, and the purification loop
in `lmce.run_version`. The report says which configuration to port.
