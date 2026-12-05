# Phase 2: Defects4J v1.2 datasets (efl-dataset-v3)

Date: 2026-12-05. Machine: 20 cores, 31 GB RAM (shared), JDK 11.0.33, Defects4J 3.0.1 (`0008a40ed495`), zstd 1.5.5.
Instrumenter: `benchmarks_datasets/defects4j_instrumenter` `ef58d43` (v2.0.1, code hash `e3be6018…`). Format:
`DATASET_FORMAT_README.md` + `dataset_v3.py` of that repo (no spec change in this phase).
Data: `work/d4j/results/defects4j/<P>/v<id>/relevant/` (gitignored). Per-bug table: `reports/data/d4j_dataset_stats.csv`.
Scripts: `scripts/phase2_defects4j/`.

## 1. Protocol

- Population: `list --profile d4j-v1.2` = Chart 1-26, Closure 1-133, Lang 1-65, Math 1-106, Mockito 1-38, Time 1-27
  (395 bugs) minus the 7 that Defects4J 3.0.1 deprecates (Closure-63, Closure-93, Lang-2, Lang-18, Lang-25, Lang-48,
  Time-21): **388 bugs**.
- Options: `--test-selection relevant` (Defects4J `tests.relevant` + trigger classes), `--instrument-scope relevant`,
  lossless traces (no `--event-cap`), `--test-timeout 300`, `--max-heap 4g`, byte limit 4 GB per bug.
- Driver `run_d4j.py`: one instrumenter process per bug, 3 bugs in parallel (same as `instrument --jobs 3`, but a crash
  loses only one bug and wall time is per bug), `nice -n 10`, the whole run in one `systemd-run --user --scope` with
  `MemoryMax=14G`, `MemorySwapMax=2G`; no new bug starts when MemAvailable < 4 GB or free disk < 50 GB. Checkouts and raw
  traces are deleted after each bug. Resumable from `work/d4j/logs/done.tsv`; state in `work/d4j/progress.md`.
- Checks (`verify_stats.py`, own reader: zstd CLI + `tracehits.c`, not `dataset_v3.py`): sha256/size of every file;
  failing set (status F) vs `framework/projects/<P>/trigger_tests/<id>`; `cc` == (included, status T, trace contains any
  point of a fault location), `cc` = -1 on every row when the fault status is `unavailable`; the `locations` column vs
  the trace; `official_trigger` column; manifest counts (fail, cc, events, unique traces). The trace check streams
  every unique trace (248e9 ids in total), so it does not depend on the instrumenter's coverage bitmaps.

## 2. Runs

| Run | code | result |
|---|---|---|
| 1 | `feba4c8` | 388/388 processes exited 0 in 3.16 h, but the check found 23 bugs (Mockito 12-17, 22-38) with **0 tests**: every test class gave `ClassNotFoundException` |
| fix | `ef58d43` | `defects4j export -p cp.test` runs the `compile` target again; for Mockito bugs that still use the Ant `build.xml` this deletes `target/test-classes`. The instrumenter now recompiles once when a selected test class has no class file and fails the bug if one is still missing (never an empty dataset) |
| 2 | `ef58d43` | all 388 bugs regenerated with the fixed code (one code hash for the whole population): 388/388 exit 0 in 3.11 h wall (sum of per-bug times 8.64 h). The 23 Mockito bugs were recompiled. 0 failures |
| retry | `ef58d43` | Math-13 with `--test-timeout 3600` (section 5): included failing test, 532 s |

The 17 sample datasets of `work/d4j_fix` that are in the population were copied and reused (cache hits) in run 1; run 2 regenerated them with the
new code hash. Peak memory of the run-1 scope: 6.1 GB. Free disk stayed at 234 GB.

## 3. Ground truth and oracle

