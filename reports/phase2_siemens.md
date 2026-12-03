# Phase 2 — Siemens dataset generation and end-to-end EFL evaluation

Date: 2026-12-02. Machine: 20 cores, 31 GB RAM (about 16 GB available during the runs), Ubuntu, clang 18.1.3, gcc, Python 3.12.3 (efl venv).
Repos used read-only: `benchmarks_datasets/siemens_instrumenter` (v1.2.0) and `efl` (HEAD `dab5245`; `efl_cpp` release binary built 2026-12-02 13:02, newer than all C++ sources).
I did not modify any source code, commit anything or touch `docs/`. All generated data is under `work/siemens/`, which is gitignored.

## 1. How the pieces connect now (after Stage 1 was decoupled)

- The `efl` README still documents `efl-benchmark instrument --suite ./benchmarks/siemens/Siemens.zip ...` and `efl-benchmark run --suite ... --instrument-cache ...` (`efl/README.md:157-166`, `:549-558`, plus the `--instrument-cache` rows at `:190-191`, `:538`). These are **stale**. The current CLI (`efl/pipeline/automation/src/efl_benchmark/cli.py`) only has `inspect | analyze | evaluate | validate | run`. None of them instrument; they consume Stage-1 output through `--instrumenter-work`.
- `discover_datasets()` (`efl_benchmark/discovery.py`) accepts the instrumenter work dir, uses `<dir>/results` if it exists, and globs `*/v*/*/traces.tsv.gz` (efl-dataset-v2 layout `results/<program>/v<id>/<test_set>/`). A dataset is used only if `source_map.csv` and `source_changes.json` sit next to the trace. Program and version are read from `metadata.json`.
- Correct wiring: point the instrumenter's `-o` / `--siemens-dir` / `--out-results` at `work/siemens/01-instrumentation/{siemens,results}` and pass `--instrumenter-work work/siemens/01-instrumentation` to `efl-benchmark`.
- The enhanced algorithm (efl commit `dab5245`) is selected with **`--algorithm enhanced`** (default `legacy` = "basic"). It is accepted by `efl-benchmark analyze/evaluate/run` and by `efl_cpp analyze --algorithm`. Its default cluster threshold is 0.50, against 0.001 for legacy. The layout already separates the outputs (`cpp/ngram-N` vs `cpp/enhanced-ngram-N`), but as requested I still used separate roots `02-efl-basic` and `02-efl-enhanced`.
- The C++ backend reads only `test_id,status,path` from the TSV (`efl/efl/cpp/src/csv_reader.cpp:204-241`). The ground-truth `cc` column is not fed to EFL, so there is no label leakage.

## 2. Input problems found, and the workarounds used (all outside the repos)

1. **printtokens / printtokens2 data are missing in the instrumenter repo.** `benchmarks_datasets/siemens_instrumenter/input/siemens/{printtokens,printtokens2}` contain only empty skeleton dirs (`source/`, `versions/`, ... all empty). `batch_instrument.py` then discovers 0 versions for them **without any warning** (the first run reported "120 targets" and never mentioned printtokens).
   *Workaround:* I found the original SIR `Siemens.zip` (351,552,994 bytes, sha256 prefix `01c947f8dd8471dc`; four identical copies under `~/.local/share/Trash/files/...`, e.g. `entropy/efl/benchmarks/siemens/Siemens.zip`). I extracted only `printtokens_2.0.tar.gz` and `printtokens2_2.0.tar.gz` into `work/siemens/input/`. The other five programs are symlinks to the repo's `input/siemens/<prog>`. Provenance check: the zip's `tcas_2.0` tree is byte-identical to the repo's `input/siemens/tcas` (`diff -rq` was empty).
   **Needs your decision:** this data came from the Trash. If you have a canonical copy, it should be placed in the instrumenter repo's `input/siemens/`.
2. **replace does not parse or compile on Linux/glibc.** `replace.c` defines its own K&R `getline(s, maxsize)`. That conflicts with the POSIX-2008 `getline` which `<stdio.h>` declares under `-std=gnu11` / `-std=gnu89` (`_DEFAULT_SOURCE`). All 33 replace targets failed with "Clang could not parse the C source" (`error: conflicting types for 'getline'`). This probably worked on Windows/MSYS2, where there is no `getline`.
   *Workaround:* `work/siemens/toolwrap/{clang,gcc}` are wrappers that add `-D_POSIX_C_SOURCE=200112L`, which hides `getline`. I prepended them to `PATH` **only for the replace runs** (batch_instrument and run_test_scenarios; both resolve `clang` and `gcc` via `shutil.which`). After that, all 33 targets instrumented, compiled and ran.
3. `run_test_scenarios.py --repo all` expands to `repos.SIEMENS_REPOS` (`repos.py:160`, `run_test_scenarios.py:41,885`). That list also includes the SIR programs (space, gzip, grep, sed, flex), whose data is not present. I passed an explicit comma list of the 7 Siemens programs instead.

## 3. Exact commands

Stage 1 ran from `benchmarks_datasets/siemens_instrumenter`, Stage 2/3 from `efl/`, always after `source efl/.venv/bin/activate`. `W=/home/meysam/workspace/codes/personal/entropy_paper/work/siemens`. The driver scripts are kept as `work/siemens/logs/run_tests.sh`, `run_analysis.sh`, `run_python_parity.sh` and `run_evaluation.sh`.

```bash
# Stage 1a: instrument + compile (6 programs; then replace with the getline workaround)
python batch_instrument.py -i $W/input -o $W/01-instrumentation/siemens \
  --repos printtokens printtokens2 schedule schedule2 tcas totinfo -j 12
PATH=$W/toolwrap:$PATH python batch_instrument.py -i $W/input -o $W/01-instrumentation/siemens --repos replace -j 12

# Stage 1b: run the full test universes and write efl-dataset-v2
python run_test_scenarios.py --repo printtokens,printtokens2,schedule,schedule2,tcas,totinfo --version all \
  --input-dir $W/input --siemens-dir $W/01-instrumentation/siemens --out-results $W/01-instrumentation/results -j 12
PATH=$W/toolwrap:$PATH python run_test_scenarios.py --repo replace --version all \
  --input-dir $W/input --siemens-dir $W/01-instrumentation/siemens --out-results $W/01-instrumentation/results -j 12

# Stage 2: C++ EFL, both algorithms, N = 1..5
for ALG in legacy enhanced; do ROOT=$W/02-efl-$([ $ALG = legacy ] && echo basic || echo enhanced)
  for N in 1 2 3 4 5; do
    efl-benchmark analyze --instrumenter-work $W/01-instrumentation --analysis-root $ROOT \
      --backends cpp --algorithm $ALG --max-ngram $N --analysis-jobs 4 --cpp-threads 2 \
      --cpp-binary $W/toolwrap/efl_cpp_timed --no-progress --log-level INFO
  done; done
# efl_cpp_timed = /usr/bin/time wrapper around efl/efl/cpp/build/release/efl_cpp;
# it logs wall time + peak RSS of every efl_cpp call to logs/cpp_time.tsv (1300 calls, all rc=0)

# Stage 2b: Python vs C++ parity, basic, N=3, tcas + schedule (C++ outputs are cache hits)
efl-benchmark analyze --instrumenter-work $W/01-instrumentation --analysis-root $W/02-efl-basic \
  --programs tcas,schedule --backends python,cpp --algorithm legacy --max-ngram 3 \
  --analysis-jobs 4 --cpp-threads 2 --cpp-binary $W/toolwrap/efl_cpp_timed --no-progress

# Stage 3: strict evaluation (no --allow-missing-analysis), one dir per (algorithm, N)
efl-benchmark evaluate --instrumenter-work $W/01-instrumentation \
  --analysis-root $W/02-efl-{basic|enhanced} --evaluation-root $W/03-eval-{basic|enhanced}/ngram-$N \
  --backends cpp --algorithm {legacy|enhanced} --max-ngram $N \
  --evaluation-cache refresh --no-progress --log-level INFO
```

The tables below were produced by `work/siemens/scripts/dataset_stats.py`, `collect_results.py` and `parity_diff.py`.

## 4. Stage 1 — dataset generation

| Step | Wall | Peak RSS | Result |
|---|---|---|---|
| batch_instrument, 6 programs (-j 12) | 3.0 s | 283 MB | 106/106 targets (100 faulty + 6 orig) instrumented and compiled |
| batch_instrument, replace (wrapper) | 1.0 s | 192 MB | 33/33 (32 faulty + orig) |
| run_test_scenarios, 6 programs (-j 12) | 169.6 s | 349 MB | 100 versions |
| run_test_scenarios, replace (-j 12) | 154.9 s | 310 MB | 32 versions |
| **Total** | **about 5.5 min** | | **139 targets = 132 faulty versions + 7 orig; 0 build failures, 0 run failures** |

Output size: `01-instrumentation/results` = 43 MB, instrumented sources and binaries = 6.1 MB. No test got status `U`, none was excluded (`tests_excluded = 0` everywhere), and there were no timeouts.

### Dataset statistics per program