- Fault status (static, from the patch + manual omission labels): **ok 356, partial 26, unavailable 6**
  (Chart-23, Closure-28, Lang-23, Lang-56, Math-12, Math-104; `cc` = -1 there). Same as the static pass of
  `work/d4j_fix` (static_summary.txt). Partial: Closure-8, 16, 27, 29, 32, 74, 84, 98, 100, 108, 127; Lang-4, 8, 13,
  30, 31, 41, 64, 65; Math-15, 16, 64, 74, 95, 102; Mockito-19.
- **Failing set == official trigger set for 388/388 bugs** (method names match exactly; no parameterised-name
  normalisation was needed). Included failing set == trigger set for 388/388 as well (Math-13 after the retry, section 5).
- **CC check: 0 mismatches** over 568,520 test rows; `locations` column: 0 mismatches; `official_trigger` column,
  file hashes and manifest counts: 0 problems.
- Fault locations executed by no failing test (fault status not unavailable): Closure-119, Mockito-5, Mockito-15, Mockito-28. Fault points executed outside any test window (class set-up, JUnit 3 suite
  constructors; recorded in `manifest.execution`): 20 bugs, e.g. Lang-9, Lang-10, Math-1, Time-6, Mockito-15..28.

## 4. Statistics (run 2)

| Project | bugs | datasets | ok / partial / unavailable | F == trigger | tests (median) | included | failing | CC tests | bugs with CC>0 | fault points (median) | events | max trace | size MB | wall h | cc / loc. mismatches |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Chart | 26 | 26 | 25 / 0 / 1 | 26 | 5762 (197) | 5762 | 92 | 493 | 19 | 2 | 0.04e9 | 1M | 1 | 0.28 | 0 / 0 |
| Closure | 131 | 131 | 119 / 11 / 1 | 131 | 437044 (3476) | 437044 | 345 | 97923 | 124 | 2 | 57.47e9 | 47M | 324 | 4.51 | 0 / 0 |
| Lang | 61 | 61 | 51 / 8 / 2 | 61 | 10852 (110) | 10852 | 120 | 635 | 48 | 2 | 30.00e9 | 14496M | 60 | 0.52 | 0 / 0 |
| Math | 106 | 106 | 98 / 6 / 2 | 106 | 22890 (50) | 22751 | 176 | 1970 | 85 | 2 | 149.33e9 | 32001M | 583 | 1.59 | 0 / 0 |
| Mockito | 38 | 38 | 37 / 1 / 0 | 38 | 25636 (754) | 25437 | 118 | 6320 | 37 | 2 | 2.02e9 | 207M | 68 | 1.35 | 0 / 0 |
| Time | 26 | 26 | 26 / 0 / 0 | 26 | 66336 (2630) | 66336 | 74 | 2873 | 26 | 2 | 9.53e9 | 550M | 8 | 0.42 | 0 / 0 |
| All | 388 | 388 | 356 / 26 / 6 | 388 | 568520 (314) | 568182 | 925 | 110214 | 339 | 2 | 248.39e9 | 32001M | 1044 | 8.68 | 0 / 0 |

`tests` = test rows (all statuses); `failing` = status F; events = ids over included tests; wall h = sum of per-bug wall times.

Excluded test rows: `ignored` 326 and `assumption` 11 (status S); nothing else. 43 bugs (fault status not
unavailable) have no CC test. Median dataset 220 KB; total 1.02 GB on disk. 31 bugs have more than 1e9 events; the
largest are the Math bugs whose `relevant` set contains `FastMathTest` (Math-15, 16, 17, 54, 59: 10.8-12.1e9 events,
longest single trace 2.38e9 ids, 79-91 MB on disk, ~24 GB as u16 in memory) and Lang-43 (14.5e9 events, almost all in the failing trigger test
`ExtendedMessageFormatTest::testEscapedQuote_LANG_477`, 240 s until the buggy loop exhausts the heap). Longest trace overall: Math-13's failing test, 32.0e9 ids (section 5). Slowest bugs: Math-13 532 s (retry), Math-6 522 s, Math-59 383 s.
Median wall time per bug 39 s.