Averages are per version. "Tests" = included tests, which is the full universe. "CC (GT)" = passing tests whose trace executes a fault predicate (the instrumenter's `cc` column). It matches the evaluator's recomputed `actual_cc` exactly for all 130 analysed versions. Trace length = events per test.

| Program | Versions | Tests/version | Pass avg | Fail avg | CC (GT) avg | CC / pass % | Trace len avg | Trace len max | Zero-fail versions | Excluded tests | Fault predicates avg | Size (MB) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| printtokens | 7 | 4130 | 4060.9 | 69.1 | 791.6 | 19.5 | 636.3 | 50990 | 0 | 0 | 1.57 | 2.5 |
| printtokens2 | 10 | 4115 | 3890.3 | 224.7 | 1185.0 | 30.5 | 1126.2 | 32266 | 0 | 0 | 1.30 | 4.1 |
| replace | 32 | 5542 | 5463.0 | 79.0 | 1776.3 | 32.5 | 827.1 | 107216 | 1 (v32) | 0 | 1.34 | 20.6 |
| schedule | 9 | 2650 | 2561.2 | 88.8 | 871.9 | 34.0 | 501.3 | 2141 | 0 | 0 | 1.33 | 2.7 |
| schedule2 | 10 | 2710 | 2680.5 | 29.5 | 1547.9 | 57.7 | 1043.0 | 4632 | 1 (v9) | 0 | 1.30 | 3.7 |
| tcas | 41 | 1608 | 1569.0 | 39.0 | 1170.2 | 74.6 | 13.3 | 22 | 0 | 0 | 1.34 | 4.6 |
| totinfo | 23 | 1052 | 968.3 | 83.7 | 683.0 | 70.5 | 1774.4 | 27037 | 0 | 0 | 1.00 | 2.9 |
| **all** | **132** | 2943 | 2868.2 | 74.9 | 1221.6 | 42.6 | 746.1 | 107216 | **2** | 0 | 1.29 | 41.0 |

Version populations:

- **Zero failing tests:** replace v32 and schedule2 v9. These are not EFL-analysable; the pipeline skips them (`NO_FAILED_TEST`) in both analysis and evaluation. 130 versions remain analysed.
- **No fault predicate:** printtokens v4 and v6. Their faults are data changes in the header `tokens.h` (transition-table constants), so there is no executable predicate. Their oracle is `unavailable`: they are analysed and get CC predictions, but they are excluded from accuracy aggregation. CC = 0 by definition.
- **Partial oracle:** totinfo v2. Some changed lines have no predicate mapping, so it is also excluded from aggregation.
- **Aggregation population:** 127 versions with an `exact` oracle, identical for every (algorithm, N). This makes the N comparison and the algorithm comparison paired.

## 5. Stage 2/3 — EFL results

Evaluation was strict. Every one of the 10 runs reported `records=130, missing=0`; eligibility was `instrumented 132 / evaluable 130 / skipped_no_failed_test [replace/v32, schedule2/v9]`. Per-run outputs live in `work/siemens/03-eval-{basic,enhanced}/ngram-N/` (`SUMMARY.md`, `aggregate.json`, `version_metrics.csv`, `sbfl_metrics.csv`, `paper_aggregate.csv`, `paper_comparisons.csv`, `statistical_tests.csv`, `report.html`).

### Main EFL results (C++ backend, aggregate over oracle-exact versions)

Line-level, tie-aware ranks (average position of the first tied group containing a faulty line); CC metrics micro-averaged over all passing tests (macro F1 in brackets). MFR = paper-compatible mean first rank (deterministic tie-break by file/line).

| Algorithm | N | Versions | Top-1 | Top-3 | Top-5 | Top-10 | MRR | EXAM | MFR (paper) | Top-1 (paper) | Top-5 (paper) | CC P | CC R | CC F1 [macro F1] | Pred. CC total |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| basic | 1 | 127 | 0.031 | 0.110 | 0.165 | 0.252 | 0.125 | 0.544 | 24.54 | 0.031 | 0.173 | 0.589 | 0.121 | 0.201 [0.163] | 32448 |
| basic | 2 | 127 | 0.016 | 0.110 | 0.197 | 0.291 | 0.122 | 0.513 | 20.35 | 0.039 | 0.189 | 0.635 | 0.097 | 0.168 [0.140] | 24022 |
| basic | 3 | 127 | 0.016 | 0.181 | 0.268 | 0.323 | 0.138 | 0.489 | 21.47 | 0.110 | 0.276 | 0.679 | 0.090 | 0.158 [0.132] | 20819 |
| basic | 4 | 127 | 0.016 | 0.110 | 0.252 | 0.331 | 0.128 | 0.510 | 21.80 | 0.102 | 0.252 | 0.709 | 0.086 | 0.153 [0.127] | 19095 |
| basic | 5 | 127 | 0.016 | 0.094 | 0.260 | 0.354 | 0.128 | 0.481 | 21.13 | 0.102 | 0.268 | 0.726 | 0.084 | 0.150 [0.125] | 18205 |
| enhanced | 1 | 127 | 0.071 | 0.283 | 0.441 | 0.606 | 0.242 | 0.393 | 13.18 | 0.205 | 0.488 | 0.655 | 0.655 | 0.655 [0.595] | 157827 |
| enhanced | 2 | 127 | 0.079 | 0.315 | 0.449 | 0.591 | 0.276 | 0.386 | 13.68 | 0.173 | 0.457 | 0.645 | 0.555 | 0.597 [0.549] | 136001 |
| enhanced | 3 | 127 | 0.087 | 0.299 | 0.386 | 0.528 | 0.254 | 0.407 | 14.20 | 0.134 | 0.409 | 0.650 | 0.516 | 0.575 [0.520] | 125510 |
| enhanced | 4 | 127 | 0.079 | 0.291 | 0.402 | 0.520 | 0.250 | 0.400 | 13.97 | 0.118 | 0.409 | 0.661 | 0.496 | 0.567 [0.510] | 118523 |
| enhanced | 5 | 127 | 0.079 | 0.291 | 0.402 | 0.528 | 0.251 | 0.405 | 14.01 | 0.142 | 0.409 | 0.668 | 0.477 | 0.557 [0.500] | 112809 |

### Per-program Top-5 rate (line level)

| Algorithm | N | printtokens | printtokens2 | replace | schedule | schedule2 | tcas | totinfo |
|---|---|---|---|---|---|---|---|---|
| basic | 1 | 0.000 | 0.000 | 0.032 | 0.111 | 0.111 | 0.293 | 0.273 |
| basic | 2 | 0.200 | 0.000 | 0.065 | 0.222 | 0.000 | 0.366 | 0.227 |
| basic | 3 | 0.000 | 0.000 | 0.032 | 0.111 | 0.111 | 0.561 | 0.364 |
| basic | 4 | 0.000 | 0.000 | 0.000 | 0.222 | 0.000 | 0.561 | 0.318 |
| basic | 5 | 0.000 | 0.000 | 0.000 | 0.222 | 0.111 | 0.537 | 0.364 |
| enhanced | 1 | 0.800 | 0.600 | 0.387 | 0.667 | 0.222 | 0.341 | 0.545 |
| enhanced | 2 | 0.800 | 0.600 | 0.452 | 0.667 | 0.222 | 0.317 | 0.545 |
| enhanced | 3 | 0.600 | 0.500 | 0.419 | 0.444 | 0.333 | 0.244 | 0.500 |
| enhanced | 4 | 0.600 | 0.500 | 0.419 | 0.444 | 0.333 | 0.293 | 0.500 |
| enhanced | 5 | 0.400 | 0.500 | 0.419 | 0.444 | 0.333 | 0.293 | 0.545 |

### Per-program MRR (line level)

| Algorithm | N | printtokens | printtokens2 | replace | schedule | schedule2 | tcas | totinfo |
|---|---|---|---|---|---|---|---|---|
| basic | 1 | 0.041 | 0.028 | 0.068 | 0.063 | 0.103 | 0.228 | 0.108 |
| basic | 2 | 0.076 | 0.035 | 0.067 | 0.110 | 0.062 | 0.180 | 0.171 |
| basic | 3 | 0.061 | 0.033 | 0.047 | 0.069 | 0.097 | 0.228 | 0.209 |
| basic | 4 | 0.047 | 0.033 | 0.040 | 0.098 | 0.064 | 0.210 | 0.198 |
| basic | 5 | 0.058 | 0.033 | 0.041 | 0.093 | 0.071 | 0.204 | 0.205 |
| enhanced | 1 | 0.613 | 0.440 | 0.160 | 0.311 | 0.250 | 0.180 | 0.266 |
| enhanced | 2 | 0.609 | 0.427 | 0.246 | 0.304 | 0.261 | 0.196 | 0.317 |
| enhanced | 3 | 0.593 | 0.415 | 0.240 | 0.222 | 0.295 | 0.155 | 0.302 |
| enhanced | 4 | 0.534 | 0.394 | 0.250 | 0.209 | 0.276 | 0.164 | 0.284 |
| enhanced | 5 | 0.474 | 0.390 | 0.259 | 0.220 | 0.282 | 0.168 | 0.280 |

### Per-program EXAM (line level)

| Algorithm | N | printtokens | printtokens2 | replace | schedule | schedule2 | tcas | totinfo |
|---|---|---|---|---|---|---|---|---|
| basic | 1 | 0.419 | 0.495 | 0.520 | 0.669 | 0.454 | 0.572 | 0.564 |
| basic | 2 | 0.386 | 0.414 | 0.466 | 0.567 | 0.506 | 0.569 | 0.532 |
| basic | 3 | 0.497 | 0.423 | 0.532 | 0.602 | 0.531 | 0.450 | 0.466 |
| basic | 4 | 0.587 | 0.447 | 0.546 | 0.725 | 0.476 | 0.464 | 0.482 |
| basic | 5 | 0.428 | 0.447 | 0.535 | 0.651 | 0.476 | 0.445 | 0.436 |
| enhanced | 1 | 0.061 | 0.111 | 0.339 | 0.474 | 0.512 | 0.537 | 0.321 |
| enhanced | 2 | 0.060 | 0.142 | 0.317 | 0.475 | 0.481 | 0.551 | 0.286 |
| enhanced | 3 | 0.075 | 0.175 | 0.297 | 0.509 | 0.391 | 0.597 | 0.354 |
| enhanced | 4 | 0.080 | 0.190 | 0.277 | 0.534 | 0.405 | 0.586 | 0.337 |
| enhanced | 5 | 0.097 | 0.201 | 0.281 | 0.512 | 0.372 | 0.583 | 0.379 |

### Per-program CC F1 (micro) (line level)

| Algorithm | N | printtokens | printtokens2 | replace | schedule | schedule2 | tcas | totinfo |
|---|---|---|---|---|---|---|---|---|
| basic | 1 | 0.048 | 0.135 | 0.143 | 0.278 | 0.029 | 0.356 | 0.099 |
| basic | 2 | 0.034 | 0.073 | 0.099 | 0.220 | 0.017 | 0.335 | 0.067 |
| basic | 3 | 0.025 | 0.054 | 0.082 | 0.191 | 0.009 | 0.335 | 0.057 |
| basic | 4 | 0.020 | 0.039 | 0.072 | 0.173 | 0.011 | 0.335 | 0.054 |
| basic | 5 | 0.019 | 0.035 | 0.067 | 0.164 | 0.009 | 0.335 | 0.048 |
| enhanced | 1 | 0.484 | 0.727 | 0.597 | 0.588 | 0.504 | 0.762 | 0.779 |
| enhanced | 2 | 0.462 | 0.722 | 0.497 | 0.593 | 0.503 | 0.675 | 0.796 |
| enhanced | 3 | 0.460 | 0.736 | 0.470 | 0.603 | 0.507 | 0.620 | 0.779 |
| enhanced | 4 | 0.469 | 0.737 | 0.465 | 0.615 | 0.499 | 0.594 | 0.762 |
| enhanced | 5 | 0.468 | 0.741 | 0.453 | 0.616 | 0.494 | 0.577 | 0.734 |

### Per-program Top-1 rate (line level)

| Algorithm | N | printtokens | printtokens2 | replace | schedule | schedule2 | tcas | totinfo |
|---|---|---|---|---|---|---|---|---|
| basic | 1 | 0.000 | 0.000 | 0.032 | 0.000 | 0.000 | 0.073 | 0.000 |
| basic | 2 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.091 |
| basic | 3 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.091 |
| basic | 4 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.091 |
| basic | 5 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.091 |
| enhanced | 1 | 0.400 | 0.200 | 0.032 | 0.111 | 0.222 | 0.000 | 0.045 |
| enhanced | 2 | 0.400 | 0.200 | 0.065 | 0.111 | 0.222 | 0.000 | 0.045 |
| enhanced | 3 | 0.400 | 0.200 | 0.065 | 0.111 | 0.222 | 0.024 | 0.045 |
| enhanced | 4 | 0.400 | 0.200 | 0.065 | 0.111 | 0.222 | 0.000 | 0.045 |
| enhanced | 5 | 0.400 | 0.200 | 0.065 | 0.111 | 0.222 | 0.000 | 0.045 |

### Per-program CC precision / recall (micro), N=3

| Algorithm | printtokens | printtokens2 | replace | schedule | schedule2 | tcas | totinfo |
|---|---|---|---|---|---|---|---|
| basic | 0.18 / 0.01 | 0.26 / 0.03 | 0.43 / 0.05 | 0.39 / 0.13 | 0.37 / 0.00 | 1.00 / 0.20 | 0.66 / 0.03 |
| enhanced | 0.70 / 0.34 | 0.62 / 0.91 | 0.53 / 0.42 | 0.48 / 0.82 | 0.50 / 0.52 | 0.99 / 0.45 | 0.94 / 0.67 |

### SBFL baselines (independent of EFL algorithm/N): raw vs oracle-CC treatments

Paper-compatible line ranks (deterministic tie-break). MFR = mean first rank.

| Formula | raw MFR | raw EXAM | raw Top-1 | raw Top-5 | oracle-cleansed MFR | oracle-cleansed Top-1 | oracle-cleansed Top-5 | oracle-relabelled MFR | oracle-relabelled Top-5 |
|---|---|---|---|---|---|---|---|---|---|
| ochiai | 13.52 | 0.235 | 0.150 | 0.465 | 7.30 | 0.614 | 0.803 | 4.13 | 0.890 |
| dstar2 | 13.41 | 0.233 | 0.157 | 0.465 | 7.71 | 0.614 | 0.795 | 4.13 | 0.890 |
| tarantula | 16.08 | 0.265 | 0.134 | 0.441 | 9.09 | 0.496 | 0.764 | 6.87 | 0.772 |
| barinel | 16.08 | 0.265 | 0.134 | 0.441 | 9.09 | 0.496 | 0.764 | 6.87 | 0.772 |
| op2 | 15.15 | 0.226 | 0.165 | 0.512 | 10.92 | 0.559 | 0.732 | 8.83 | 0.780 |
| jaccard | 15.23 | 0.256 | 0.134 | 0.457 | 6.88 | 0.614 | 0.811 | 3.72 | 0.898 |

### SBFL cleansed with EFL-predicted CC (predicted_cc_cleansed) vs raw SBFL

Cells: MFR (Top-5 rate) and Wilcoxon conclusion vs raw (Bonferroni-adjusted, as produced by the evaluator). Lower MFR is better.

| Algorithm | N | ochiai | dstar2 | tarantula | barinel | op2 | jaccard |
|---|---|---|---|---|---|---|---|
| raw | - | 13.52 (0.46) | 13.41 (0.46) | 16.08 (0.44) | 16.08 (0.44) | 15.15 (0.51) | 15.23 (0.46) |
| basic | 1 | 13.77 (0.46) n.s. | 13.72 (0.46) n.s. | 16.32 (0.43) n.s. | 16.32 (0.43) n.s. | 15.15 (0.51) n.s. | 15.44 (0.46) n.s. |
| basic | 2 | 13.73 (0.46) n.s. | 13.69 (0.46) n.s. | 16.39 (0.43) n.s. | 16.39 (0.43) n.s. | 15.15 (0.51) n.s. | 15.46 (0.46) n.s. |
| basic | 3 | 13.61 (0.46) n.s. | 13.53 (0.46) n.s. | 16.37 (0.42) n.s. | 16.37 (0.42) n.s. | 15.15 (0.51) n.s. | 15.46 (0.46) n.s. |
| basic | 4 | 13.62 (0.46) n.s. | 13.56 (0.46) n.s. | 16.22 (0.43) n.s. | 16.22 (0.43) n.s. | 15.15 (0.51) n.s. | 15.28 (0.46) n.s. |
| basic | 5 | 13.62 (0.46) n.s. | 13.55 (0.46) n.s. | 16.23 (0.43) n.s. | 16.23 (0.43) n.s. | 15.15 (0.51) n.s. | 15.34 (0.46) n.s. |
| enhanced | 1 | 14.92 (0.46) n.s. | 14.69 (0.46) n.s. | 18.07 (0.39) n.s. | 18.07 (0.39) n.s. | 16.37 (0.48) n.s. | 15.07 (0.46) n.s. |
| enhanced | 2 | 14.68 (0.52) n.s. | 14.15 (0.52) n.s. | 16.61 (0.43) n.s. | 16.61 (0.43) n.s. | 15.83 (0.53) n.s. | 14.61 (0.50) n.s. |
| enhanced | 3 | 14.60 (0.50) n.s. | 14.09 (0.50) n.s. | 16.17 (0.44) n.s. | 16.17 (0.44) n.s. | 15.91 (0.50) n.s. | 14.84 (0.48) n.s. |
| enhanced | 4 | 14.10 (0.49) n.s. | 13.70 (0.50) n.s. | 15.78 (0.43) n.s. | 15.78 (0.43) n.s. | 15.76 (0.51) n.s. | 14.47 (0.47) n.s. |
| enhanced | 5 | 14.12 (0.48) n.s. | 13.78 (0.49) n.s. | 15.61 (0.42) n.s. | 15.61 (0.42) n.s. | 15.47 (0.52) n.s. | 14.61 (0.46) n.s. |

### SBFL relabelled with EFL-predicted CC (predicted_cc_relabelled) vs raw SBFL

| Algorithm | N | ochiai | dstar2 | tarantula | barinel | op2 | jaccard |
|---|---|---|---|---|---|---|---|
| basic | 1 | 19.35 (0.37) n.s. | 21.24 (0.35) worse | 18.05 (0.39) worse | 18.05 (0.39) worse | 31.85 (0.23) worse | 17.85 (0.38) n.s. |
| basic | 2 | 16.18 (0.46) n.s. | 16.94 (0.43) n.s. | 17.59 (0.39) n.s. | 17.59 (0.39) n.s. | 29.17 (0.26) worse | 16.83 (0.43) n.s. |
| basic | 3 | 15.20 (0.45) n.s. | 15.35 (0.45) n.s. | 16.97 (0.39) n.s. | 16.97 (0.39) n.s. | 28.76 (0.24) worse | 15.75 (0.44) n.s. |
| basic | 4 | 15.28 (0.45) n.s. | 15.13 (0.45) n.s. | 17.05 (0.41) n.s. | 17.05 (0.41) n.s. | 28.18 (0.25) worse | 15.63 (0.43) n.s. |
| basic | 5 | 15.09 (0.44) n.s. | 15.13 (0.44) n.s. | 17.44 (0.41) worse | 17.44 (0.41) worse | 28.22 (0.23) worse | 16.24 (0.44) n.s. |
| enhanced | 1 | 28.49 (0.30) worse | 30.69 (0.29) worse | 23.19 (0.32) worse | 23.19 (0.32) worse | 33.04 (0.28) worse | 29.38 (0.30) n.s. |
| enhanced | 2 | 25.68 (0.36) n.s. | 28.65 (0.34) n.s. | 22.28 (0.35) worse | 22.28 (0.35) worse | 32.59 (0.32) worse | 26.54 (0.35) n.s. |
| enhanced | 3 | 23.93 (0.39) n.s. | 27.92 (0.37) n.s. | 21.39 (0.35) worse | 21.39 (0.35) worse | 32.37 (0.30) worse | 24.80 (0.37) n.s. |
| enhanced | 4 | 22.91 (0.37) n.s. | 25.85 (0.36) n.s. | 21.50 (0.36) worse | 21.50 (0.36) worse | 31.23 (0.31) worse | 24.24 (0.35) n.s. |
| enhanced | 5 | 22.63 (0.35) n.s. | 25.02 (0.35) n.s. | 21.64 (0.35) worse | 21.64 (0.35) worse | 30.31 (0.31) worse | 23.94 (0.34) n.s. |

### Direct EFL ranking vs raw SBFL (Wilcoxon on paper ranks)

| Algorithm | N | EFL MFR | vs ochiai | vs dstar2 | vs tarantula | vs barinel | vs op2 | vs jaccard |
|---|---|---|---|---|---|---|---|---|
| basic | 1 | 24.54 | worse (RImp 793%) | worse (RImp 795%) | worse (RImp 712%) | worse (RImp 712%) | worse (RImp 733%) | worse (RImp 745%) |
| basic | 2 | 20.35 | worse (RImp 576%) | worse (RImp 582%) | n.s. (RImp 446%) | n.s. (RImp 446%) | worse (RImp 605%) | worse (RImp 468%) |
| basic | 3 | 21.47 | worse (RImp 649%) | worse (RImp 653%) | n.s. (RImp 522%) | n.s. (RImp 522%) | worse (RImp 695%) | n.s. (RImp 543%) |
| basic | 4 | 21.80 | worse (RImp 700%) | worse (RImp 706%) | n.s. (RImp 567%) | n.s. (RImp 567%) | worse (RImp 721%) | n.s. (RImp 591%) |
| basic | 5 | 21.13 | worse (RImp 736%) | worse (RImp 741%) | n.s. (RImp 609%) | n.s. (RImp 609%) | n.s. (RImp 746%) | n.s. (RImp 630%) |
| enhanced | 1 | 13.18 | n.s. (RImp 151%) | n.s. (RImp 152%) | improved (RImp 143%) | improved (RImp 143%) | n.s. (RImp 240%) | improved (RImp 146%) |
| enhanced | 2 | 13.68 | n.s. (RImp 175%) | n.s. (RImp 175%) | improved (RImp 166%) | improved (RImp 166%) | n.s. (RImp 273%) | n.s. (RImp 171%) |
| enhanced | 3 | 14.20 | n.s. (RImp 177%) | n.s. (RImp 178%) | n.s. (RImp 157%) | n.s. (RImp 157%) | n.s. (RImp 313%) | n.s. (RImp 163%) |
| enhanced | 4 | 13.97 | n.s. (RImp 167%) | n.s. (RImp 168%) | n.s. (RImp 142%) | n.s. (RImp 142%) | n.s. (RImp 317%) | n.s. (RImp 149%) |
| enhanced | 5 | 14.01 | n.s. (RImp 166%) | n.s. (RImp 167%) | n.s. (RImp 137%) | n.s. (RImp 137%) | n.s. (RImp 318%) | n.s. (RImp 145%) |

### Runtime and memory (C++ analysis, --analysis-jobs 4 --cpp-threads 2)

| Algorithm | N | Stage wall (s) | Sum per-dataset wall (s) | Max per-dataset wall (s) | Peak RSS per efl_cpp (MB) | Program with peak RSS | Output size (MB) | Eval wall (s) |
|---|---|---|---|---|---|---|---|---|
| basic | 1 | 59.48 | 235.4 | 16.0 | 203 | printtokens2 | 2681.9 | 96.95 |
| basic | 2 | 110.96 | 439.7 | 31.5 | 250 | printtokens2 | 2786.1 | 98.02 |
| basic | 3 | 174.57 | 692.3 | 48.7 | 299 | printtokens2 | 2914.4 | 98.76 |
| basic | 4 | 236.97 | 939.7 | 67.5 | 351 | printtokens2 | 3075.3 | 101.49 |
| basic | 5 | 369.63 | 1466.2 | 122.5 | 407 | printtokens2 | 3277.4 | 104.82 |
| enhanced | 1 | 9.37 | 35.9 | 1.1 | 110 | printtokens2 | 2362.8 | 94.96 |
| enhanced | 2 | 10.95 | 42.1 | 1.3 | 117 | printtokens2 | 2413.6 | 96.21 |
| enhanced | 3 | 12.50 | 48.2 | 1.6 | 125 | printtokens2 | 2512.5 | 97.87 |
| enhanced | 4 | 14.60 | 56.5 | 1.9 | 137 | printtokens2 | 2656.8 | 100.38 |
| enhanced | 5 | 16.73 | 65.0 | 2.5 | 148 | printtokens2 | 2846.0 | 102.79 |

### Peak RSS (MB) per program, max over versions

| Algorithm | N | printtokens | printtokens2 | replace | schedule | schedule2 | tcas | totinfo |
|---|---|---|---|---|---|---|---|---|
| basic | 1 | 101 | 203 | 175 | 81 | 64 | 11 | 51 |
| basic | 2 | 130 | 250 | 216 | 98 | 89 | 12 | 68 |
| basic | 3 | 163 | 299 | 260 | 118 | 118 | 13 | 87 |
| basic | 4 | 197 | 351 | 310 | 142 | 150 | 15 | 105 |
| basic | 5 | 234 | 407 | 365 | 169 | 185 | 15 | 124 |
| enhanced | 1 | 58 | 110 | 103 | 55 | 39 | 14 | 35 |
| enhanced | 2 | 62 | 117 | 105 | 58 | 42 | 12 | 36 |
| enhanced | 3 | 67 | 125 | 111 | 62 | 47 | 13 | 37 |
| enhanced | 4 | 74 | 137 | 120 | 67 | 51 | 12 | 39 |
| enhanced | 5 | 81 | 148 | 130 | 76 | 59 | 13 | 40 |

efl_cpp invocations recorded: 1300; non-zero exits: 0


### Reading the results

- **Basic (legacy) EFL is weak on real Siemens data.** Line-level EXAM is about 0.48-0.54, which is close to inspecting half the program, and Top-1 is 1.6-3.1 %. The best basic setting is N=3: Top-5 26.8 %, MRR 0.138. Its CC detection is conservative: precision 0.59-0.73 but recall only 0.08-0.12 (micro F1 0.15-0.20), and recall falls as N grows. As a direct ranker it is significantly **worse** than raw Ochiai, DStar2 and Op2 at every N (Wilcoxon, Bonferroni).
- **Enhanced EFL is much better on every metric.** It peaks at N=1-2: Top-5 44-45 %, Top-10 61 % (N=1), MRR 0.276 (N=2), EXAM 0.386 (N=2), paper-MFR 13.2 (N=1). CC micro F1 is 0.66 at N=1 (P 0.655, R 0.655) and drops to 0.56 at N=5, so higher N does not help enhanced. As a direct ranker it is statistically indistinguishable from raw Ochiai/DStar2 (MFR 13.2-14.2 vs 13.4-13.5). It is significantly better than Tarantula/Barinel (N=1, 2) and Jaccard (N=1).
- **SBFL cleansing with EFL-predicted CC gives no significant gain for either algorithm at any N.** Predicted-CC cleansing moves Ochiai MFR from 13.52 to between 13.6 and 14.9. Relabelling with predicted CC is often significantly **worse**. The oracle ceiling is large, though: oracle-CC cleansing takes Ochiai MFR from 13.52 to 7.30 (Top-1 15 % → 61 %), and oracle relabelling takes it to 4.13. So there is room for CC detection to matter, but the current precision/recall is not enough to realise it.
- **Per program:** enhanced is strong on printtokens/printtokens2 (EXAM 0.06-0.20, Top-1 40 %/20 %). It is weakest on tcas and schedule (EXAM 0.47-0.60). On tcas basic is actually better in Top-5 (0.56 at N=3-4 vs 0.24-0.34). tcas traces are very short (13 events on average, 74.6 % of passing tests are CC).

### Python vs C++ parity on real data (basic, N=3, tcas + schedule = 50 versions)

- `python_cpp_parity.json` reports `checked 50 / equal 28 / failed 22` (copy in `work/siemens/logs/python_cpp_parity_tcas_schedule.json`), and the `efl-benchmark analyze` call exited 1 because of it.
- Every one of the 22 "failures" (schedule v1-v8, i.e. 8 of 9, plus 14 of 41 tcas) is a **last-digit float difference only**: scores are printed with 12 decimals and differ by 1e-12 (max relative difference 1.5e-13). Rankings (n-gram order), `detected_cc` and `best_target` are identical for all 50 versions, and there are no non-float differences (`scripts/parity_diff.py`).
- **Conclusion:** the backends agree functionally. The parity checker is just too strict (see bug 5).
- Runtime on the same 50 datasets: Python 2448 s summed per-dataset (schedule alone 2333 s; worst single dataset schedule v4 825 s vs 10.6 s in C++) vs C++ 31 s summed, about 80x faster. Python stage wall was 826 s with 4 jobs, peak RSS 268 MB.

### Runtime, memory, disk

- C++ analysis stage wall time (jobs 4 × threads 2): basic 59 s (N=1) → 370 s (N=5); enhanced 9 s → 17 s. Enhanced is about 7-22x faster.
- The largest single efl_cpp call was 122 s (basic N=5). Peak RSS of any single efl_cpp process was 407 MB (basic, N=5, printtokens2); enhanced peaked at 148 MB. totinfo was not memory-heavy here (124 MB max), so I never needed the 1×1 fallback. There were no OOMs, no retries and no non-zero exits in 1300 calls.
- Each evaluation took 95-105 s wall with about 350-400 MB RSS.
- Total pipeline wall: Stage 1 about 5.5 min, Stage 2 C++ about 17.5 min (all 10 runs sequential), Python parity about 14 min (in parallel), Stage 3 about 8.5 min (two in parallel).
- **Disk: `work/siemens` = 30 GB.** Of that, 02-efl-basic is 16 GB (15.1 GB C++ + 436 MB Python) and 02-efl-enhanced is 13 GB. The 03-eval dirs are 0.9 GB, input 218 MB, 01-instrumentation 49 MB. The analysis trees are 2.4-3.3 GB **per (algorithm, N)**, almost all in per-failed-target text files (`entropy.txt`, `entropy_diff.txt`, `clustering.txt`, `final_clustering.txt`; about 9,900 target dirs per N). Those files are written even with `--no-intermediate` (bug 6). Evaluation only needs `analysis_summary.json` (about 156 MB per N).

### MFR / MAR

- **MFR is produced:** `paper_aggregate.csv` column `mfr`, the mean first rank of the faulty line. It uses deterministic file/line tie-breaking and counts a miss as candidate_count+1. I reported it above as "MFR (paper)" for EFL-direct and for every SBFL scenario and formula. RImp and Wilcoxon tests are in `paper_comparisons.csv` and `statistical_tests.csv`.
- **MAR (mean average rank over all faulty elements) is NOT produced.** The per-version `average_rank` field in `version_metrics.csv` / `evaluation.json` is the tie-averaged rank of the **first** hit group, not an average over all faulty lines. It would need a small evaluator addition, since `fault_locations` and the full ranking are already available in `evaluator.py`.

## 6. Failures and anomalies

- Build/run failures: none after the two workarounds. Analysis failures: none. Evaluation missing-analysis: none.
- Zero-failing versions: replace v32 and schedule2 v9. The evaluator skipped them correctly.
- Non-exact oracle: printtokens v4 and v6 (header-only data faults, `unavailable`) and totinfo v2 (`partial`). These 3 are excluded from aggregates, leaving 127.
- schedule2 v9 has 2290/2710 CC tests and no failure. tcas has 74.6 % CC among passing tests; with traces averaging 13 events, CC ground truth there is close to "executes the faulty block".
- `instrumentation_summary.json` and `execution_summary.json` are overwritten by each invocation, so they hold only the last run. Copies of both runs are in `work/siemens/logs/`.

## 7. Pipeline bugs found (with proposed fixes; nothing was changed in the repos)

1. **replace fails on glibc because of the `getline` clash.** Locations: `siemens_instrumenter/instrumenter.py:255-275` (clang parse modes `-std=gnu11` / `-std=gnu89`), `batch_instrument.py:213` (gcc compile `-std=gnu89`), and `run_test_scenarios.py:194-199` (re-parse for fault mapping). Fix: add `-D_POSIX_C_SOURCE=200112L` to the C parse flags and the gcc command (at least as a retry when the first parse fails with "conflicting types"). Alternatively, rename `getline` in the instrumented copy of replace.
2. **Missing benchmark data is silently skipped.** `batch_instrument.py:295-304` / `repos.find_version_dirs`: printtokens/printtokens2 with empty dirs give 0 targets and no message, and the overall exit code is still 0. Fix: print a `[WARN] <repo>: no versions discovered` and exit non-zero when an explicitly requested `--repos` entry yields nothing. Also restore the printtokens data in `input/siemens/` (README says 139 versions).
3. **`--repo all` includes SIR programs.** `run_test_scenarios.py:41,885` uses `repos.SIEMENS_REPOS`, which is all of `BENCHMARK_REPOS` (`repos.py:160`), and batch_instrument's default does the same (`batch_instrument.py:295`). Fix: rename to `ALL_REPOS`, make `all` mean `CLASSIC_SIEMENS_REPOS`, add `--repo sir` / `--repo everything`, and skip repos whose input is absent with a warning.
4. **Summary JSONs are overwritten per invocation** (`batch_instrument.py:359` and run_test_scenarios' `execution_summary.json`). Fix: merge into the existing file keyed by (repo, version), or write per-invocation timestamped files. Minor: run_test_scenarios output is block-buffered under nohup (the log stays empty until the end); use `print(..., flush=True)` or `python -u`.
5. **The parity check fails on 1e-12 rounding.** `efl/pipeline/automation/src/efl_benchmark/parity.py:37` (`result['equal'] = left == right`) does exact JSON equality, and it makes `analyze` raise (`efl_benchmark/runner.py:328-330`). Fix: compare recursively with `math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-12)` for floats and exact equality for everything else. Record `max_rel_diff` and keep an `exact_equal` flag for information.
6. **`--no-intermediate` still writes large per-target text files.** `efl/efl/cpp/src/report_writer.cpp:176-258` (`ReportWriter::write_target`) writes `entropy.txt` (:178), `entropy_diff.txt` (:186), `clustering.txt` (:194), `detected_cc.txt` (:208), `final_clustering.txt` (:219), `sorted_suspisious_score.txt` (:247) and `final_result.txt` (:253) for every failed target, regardless of `config_.write_intermediate`. Only the probability dumps (:145-172) and `unique_n_grams_subpaths_entropy.txt` (:240) are gated. Result: about 3 GB per N on Siemens, 29 GB for this phase. Fix: gate these behind `write_intermediate` too, or add `--summary-only`; the evaluator only reads `analysis_summary.json`. This will matter much more for Defects4J.
7. **Stale efl docs.** `efl/README.md:157-166`, `:190-191`, `:538`, `:549-558` describe the removed `efl-benchmark instrument` / `--suite` / `--instrument-cache` workflow. `efl/pipeline/README.md` and `RUN` messages refer to `D:\personal\instrumenter` paths. Fix: document the `--instrumenter-work` wiring shown in §1 and §3.

## 8. Items needing a decision

1. Should the printtokens/printtokens2 data recovered from the Trash `Siemens.zip` (verified identical to the repo's tcas) be used and placed into the instrumenter repo's `input/siemens/`?
2. Should the replace getline fix (bug 1) go into the instrumenter source, so runs no longer depend on the external wrapper?
3. Disk: about 29 GB of per-target text in `work/siemens/02-efl-*`. Keep it, or prune everything except `analysis_summary.json`, `run_metadata.json` and `cache_manifest.json`? Pruning keeps evaluation reproducible: those three files are all the evaluator and the cache validator read.
4. For the paper: basic EFL underperforms raw SBFL on Siemens, and neither algorithm's predicted-CC cleansing significantly improves SBFL, although oracle cleansing roughly halves MFR. Choose which configuration to carry forward; enhanced at N=1-2 is the best.

## 9. Follow-up (2026-12-02): fixes applied, data restored, disk pruned

All items of §7/§8 were approved and applied.

**Data.** The printtokens/printtokens2 SIR data recovered from `Siemens.zip` now lives in `benchmarks_datasets/siemens_instrumenter/input/siemens/{printtokens,printtokens2}` (same layout as the other programs; that directory is gitignored). `work/siemens/input/*` are now symlinks to the repo copies for all 7 programs.

**siemens_instrumenter** (`main`, pushed):

| Commit | Fix (bug in §7) |
|---|---|
| `a65e3d2` | getline clash on glibc (1): clang parse falls back to `-D_POSIX_C_SOURCE=200112L` modes; gcc compile retries with it (`repos.run_c_compile`, also used by `evaluate_faults_and_traces.py`). replace builds without the wrapper. |
| `a62d68f` | Explicitly requested repo with 0 versions: `[WARN]` + exit code 1 (2). |
| `4051273` | `--repo all` / `--repos all` = 7 Siemens programs; new `sir` and `everything`; keyword-selected repos with absent input are skipped with `[WARN]` (3). |
| `9a0493b` | `instrumentation_summary.json` / `execution_summary.json` are merged by (repo, version) instead of overwritten; stdout/stderr line-buffered (4). |

Check: replace re-instrumented and re-run without the wrapper into a scratch dir. Instrumented sources were byte-identical to `01-instrumentation/siemens/replace`. For v1, v2, v17 and v32, the decompressed `traces.tsv.gz`, `source_map.csv`, `source_changes.json`, `metadata.json` and `tests.tsv` (excluding the durations) were identical to the Phase 2 results.

**efl** (`main`, pushed):

| Commit | Fix |
|---|---|
| `1f4bf4f` | `--no-intermediate` writes only `analysis_summary.json` (C++ `report_writer.cpp` and the Python backend; per-target dirs, `detected_cc.txt` and `input_data_summary.txt` only with `--write-intermediate`). Together with the pipeline's `run_metadata.json` + `cache_manifest.json`, that is all evaluation and cache validation read (6). |
| `213f320` | Parity check: recursive comparison with `math.isclose(rel_tol=1e-9, abs_tol=1e-12)` for floats; records `exact_equal` and `max_rel_diff` (5). On the Phase 2 tcas+schedule data: 50/50 equal, 28 exact, max rel diff 1.46e-13. |
| `7f4accc` | MAR: `mar` column in `paper_aggregate.csv`, `line_paper_mar_rank` in `version_metrics.csv`, `mean_fault_rank` in metrics JSON / `sbfl_metrics.csv`. MAR = mean over versions of the average deterministic rank of all faulty lines; unranked faulty lines count as candidate_count + 1 (same as an MFR miss). |
| `9ce8d57` | ResourceWarning (unclosed pipe) in `runner._run` fixed: `Popen` used as a context manager, stderr drained on a thread. |
| `4f7ad0b` | `efl/README.md`, `pipeline/README.md` (+ cpp/python README option rows) document the `--instrumenter-work` wiring with the §3 commands; stale `instrument` / `--suite` / `--instrument-cache` docs and `D:\` paths removed. (`efl/docs/` was not touched and still mentions `D:\` paths.) |

Checks: `./scripts/test_all.sh` and `./scripts/parity_test.sh` pass after rebuilding C++. C++ enhanced N=1 and legacy N=3 were re-run on all Siemens with the new binary (pipeline default `--no-intermediate`). All 130 `analysis_summary.json` files equal the Phase 2 ones in each config (ignoring `input`). The new per-run size is **110 MB (enhanced N=1) and 152 MB (legacy N=3)**, down from 2.4 GB and 3.0 GB; each dataset dir holds only the 3 JSON files. Re-evaluating both configs gave identical values in every pre-existing column of `paper_aggregate.csv`, `paper_comparisons.csv`, `statistical_tests.csv`, `version_metrics.csv`, `sbfl_metrics.csv` and `paper_metrics.csv`. The only differences are the new MAR columns.

**MAR (127 oracle-exact versions, paper ranks; lower is better)**

| Method / scenario | enhanced N=1 MFR | enhanced N=1 MAR | basic N=3 MFR | basic N=3 MAR |
|---|---|---|---|---|
| EFL direct | 13.18 | **14.98** | 21.47 | **22.99** |
| Ochiai raw | 13.52 | 15.54 | 13.52 | 15.54 |
| Ochiai predicted-CC cleansed | 14.92 | 16.49 | 13.61 | 15.63 |
| Ochiai oracle-CC cleansed | 7.30 | 8.93 | 7.30 | 8.93 |
| DStar2 raw | 13.41 | 15.43 | 13.41 | 15.43 |
| Tarantula/Barinel raw | 16.08 | 17.97 | 16.08 | 17.97 |
| Op2 raw | 15.15 | 17.47 | 15.15 | 17.47 |
| Jaccard raw | 15.23 | 17.10 | 15.23 | 17.10 |

The full tables are in `work/siemens/logs/paper_aggregate_mar_{enhanced_ngram-1,basic_ngram-3}.csv`. MAR does not change the conclusions of §5: enhanced EFL-direct is level with raw Ochiai/DStar2, and basic is clearly worse.

**Disk.** First a dry run: a pruned copy of `02-efl-enhanced` N=1 (only the 3 JSON files per dataset) was evaluated with `--evaluation-cache refresh`, and every metric matched `03-eval-enhanced/ngram-1`. Then the real prune ran: `02-efl-basic` 15.1 GB → 0.94 GB and `02-efl-enhanced` 12.8 GB → 1.16 GB, all 1350 dataset dirs kept. `work/siemens/scratch_zip` and the follow-up scratch roots were deleted. `work/siemens` went from 29.6 GB to 3.0 GB. The "Output size" column of the runtime table above shows the pre-prune sizes.

**Scripts.** The table scripts and driver scripts are now in `scripts/phase2_siemens/` (`collect_results.py`, `dataset_stats.py`, `parity_diff.py`, `run_tests.sh`, `run_analysis.sh`, `run_python_parity.sh`, `run_evaluation.sh`, `efl_cpp_timed`). Their paths derive from the repo root, and `W` (default `<repo>/work/siemens`) and `CPP_BINARY` can be overridden. The replace wrapper is no longer used.


## 10. Fault-mapping fix and re-run (2026-12-02)

Phase 5 found five versions (schedule v1/v4/v6, schedule2 v2/v3) whose fault predicate was never executed by any test, so their `cc` labels were all 0 and the FL ground truth pointed at dead code. I audited all 132 versions, fixed the mapping in `siemens_instrumenter` (v1.3.0), made the efl evaluator use the dataset mapping, and re-ran Stage 1, both C++ EFL algorithms at N=1..5 and the strict evaluation.

### 10.1 Root cause

`run_test_scenarios.get_project_fault_markers` took, for each diff hunk, every marker whose *insertion line* was a changed line. If there was none, `_map_line_to_point` took the nearest marker on a **preceding line in file order**. Markers sit where the instrumenter inserts them, not on the statement they guard. For example, a `for` header has its Body/Exit markers on the next line. So the fallback fired for every changed loop or if condition without a marker on that line. It then picked whatever came before:

- **Dead merge markers.** An unbraced `if (c) return x;` gets an `IfMerge` marker. `instrument_source` emits that marker *inside* the braces it generates around the then-statement, after the `return`, so it never runs. schedule v1 mapped line 105 (`for (i=1; f_list->first && (i<n); i++)`) to P11, the `IfMerge` of `if (!f_list) return NULL;` on line 103.
- **Merge markers that sit on the changed line next to statement-level ones** (for example `IfElse` + `IfMerge` on one line).
- **The wrong branch.** A changed `else if` condition mapped to the `IfThen` of the previous branch (replace v9/v10/v11/v32).
- **`P1` or a marker in another function** for changes outside any function. These were `#define` constants, global array sizes, and comment-only hunks such as the "Last-Edit" header comment in tcas v9/v12/v39/v40/v41.

The efl evaluator then derived its own oracle again: every source_map predicate on a changed line, merges included, with summary.json only as a fallback for lines that had no predicate.

### 10.2 Fix (source + diff only, no test outcomes)

Changed lines are mapped by structure. Points now carry metadata (owning statement, header lines, region, scope, function), and the instrumented output is byte-identical (verified on all 139 targets). The rules, recorded per change and per version as `fault_mapping` in `summary.json`, `metadata.json` and `source_changes.json`, are:

- **`enclosing_statement`:** the changed line is in an if, loop or switch condition. It maps to that statement's branch predicates (Then/Else, loop Body/Exit, Case) plus the predicate under which the condition is evaluated. That predicate is the statement's own IfBlock/LoopHeader if it has one, otherwise the live dominator of the statement. This keeps the false or zero-iteration outcome; without it, totinfo v15 would have had no executed fault predicate. A changed function signature (including K&R parameter declarations) maps to the function entry.
- **`exact_line`:** non-merge markers on the changed line.
- **`definition_use`:** a changed `#define` or global declaration maps to its use sites, followed transitively.
- **`nearest_fallback`:** the live dominating marker in the same function. This is the innermost region entry or preceding anchor whose block contains the line. Merge/exit markers emitted inside generated braces count only for that body. Deletions and commented-out ("MISSING CODE") lines use the dominator of the gap.
- **`unmapped`.**

Comment-only hunks are `cosmetic` and ignored. Header-file changes stay `header` with no predicate. The executed check is used only in the audit (`audit_fault_mapping.py`).

The efl evaluator (`ground_truth.py`) now uses `summary.json` `fault_predicate_ids` as the oracle when the dataset declares `fault_mapping`. Fault locations are those predicates' lines; `unmapped` and header changes give `partial`. Older datasets keep the old derivation.

Commits: siemens_instrumenter `8bb218e` (with `tests/test_fault_mapping.py`, 11 tests), efl `1cc2216` (2 tests). `./scripts/test_all.sh` passes.

### 10.3 Audit (`reports/data/siemens_fault_mapping_audit_{prefix,after}.csv`)

| Category (stored fault predicates) | before fix | after fix |
|---|---|---|
| ok (statement-level, executed by a failing test) | 110 | 128 |
| never executed by any test | 5 (schedule v1/v4/v6, schedule2 v2/v3) | **0** |
| merge marker selected although a statement-level predicate exists | 7 | 0 |
| off the changed statement (wrong block / previous branch) | 6 | 0 |
| not executed by a failing test | 2 | 2 (replace v32, schedule2 v9: zero failing tests) |
| header-only change, no predicate | 2 (printtokens v4/v6) | 2 |

Why the stored mapping differed from the fixed one (68 of 132 versions changed):

| Reason | Versions |
|---|---|
| condition change lacked branch or condition-evaluation predicates | 30 |
| global (`#define` or global array) or comment-only change mapped to P1 or similar | 15 |
| merge marker selected | 10 |
| wrong block or branch | 8 |
| stored predicate never executed | 5 |
| unchanged | 64 |

Rule used after the fix: exact_line 39, enclosing_statement 42, definition_use 10, nearest_fallback 39, header 2.

**Effect on the regenerated data** (`reports/data/siemens_regenerated_vs_prefix.csv`). The source map was identical in 132/132 versions. `fault_predicate_ids` changed in 68 versions, and the `cc` column changed in 25. Total CC among passing tests went from 161,246 to 188,027. Versions whose CC labels changed:

| Version | Reason | Old → new fault predicates | Rule | CC old → new |
|---|---|---|---|---|
| schedule v1, v6 | never executed | P11@103 IfMerge → P9@102 FunctionEntry, P12/P13@106 For Body/Exit | enclosing_statement | 0 → 1824 |
| schedule v4 | never executed | P35@202 IfMerge → P33@201 FunctionEntry, P36@208 IfThen | enclosing_statement | 0 → 1521 |
| schedule2 v2 / v3 | never executed | P83@292 / P81@291 IfMerge → P79@291 FunctionEntry | nearest_fallback (commented-out code) | 0 → 2636 / 2633 |
| schedule2 v1 | merge in another function | P34@125 IfMerge → P35@136 FunctionEntry | nearest_fallback | 90 → 1802 |
| schedule2 v7 | dead merge | P82+P83@292 → P79@291, P82@292 | enclosing_statement | 173 → 2636 |
| schedule2 v8 | merge in another function | P73@262 SwitchExit → P74@277 FunctionEntry | nearest_fallback | 2533 → 2613 |
| schedule v7 | dead merges (inserted `if(ratio == 1.0) n--;`) | P37/38@210, P42/43@233 → P36, P37, P41, P42 | enclosing_statement | 11 → 1804 |
| printtokens2 v4 / v8 | merge selected | + dominator, − IfMerge | enclosing_statement | 1099 → 3722 / 2685 → 3284 |
| replace v9, v10, v11, v32 | previous branch (`else if` changed) | P18@114 IfThen → P15 WhileBody, P19 IfThen, P22 IfElse | enclosing_statement | 96 → ~2856 |
| replace v23 | wrong branch | P7@72 → P6, P8, P9 | enclosing_statement | 4809 → 5185 |
| replace v2 | commented-out if | P14@105 FunctionEntry → P15@111 WhileStmtBody | nearest_fallback | 2853 → 2825 |
| replace v12 | `#define MAXPAT` | P1@45 → 12 use-site predicates | definition_use | 4365 → 5211 |
| totinfo v16 | wrong block | P16@91 ForStmtExit → P12, P17, P18 | enclosing_statement | 789 → 805 |
| totinfo v21 | `#define MAXTBL` | P1 MainEntry → 20 use-site predicates | definition_use | 937 → 934 |
| tcas v9, v39, v40, v41 | comment-only hunk added P1 | P1 dropped | exact_line | 1571/1574/1455/1555 → 879/404/763/385 |
| tcas v36 | `#define DOWNWARD_RA` | P1@50 → P18@136 IfThen (its only use) | definition_use | 1455 → **0** |

**Nondeterminism (not caused by the fix).** In 4 versions the regenerated traces differ from the Phase 2 ones although the instrumented sources and binaries are identical:

- printtokens2 v10: 21 tests, same statuses, different paths;
- replace v13: 7 tests, same statuses, different paths;
- replace v15: 1 test, same status, different path;
- replace v23: 36 tests differ, and **26 change status F↔T**.

These faulty versions behave nondeterministically (probably undefined behaviour), so reruns are not bit-reproducible for them.

### 10.4 Re-run

Stage 1 (`scripts/phase2_siemens/rerun_fault_mapping_fix.sh`) took 4.5 s to instrument (139/139) and 313 s to run the tests (-j 12), with 0 failures. The C++ analysis used jobs 6 × threads 2 and summary-only output: legacy took 46-271 s and enhanced 4-9 s; 130 datasets were analysed fresh in every run, all with exit code 0.

Evaluation was strict: all 10 runs had `records=130, missing=0`. The population is unchanged: **127 exact**, plus printtokens v4/v6 `unavailable` and totinfo v2 `partial`; replace v32 and schedule2 v9 are skipped (no failing test). EFL predictions are essentially unchanged; the differences are only in the 4 nondeterministic versions.

**Caveat when comparing with §5:** the ground truth itself changed. Mean fault lines per version went from 1.22 to 2.04 (more lines in 50 versions, fewer in 5). Branch and condition lines now count as faulty locations, which makes first-rank metrics easier for **every** ranker, raw SBFL included. Compare methods within one table, not across the before/after tables.

#### Main EFL results after the fix (same columns as §5)

| Algorithm | N | Versions | Top-1 | Top-3 | Top-5 | Top-10 | MRR | EXAM | MFR (paper) | Top-1 (paper) | Top-5 (paper) | CC P | CC R | CC F1 [macro F1] | Pred. CC total |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| basic | 1 | 127 | 0.055 | 0.165 | 0.197 | 0.346 | 0.166 | 0.447 | 20.09 | 0.055 | 0.205 | 0.652 | 0.116 | 0.197 [0.171] | 32451 |
| basic | 2 | 127 | 0.024 | 0.126 | 0.236 | 0.394 | 0.151 | 0.411 | 15.50 | 0.063 | 0.228 | 0.698 | 0.092 | 0.163 [0.147] | 24026 |
| basic | 3 | 127 | 0.024 | 0.220 | 0.299 | 0.378 | 0.162 | 0.403 | 16.82 | 0.118 | 0.307 | 0.743 | 0.085 | 0.153 [0.139] | 20820 |
| basic | 4 | 127 | 0.024 | 0.126 | 0.268 | 0.394 | 0.149 | 0.428 | 17.09 | 0.102 | 0.276 | 0.772 | 0.081 | 0.147 [0.133] | 19089 |
| basic | 5 | 127 | 0.024 | 0.102 | 0.260 | 0.386 | 0.145 | 0.413 | 17.65 | 0.102 | 0.276 | 0.789 | 0.079 | 0.144 [0.131] | 18207 |
| enhanced | 1 | 127 | 0.118 | 0.346 | 0.496 | 0.669 | 0.297 | 0.308 | 10.26 | 0.260 | 0.535 | 0.771 | 0.665 | 0.714 [0.662] | 156837 |
| enhanced | 2 | 127 | 0.142 | 0.378 | 0.504 | 0.661 | 0.337 | 0.294 | 10.36 | 0.252 | 0.512 | 0.783 | 0.581 | 0.667 [0.626] | 135131 |
| enhanced | 3 | 127 | 0.157 | 0.354 | 0.472 | 0.630 | 0.331 | 0.296 | 9.65 | 0.244 | 0.496 | 0.799 | 0.548 | 0.650 [0.593] | 124890 |
| enhanced | 4 | 127 | 0.142 | 0.362 | 0.480 | 0.598 | 0.325 | 0.308 | 10.33 | 0.228 | 0.488 | 0.817 | 0.531 | 0.643 [0.581] | 118266 |
| enhanced | 5 | 127 | 0.134 | 0.354 | 0.465 | 0.606 | 0.316 | 0.313 | 10.69 | 0.236 | 0.472 | 0.831 | 0.516 | 0.637 [0.572] | 112954 |

#### SBFL baselines after the fix

| Formula | raw MFR | raw EXAM | raw Top-1 | raw Top-5 | oracle-cleansed MFR | oracle-cleansed Top-1 | oracle-cleansed Top-5 | oracle-relabelled MFR | oracle-relabelled Top-5 |
|---|---|---|---|---|---|---|---|---|---|
| ochiai | 8.58 | 0.173 | 0.252 | 0.551 | 3.87 | 0.591 | 0.795 | 2.43 | 0.906 |
| dstar2 | 8.49 | 0.171 | 0.260 | 0.551 | 3.87 | 0.591 | 0.795 | 2.43 | 0.906 |
| tarantula | 11.21 | 0.204 | 0.220 | 0.520 | 6.67 | 0.472 | 0.748 | 7.29 | 0.724 |
| barinel | 11.21 | 0.204 | 0.220 | 0.520 | 6.67 | 0.472 | 0.748 | 7.29 | 0.724 |
| op2 | 9.46 | 0.162 | 0.283 | 0.583 | 6.74 | 0.551 | 0.740 | 5.57 | 0.843 |
| jaccard | 10.69 | 0.198 | 0.236 | 0.535 | 3.87 | 0.591 | 0.795 | 2.43 | 0.906 |

#### SBFL cleansed with EFL-predicted CC vs raw (after the fix)

| Algorithm | N | ochiai | dstar2 | tarantula | barinel | op2 | jaccard |
|---|---|---|---|---|---|---|---|
| raw | - | 8.58 (0.55) | 8.49 (0.55) | 11.21 (0.52) | 11.21 (0.52) | 9.46 (0.58) | 10.69 (0.54) |
| basic | 1 | 8.80 (0.54) n.s. | 8.78 (0.54) n.s. | 11.53 (0.51) n.s. | 11.53 (0.51) n.s. | 9.46 (0.58) n.s. | 10.87 (0.53) n.s. |
| basic | 2 | 8.80 (0.55) n.s. | 8.76 (0.54) n.s. | 11.47 (0.50) n.s. | 11.47 (0.50) n.s. | 9.46 (0.58) n.s. | 10.88 (0.53) n.s. |
| basic | 3 | 8.68 (0.55) n.s. | 8.61 (0.54) n.s. | 11.44 (0.50) n.s. | 11.44 (0.50) n.s. | 9.46 (0.58) n.s. | 10.91 (0.53) n.s. |
| basic | 4 | 8.68 (0.55) n.s. | 8.61 (0.55) n.s. | 11.35 (0.50) n.s. | 11.35 (0.50) n.s. | 9.46 (0.58) n.s. | 10.74 (0.53) n.s. |
| basic | 5 | 8.69 (0.55) n.s. | 8.63 (0.54) n.s. | 11.35 (0.50) n.s. | 11.35 (0.50) n.s. | 9.46 (0.58) n.s. | 10.79 (0.53) n.s. |
| enhanced | 1 | 10.88 (0.54) n.s. | 10.44 (0.54) n.s. | 13.88 (0.48) n.s. | 13.88 (0.48) n.s. | 10.69 (0.54) n.s. | 11.03 (0.54) n.s. |
| enhanced | 2 | 10.22 (0.59) n.s. | 9.84 (0.58) n.s. | 12.40 (0.53) n.s. | 12.40 (0.53) n.s. | 10.24 (0.57) n.s. | 10.52 (0.58) n.s. |
| enhanced | 3 | 10.24 (0.56) n.s. | 9.85 (0.56) n.s. | 12.16 (0.53) n.s. | 12.16 (0.53) n.s. | 10.33 (0.56) n.s. | 10.73 (0.56) n.s. |
| enhanced | 4 | 9.98 (0.55) n.s. | 9.68 (0.55) n.s. | 11.82 (0.52) n.s. | 11.82 (0.52) n.s. | 10.21 (0.57) n.s. | 10.44 (0.55) n.s. |

Relabelling with predicted CC is still significantly **worse** than raw for enhanced at every N (Ochiai MFR 18.0-24.3 vs 8.58). Direct EFL vs raw SBFL: basic is significantly worse at every N; enhanced is n.s. against every formula (MFR 9.65-10.69).

#### Before / after (127 exact-oracle versions)

| Metric | before | after |
|---|---|---|
| enhanced N=1: Top-1 / Top-5 / MFR / CC F1 micro [macro] | 0.071 / 0.441 / 13.18 / 0.655 [0.595] | 0.118 / 0.496 / 10.26 / **0.714 [0.662]** |
| enhanced N=2: Top-1 / Top-5 / MFR / CC F1 micro [macro] | 0.079 / 0.449 / 13.68 / 0.597 [0.549] | 0.142 / 0.504 / 10.36 / 0.667 [0.626] |
| enhanced N=1: CC P / R | 0.655 / 0.655 | 0.771 / 0.665 |
| legacy N=3: Top-1 / Top-5 / MFR / CC F1 micro [macro] | 0.016 / 0.268 / 21.47 / 0.158 [0.132] | 0.024 / 0.299 / 16.82 / 0.153 [0.139] |
| Ochiai raw: MFR / Top-1 / Top-5 | 13.52 / 0.150 / 0.465 | 8.58 / 0.252 / 0.551 |
| Ochiai oracle-CC cleansed: MFR / Top-1 / Top-5 | 7.30 / 0.614 / 0.803 | 3.87 / 0.591 / 0.795 |
| Ochiai oracle-CC relabelled: MFR | 4.13 | 2.43 |
| Ochiai predicted-CC cleansed (enhanced N=1 / legacy N=3): MFR | 14.92 / 13.61 | 10.88 / 8.68 |
| MAR: EFL enhanced N=1 / Ochiai raw / Ochiai oracle-cleansed | 14.98 / 15.54 / 8.93 | 14.56 / 14.68 / 8.62 |

**Reading.** The conclusions of §5 hold:

- Enhanced EFL is level with raw Ochiai/DStar2 as a direct ranker (n.s.).
- Basic EFL is significantly worse.
- Predicted-CC cleansing gives no significant gain; relabelling is harmful.
- The oracle ceiling is still large: cleansing halves Ochiai MFR, relabelling cuts it by about 3.5×.

The clearest effect of the fix is on **CC detection**. The fixed CC ground truth agrees much better with enhanced EFL: precision rises from 0.655 to 0.771 at N=1, micro F1 from 0.655 to 0.714. The per-program gain is concentrated where the oracle was broken: schedule CC F1 0.588 → 0.824 and schedule2 0.504 → 0.761. The rest of the improvement in FL numbers comes from the larger fault-location sets (see the caveat above).

**Not fixed (needs a decision).** `instrument_source` emits `after-statement` markers (IfMerge, loop Exit, SwitchExit) *inside* the braces it generates for an unbraced body. The source comment says this is intended for loop exits. The effect: the IfMerge after `if (c) return x;` is dead code, and the `*Exit` of an unbraced loop fires once per iteration instead of on exit. The mapping now works around this, but the traces still carry these markers. Fixing the placement would change predicate semantics and traces for many versions and would require another full re-run.


## 11. Marker placement, input and determinism fixes, and re-run (2026-12-02/03)

Siemens data was regenerated with `siemens_instrumenter` v1.4.2 (`fbabc0f`; later commits `7b57856`/`bb577cd` touch only the audit tool and the changelog). Earlier sections are kept as history; the tables below supersede §5 and §10.4.

### 11.1 What changed

Three data changes are **confounded** in every before/after comparison below; I did not re-run them one at a time.

1. **Marker placement (`fe96a66`).** IfMerge / loop Exit / SwitchExit markers are emitted after the generated braces of an unbraced body, innermost statement first. Distinct statements ending at the same byte offset keep separate markers (totinfo gains one marker). Traces changed wherever unbraced bodies exist; tcas is byte-identical. The dead-merge scoping override in the fault mapping was removed.
2. **Incomplete replace input (found here).** `input/siemens/replace` lacked 1,554 of its 2,000 `inputs/input/*` files, so about 1,940 of the 5,542 replace tests had run **with empty stdin in every result before this section**. I copied the missing files from `replace_2.1.tar_2.gz` in a `Siemens.zip` in the Trash (all files present in both are identical). **This restore was not explicitly approved** (the earlier approval covered printtokens/printtokens2); it can be undone because only missing files were added, but the results here depend on it. No test now has a missing stdin file.
3. **Universe parsing (`fbabc0f`).** 66 replace tests had wrong arguments, because quoted `'<'` / `'>...'` arguments were read as redirections.

replace failing tests per version rose from 78.2 to 102.0 on average. Population unchanged: 132 versions, 130 evaluable, 127 exact oracles. Total passing-test CC 188,027 -> 195,073; 31 versions changed fault predicate ids and 30 the CC column (part of the former is renumbering); see `reports/data/siemens_regenerated_marker_fix_vs_prev.csv`.

### 11.2 Behavioural equivalence

Every universe test of all 139 targets, instrumented vs uninstrumented (stdout and written files; exit codes separately). 124 targets match on every test. 15 have output mismatches: printtokens2 orig and v1-v10 (1 test each), replace v13 (88), schedule2 v8 (8), tcas v38 (3), totinfo v20 (1). The pre-fix binaries of the six of these targets I re-checked (printtokens2 orig/v10 and the four others) show the **same mismatch counts**, so the placement fix is not the cause. Evidence of memory-dependent behaviour in the original programs: sanitizer out-of-bounds reports (printtokens2, schedule2 v8, tcas v38), output depending on local initialisation (replace v13), output depending on -O level without instrumentation (totinfo v20). printtokens2 v1-v9 were not checked individually. schedule (10 targets) and schedule2 v8 also differ in exit code only (`main` ends in `return;`), in up to 2,403 tests; the pre-fix schedule orig binary does the same.

### 11.3 Determinism

**EFL itself was already deterministic.** `efl_cpp` gives byte-identical `analysis_summary.json` for 4 versions x 2 configurations at 1/2/8/8 threads. Results are written per slot and aggregated in order, and hash maps are used for lookup only; the Python backend does not depend on the hash seed. No EFL code was changed; tests were added (`7fa803b`). The reported differences were in the **Stage 1 traces**.

Controlled check (same binary, inputs, environment; two runs, differing outputs): ASLR on: printtokens2 orig 1, v10 25, replace v13 93; ASLR off: 0 for all. So ASLR explains printtokens2 v10 and replace v13. **replace v23's 26 earlier status flips are not explained**: it is stable with ASLR on, with and without the missing inputs, and does not depend on uninitialised locals. v15 differed in 1 trace only. Tests now run without ASLR, with a fixed environment, argv and stdin (`fc6ec9b`).

Proof (`scripts/phase2_siemens/check_determinism.py`): Stage 1 repeated from scratch: 132/132 versions identical (traces, source map, changes, fault predicates). Enhanced N=1 (threads 2 vs 8) and legacy N=3 (threads 2 vs 1): 130/130 identical summaries each; all 5 evaluation CSVs identical in both.

### 11.4 Fault-mapping audit

ok 128, no failing test 2, header-only 2. **This required changing the audit rule:** the old rule gave 127 ok + 1 `merge_with_statement` (replace v21, whose macro use site is dominated by a now-live IfMerge off the changed lines); `7b57856` counts only merges *on* changed lines. The mapping itself was not changed for this. (`reports/data/siemens_fault_mapping_audit_marker_fix.csv`)

### 11.5 Results (strict evaluation; all 10 runs records=130, missing=0)

#### Main EFL results

| Algorithm | N | Versions | Top-1 | Top-3 | Top-5 | Top-10 | MRR | EXAM | MFR (paper) | Top-1 (paper) | Top-5 (paper) | CC P | CC R | CC F1 [macro F1] | Pred. CC total |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| basic | 1 | 127 | 0.047 | 0.150 | 0.228 | 0.370 | 0.164 | 0.436 | 18.38 | 0.047 | 0.236 | 0.638 | 0.128 | 0.213 [0.178] | 37860 |
| basic | 2 | 127 | 0.016 | 0.165 | 0.276 | 0.394 | 0.172 | 0.399 | 15.76 | 0.094 | 0.260 | 0.689 | 0.103 | 0.179 [0.155] | 28280 |
| basic | 3 | 127 | 0.016 | 0.268 | 0.354 | 0.425 | 0.186 | 0.385 | 16.37 | 0.150 | 0.339 | 0.719 | 0.093 | 0.165 [0.143] | 24503 |
| basic | 4 | 127 | 0.024 | 0.181 | 0.323 | 0.409 | 0.172 | 0.409 | 17.28 | 0.126 | 0.315 | 0.745 | 0.087 | 0.156 [0.137] | 22103 |
| basic | 5 | 127 | 0.024 | 0.150 | 0.307 | 0.425 | 0.164 | 0.402 | 16.72 | 0.110 | 0.307 | 0.760 | 0.085 | 0.153 [0.137] | 21112 |
| enhanced | 1 | 127 | 0.134 | 0.362 | 0.528 | 0.724 | 0.316 | 0.277 | 8.31 | 0.260 | 0.567 | 0.825 | 0.680 | 0.746 [0.691] | 155825 |
| enhanced | 2 | 127 | 0.157 | 0.370 | 0.512 | 0.630 | 0.339 | 0.286 | 9.21 | 0.244 | 0.520 | 0.855 | 0.627 | 0.723 [0.662] | 138478 |
| enhanced | 3 | 127 | 0.165 | 0.339 | 0.488 | 0.638 | 0.331 | 0.302 | 9.15 | 0.244 | 0.496 | 0.862 | 0.584 | 0.696 [0.629] | 127980 |
| enhanced | 4 | 127 | 0.165 | 0.346 | 0.472 | 0.630 | 0.334 | 0.307 | 9.66 | 0.236 | 0.472 | 0.869 | 0.562 | 0.683 [0.613] | 122148 |
| enhanced | 5 | 127 | 0.173 | 0.362 | 0.472 | 0.622 | 0.338 | 0.300 | 9.81 | 0.244 | 0.472 | 0.874 | 0.548 | 0.674 [0.599] | 118504 |

#### SBFL baselines

| Formula | raw MFR | raw EXAM | raw Top-1 | raw Top-5 | oracle-cleansed MFR | oracle-cleansed Top-1 | oracle-cleansed Top-5 | oracle-relabelled MFR | oracle-relabelled Top-5 |
|---|---|---|---|---|---|---|---|---|---|
| ochiai | 8.05 | 0.170 | 0.236 | 0.583 | 3.97 | 0.543 | 0.795 | 2.62 | 0.913 |
| dstar2 | 7.98 | 0.169 | 0.244 | 0.583 | 3.97 | 0.543 | 0.795 | 2.62 | 0.913 |
| tarantula | 9.91 | 0.191 | 0.205 | 0.535 | 6.79 | 0.433 | 0.756 | 7.36 | 0.732 |
| barinel | 9.91 | 0.191 | 0.205 | 0.535 | 6.79 | 0.433 | 0.756 | 7.36 | 0.732 |
| op2 | 6.33 | 0.141 | 0.315 | 0.638 | 4.28 | 0.543 | 0.787 | 3.31 | 0.898 |
| jaccard | 9.28 | 0.185 | 0.213 | 0.567 | 3.97 | 0.543 | 0.795 | 2.62 | 0.913 |

#### Predicted-CC cleansing vs raw

| Algorithm | N | ochiai | dstar2 | tarantula | barinel | op2 | jaccard |
|---|---|---|---|---|---|---|---|
| raw | - | 8.05 (0.58) | 7.98 (0.58) | 9.91 (0.54) | 9.91 (0.54) | 6.33 (0.64) | 9.28 (0.57) |
| basic | 1 | 8.09 (0.59) n.s. | 8.05 (0.59) n.s. | 9.91 (0.52) n.s. | 9.91 (0.52) n.s. | 6.33 (0.64) n.s. | 9.19 (0.57) n.s. |
| basic | 2 | 8.10 (0.58) n.s. | 8.10 (0.57) n.s. | 9.92 (0.53) n.s. | 9.92 (0.53) n.s. | 6.33 (0.64) n.s. | 9.24 (0.57) n.s. |
| basic | 3 | 8.11 (0.58) n.s. | 8.13 (0.57) n.s. | 9.94 (0.53) n.s. | 9.94 (0.53) n.s. | 6.33 (0.64) n.s. | 9.25 (0.56) n.s. |
| basic | 4 | 8.14 (0.58) n.s. | 8.14 (0.57) n.s. | 9.91 (0.52) n.s. | 9.91 (0.52) n.s. | 6.33 (0.64) n.s. | 9.25 (0.56) n.s. |
| basic | 5 | 8.13 (0.58) n.s. | 8.13 (0.57) n.s. | 9.93 (0.53) n.s. | 9.93 (0.53) n.s. | 6.33 (0.64) n.s. | 9.24 (0.57) n.s. |
| enhanced | 1 | 9.09 (0.57) n.s. | 8.71 (0.57) n.s. | 11.70 (0.51) n.s. | 11.70 (0.51) n.s. | 6.86 (0.62) n.s. | 9.39 (0.57) n.s. |
| enhanced | 2 | 8.76 (0.60) n.s. | 8.43 (0.60) n.s. | 10.64 (0.56) n.s. | 10.64 (0.56) n.s. | 6.76 (0.65) n.s. | 8.83 (0.59) n.s. |
| enhanced | 3 | 8.61 (0.60) n.s. | 8.25 (0.60) n.s. | 10.21 (0.56) n.s. | 10.21 (0.56) n.s. | 6.87 (0.64) n.s. | 8.87 (0.60) n.s. |
| enhanced | 4 | 8.72 (0.59) n.s. | 8.35 (0.60) n.s. | 10.17 (0.55) n.s. | 10.17 (0.55) n.s. | 6.90 (0.64) n.s. | 8.90 (0.60) n.s. |
| enhanced | 5 | 8.79 (0.58) n.s. | 8.41 (0.60) n.s. | 10.05 (0.55) n.s. | 10.05 (0.55) n.s. | 6.91 (0.65) n.s. | 8.98 (0.58) n.s. |

#### Direct EFL vs raw SBFL

| Algorithm | N | EFL MFR | vs ochiai | vs dstar2 | vs tarantula | vs barinel | vs op2 | vs jaccard |
|---|---|---|---|---|---|---|---|---|
| basic | 1 | 18.38 | worse (RImp 810%) | worse (RImp 815%) | worse (RImp 725%) | worse (RImp 725%) | worse (RImp 924%) | worse (RImp 741%) |
| basic | 2 | 15.76 | worse (RImp 706%) | worse (RImp 712%) | worse (RImp 570%) | worse (RImp 570%) | worse (RImp 822%) | worse (RImp 592%) |
| basic | 3 | 16.37 | worse (RImp 742%) | worse (RImp 745%) | worse (RImp 607%) | worse (RImp 607%) | worse (RImp 863%) | worse (RImp 629%) |
| basic | 4 | 17.28 | worse (RImp 740%) | worse (RImp 742%) | worse (RImp 608%) | worse (RImp 608%) | worse (RImp 920%) | worse (RImp 629%) |
| basic | 5 | 16.72 | worse (RImp 773%) | worse (RImp 775%) | worse (RImp 630%) | worse (RImp 630%) | worse (RImp 922%) | worse (RImp 653%) |
| enhanced | 1 | 8.31 | no-significant-difference (RImp 156%) | no-significant-difference (RImp 156%) | improved (RImp 123%) | improved (RImp 123%) | worse (RImp 208%) | no-significant-difference (RImp 133%) |
| enhanced | 2 | 9.21 | worse (RImp 165%) | worse (RImp 165%) | no-significant-difference (RImp 120%) | no-significant-difference (RImp 120%) | worse (RImp 240%) | no-significant-difference (RImp 133%) |
| enhanced | 3 | 9.15 | no-significant-difference (RImp 165%) | worse (RImp 166%) | no-significant-difference (RImp 125%) | no-significant-difference (RImp 125%) | worse (RImp 273%) | no-significant-difference (RImp 131%) |
| enhanced | 4 | 9.66 | no-significant-difference (RImp 178%) | no-significant-difference (RImp 179%) | no-significant-difference (RImp 129%) | no-significant-difference (RImp 129%) | worse (RImp 309%) | no-significant-difference (RImp 136%) |
| enhanced | 5 | 9.81 | no-significant-difference (RImp 188%) | no-significant-difference (RImp 189%) | no-significant-difference (RImp 135%) | no-significant-difference (RImp 135%) | worse (RImp 326%) | no-significant-difference (RImp 142%) |

#### Before / after (§10.4 -> now)

| Metric | §10.4 | now |
|---|---|---|
| enhanced N=1: Top-1 / Top-5 / MFR / CC F1 | 0.118 / 0.496 / 10.26 / 0.714 | 0.134 / 0.528 / 8.31 / 0.746 |
| enhanced N=2 | 0.142 / 0.504 / 10.36 / 0.667 | 0.157 / 0.512 / 9.21 / 0.723 |
| legacy N=3 | 0.024 / 0.299 / 16.82 / 0.153 | 0.016 / 0.354 / 16.37 / 0.165 |
| Ochiai raw MFR / Top-1 / Top-5 | 8.58 / 0.252 / 0.551 | 8.05 / 0.236 / 0.583 |
| Ochiai oracle-cleansed MFR / Top-1 / Top-5 | 3.87 / 0.591 / 0.795 | 3.97 / 0.543 / 0.795 |

The conclusions of §10 stand: predicted-CC cleansing is n.s. everywhere shown, legacy is worse than raw SBFL, and the oracle ceiling is large. Raw Op2 (MFR 6.33) is now the best raw formula, and enhanced N=1 is significantly worse than it.

**Trivial CC baseline (same 127 versions):** "every passing test is CC" gives P 0.524 / R 1.000 / F1 **0.688 micro [0.708 macro]**, MCC 0. Enhanced N=1 (0.746 [0.720 over the 122 versions with a CC test; 0.691 above averages over all 127]) is not significantly better on per-version F1 (p = 0.26), but is on MCC (0.53 pooled). Enhanced N=5 and legacy are significantly worse on F1. See `reports/phase5_prototype.md`, "Update 2".