## 5. Bugs that needed attention

- **Mockito 12-38 (23 bugs)**: empty in run 1, fixed in the instrumenter and regenerated (section 2).
- **Math-13**: the trigger test `PolynomialFitterTest::testLargeSample` fails with `OutOfMemoryError` (the bug is the
  memory use of the fitter) after 4.7 s without the agent; with the agent it did not reach the OOM within the
  300 s test timeout (F/U), so it was excluded (`trace_status_mismatch:timeout`) and the dataset has no included
  failing test (`manifest.status = no_failing_test`) in both runs. Retry with `--test-timeout 3600`: the test now fails with the agent too (F/F, 359 s, OOM) and is
  included; its trace has **32.0e9 ids** (36.6e9 events for the bug, 15 MB on disk). The Math-13 dataset therefore has
  `options.timeout` = 3600 in its manifest (all other bugs 300); the 300 s version is kept in
  `work/d4j/retry/Math-13.timeout300`. All checks pass for it.

## 6. Run-to-run comparison (run 1 vs run 2, 365 bugs with data in both)

fault.json, the test list and every test's status, `cc`, `included` and `locations` are identical for all compared
bugs. Event counts are identical for 203 bugs and differ in 164 (Closure 123, Math 21, Mockito 14, Time 4, Lang 3):
median relative difference 1.7e-6, 157 below 1 %, largest Mockito-19 (12.8 %), Mockito-5 (7.4 %), Math-12 (1.4 %).
Sources: random data, threads, timing and caches (as already noted for Math-19 and Mockito-1). Details:
`work/d4j/logs/run1_vs_run2.txt`.

## 7. Known limits

- Whole-class execution (one JVM per test class): static state and lazily built caches carry over between tests of a
  class; class initialisers of instrumented classes are replayed, others are not (README, "Static state").
- Trace nondeterminism as in section 6; labels and statuses are stable.
- 26 partial bugs: `cc` = 0 may be a false negative for locations without points; 6 bugs have no labels.
- Very long traces (Math-13 32e9 ids in one test, Lang-43 14.5e9, the Math FastMath bugs 2.4e9) need a streaming consumer or an event cap downstream.
- The population uses Defects4J 3.0.1 on Java 11; 7 v1.2 bugs are not reproducible there and are not in the data.

## 8. Deviations from the plan

- Instead of one `instrument --profile d4j-v1.2 --jobs 3` process, `run_d4j.py` starts one process per bug, 3 at a
  time (same code path and options; per-bug isolation and resumability).
- The whole population was generated twice because of the Mockito fix, so all 388 datasets share one code hash; the
  run-1 metadata is kept in `work/d4j/run1_meta` and `work/d4j/logs/run1/`.
- Math-13 uses `--test-timeout 3600` instead of 300 so that its only trigger test is included (section 5).

## 9. Siemens native regeneration (efl-dataset-v3)

`scripts/phase2_siemens/run_native_v3.sh`: `siemens_instrumenter` `29449cd` `run_test_scenarios.py` on the same
instrumented binaries and inputs as the v2 run (`work/siemens/01-instrumentation`, replace with the `toolwrap` getline
workaround), all 7 programs, **132 versions**, `-j 4`, into `work/siemens_v3/results` (17 MB): 8.7 min wall
(3.9 min for 6 programs, 4.8 min for replace), peak RSS 0.55 GB. All 132 validate with `dataset_v3.py`.

Comparison with the v2->v3 converted data (`work/v3/siemens/results`, `compare_native_converted.py`, CSV
`reports/data/siemens_v3_native_vs_converted.csv`): **132/132 versions equal**: fault status and `fault_point_ids`,
source map, all 388,478 test rows (name, status, cc, included, locations) and the decoded trace of every included test.
The uncompressed content of all four files is byte-identical (sha256 in the manifests); the manifests differ only in
`toolchain` (the converted ones record `converted_from: efl-dataset-v2`).
