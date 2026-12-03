# Storage study and efl-dataset-v3 design

v3 is the only format after the switch (user decision: no v2 compatibility). This is a design; no code was changed.
Raw data: `data/storage_variants.csv`, `storage_variants_numpy.csv`, `storage_planes_large.csv`, `storage_samples_v2.csv`, `storage_siemens_v2_vs_v3.csv`.
Siemens sample: schema `efl-dataset-v2`, engine `clang_ast_c_instrumenter`, `fault_mapping: exact_line`; metadata has **no instrumenter version field**. It was being finalised during the study.
Timings were taken on a shared machine with other jobs running. Treat them as accurate to about a factor of 2; sizes are exact.

## 1. Current sizes

Siemens (measured, 132 versions): 388 478 tests, 279 166 unique (trace) per version, 393.5 M events, longest trace 230 638.

| Part | v2 bytes | v3 prototype |
|---|---|---|
| traces | 18.52 MB | 5.81 MB (dedup, varint, zstd 19 long); about 6.7 MB estimated for fixed u16 |
| tests | 24.86 MB (uncompressed TSV) | 5.16 MB zst; 0.80 MB slim table + names shared per program |
| other | 0.96 MB | 0.11 MB (source map) |
| total | 44.3 MB | about 8 MB (names shared), 11 MB (names repeated) |

| Program | versions | tests | unique | events | v2 traces | v2 tests.tsv | v3 traces |
|---|---|---|---|---|---|---|---|
| printtokens | 7 | 28 910 | 24 782 | 19.6 M | 1.25 MB | 1.20 MB | 0.49 MB |
| printtokens2 | 10 | 41 150 | 30 408 | 52.4 M | 2.34 MB | 1.72 MB | 0.55 MB |
| replace | 32 | 177 344 | 157 816 | 235.3 M | 9.14 MB | 14.10 MB | 2.81 MB |
| schedule | 9 | 23 850 | 22 192 | 13.6 M | 1.55 MB | 1.17 MB | 0.69 MB |
| schedule2 | 10 | 27 100 | 25 010 | 37.1 M | 2.50 MB | 1.34 MB | 0.96 MB |
| tcas | 41 | 65 928 | 383 | 0.87 M | 0.24 MB | 4.17 MB | 3 KB |
| totinfo | 23 | 24 196 | 18 575 | 34.6 M | 1.49 MB | 1.15 MB | 0.31 MB |

Other benchmarks (samples, raw per-test files excluded):

| Dataset | traces.tsv.gz | other files v2 | other files zst 19 | note |
|---|---|---|---|---|
| Chart-25 / Chart-8 | 51.8 KB / 0.5 KB | 2.77 MB / 61 KB | 90 KB / 6 KB | source map dominates |
| Cli-12 / Lang-1 / Math-5 | 2.3 / 2.4 / 15 KB | 98 / 436 / 119 KB | 7 / 16 / 11 KB | |
| Csv-9 | 1.66 MB | 129 KB | 9 KB | |
| Lang-9 | 22.1 MB | 211 KB | 11 KB | 370 M events |
| Math-19 | 45.7 MB | 707 KB | 24 KB | 671 M events, longest trace 176.9 M, raw text 3.26 GB |
| Closure-20 (60 tests only) | 1.81 MB | 5.73 MB | 172 KB | 6.07 M events, longest 286 481 |
| youtube-dl-1 | 1.61 MB | 3.40 MB | 279 KB | |
| thefuck-2 | 1.9 KB | 175 KB | 22 KB | |

Extrapolation (weak, heavy-tailed, 9 D4J samples; order of magnitude only):
- D4J 854: v2 about 6-8 GB (2 of 9 bugs hold 95 % of the trace bytes; the median bug is 15 KB); v3 about 1 GB. Full Closure relevant sets are not covered by the 60-test sample.
- GrowingBugs: 2012 bugs claimed; if it behaves like D4J, v2 15-20 GB, v3 2-3 GB. Not measured.
- BugsInPy about 500 bugs: v2 about 1-2 GB, v3 about 0.1-0.2 GB, from only 2 usable samples.

## 2. Variants measured (bytes; ratio to current traces.tsv.gz)

All "dedup" variants include the per-test metadata of the traces file. Level 19 long = zstd 19 with 128 MB window.

| Variant | tcas v1 | schedule2 v1 | replace v1 | Chart-25 | Cli-12 | youtube-dl-1 | Csv-9 |
|---|---|---|---|---|---|---|---|
| (a) v2 TSV gz | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 |
| (b) dedup + gz | 2.15 | 1.03 | 1.06 | 1.00 | 1.04 | 1.01 | 1.00 |
| (c) dedup text zstd 3 | 2.15 | 0.42 | 1.05 | 4.21 | 0.85 | 70.9 | 0.53 |
| (c) dedup text zstd 19 long | 2.17 | 1.91 | 2.30 | 5.89 | 1.16 | 93.1 | 1.84 |
| (d) fixed u16 zstd 3 long | 2.16 | 0.94 | 1.59 | 5.04 | 1.01 | 68.3 | 1.28 |
| **(d) fixed u16 zstd 19 long** | 2.17 | 2.09 | 2.53 | 5.36 | 1.25 | 85.4 | 2.16 |
| (d) varint zstd 19 long | 2.18 | 2.47 | 2.82 | 5.27 | 1.26 | 73.5 | 2.14 |
| (d) delta-varint zstd 19 long | 2.18 | 2.43 | 2.87 | 6.89 | 1.25 | 185 | 2.33 |
| (e) successor-prediction, zstd 19 long | 2.17 | 2.12 | 2.52 | 3.38 | 0.83 | 79.8 | 2.62 |
| (f) Parquet zstd 19 | 1.74 | 1.26 | 1.75 | 2.38 | 0.39 | 30.8 | 1.85 |

Large ones:

| Dataset | v2 gz | fixed u16 | successor-prediction |
|---|---|---|---|
| Math-19, 671 M ev | 45.71 MB | 7.81 MB (L3 long) / 6.24 MB (L9 long) = 7.3x | 4.03 MB (L9) = 11.3x |
| Lang-9, 370 M ev | 22.10 MB | 6.12 MB (L12 long) = 3.6x | not measured |
| Lang-9, byte planes | | 4.85 MB (L9), 2.39 MB (L19, 79 s) | |
| Closure-20 (60 tests) | 1.81 MB | 91 KB (L19) = 19.9x | not measured |
| Math-5 | 15.2 KB | 2.6 KB (L19) = 5.9x | not measured |

The Math-19, Lang-9 and Closure-20 rows are trace bytes only.

- Deduplication alone gains almost nothing except for tcas and test-heavy Siemens; zstd 3 without a long window is often worse than gz. The gain comes from binary ids + long-window zstd.
- Speed: decode 230-630 M ev/s for fixed u16, about 30-60 M ev/s for text, v2 read of Math-19 60-75 s versus about 1.1 s zstd decompression. Varint decode needs numba for speed: 10-18 M ev/s in numpy only. Delta-varint is about 31 M ev/s here and pure numpy delta-u16 214-386 M ev/s.
- Encode at level 19: measured 1-4 s per Siemens version, 12-31 s Csv-9, 79 s Lang-9 (byte planes). Level 9-12 is 4-13 s for the 370-671 M event datasets.
- Byte planes: good on small data, worse than plain u16 on Csv-9 (1.05 vs 0.77 MB) and Math-19 (7.7 vs 6.2 MB), better on Lang-9. Not a uniform win. Length sorting does not help.
- Parquet is 1.4-3x larger than raw u16 + zstd 19, adds a heavy C++ dependency: reject.

Memory: ids of the largest trace (176.9 M) are 354 MB as u16, 708 MB as u32; the whole Math-19 dataset is 1.34 GB as u16. The Python baseline parses it as strings (study process peaked at 10.8 GB on the variants run, 3.5 GB in the streaming encoder). Zstd window adds 128 MB.

## 3. Recommendation

Dedup by (trace) + fixed-width little-endian ids (u16, or u32 when the largest id is 65536 or more) + zstd with long window 27; level 19 up to 100 M events, level 9 above. Reason: within about 10-20 % of the best general variant on Siemens, 2-7x smaller than v2 on mid/large data, no custom codec, fast decode, trivial in C++ and numpy. Varint/delta/succ-pred win single cases (youtube-dl 2.2x, Math-19 1.55x) but cost custom decoders; not worth it now. The encoding name is in the manifest so a later one can be added.

Estimated totals: Siemens 44 -> 8-9 MB (5x); D4J about 6-8 GB -> about 1 GB; BugsInPy 1-2 GB -> 0.1-0.2 GB; GrowingBugs 15-20 -> 2-3 GB (last three are extrapolations, see section 1).

## 4. efl-dataset-v3 specification

Directory `<benchmark>/<program>/v<bug>/<selection>/`:

| File | Content |
|---|---|
| `manifest.json` | `format: "efl-dataset-v3"`, `format_version: 3`, `instrumenter {name, version, code_sha256}`, `benchmark {name, version, project, bug, subproject}`, `toolchain`, `selection`, `granularity`, counts (tests, included, F, T, CC, unique traces, events, max_len, points), `traces {encoding: "u16le"|"u32le", zstd_level, window_log}`, `completeness {truncated, cap, excluded_by_reason}`, `oracle {source, trigger_set, mismatches}`, `files {name: {sha256, bytes, raw_bytes}}` |
| `traces.bin.zst` | one zstd stream (window log 27), raw layout: magic `EFLT`, u32 version=3, u32 id width, u64 n_unique, u64 n_ids, then n_unique u64 lengths, then concatenated ids |
| `tests.tsv.zst` | one row per test in original order: `test_id, name, status (T/F), cc (0/1), included (0/1), trace_index (-1 if excluded), reason, oracle`, names either inline or via `names_ref` to a program-level `names.txt.zst` (Siemens) |
| `source_map.tsv.zst` | `id, file, line, column, function, kind` (class/method/descriptor folded in `function`) |
| `fault.json` | per hunk: file, buggy/fixed ranges, kind (`replacement`/`deletion`/`insertion`), mapping rule (`exact`/`statement`/`omission_candidates`/`unmapped`), point ids; union `fault_point_ids`; `fault_kind`; status `ok`/`no_ground_truth` |

Rules: point ids 1..N are integers everywhere (`P<id>` only as display). Unique traces are ordered by first occurrence; a test row order is the original test order, so expansion is bit-identical. Traces are grouped by path only, status stays per test (the analysis groups by (trace, status)). sha256 is over the uncompressed content and checked by the reader; unknown `format` is an error. Writes are to a temp dir and renamed. Optional `truncated` traces are never included silently: they are `included=0, reason=trace_cap`. Above 256 M ids the ids section is split into several frames (still concatenated, standard zstd) so a streaming reader is possible.

Drop: `duration_sec`, `return_code`, `trace_len` (derivable), `timed_out` (as reason), CSV quoting, duplicated `predicate` column, per-test directories, `metadata.json` copies of command lines. Keep: name, status, cc, included, reason, oracle. Timing/return codes for excluded tests go to the run log, not the dataset.

## 5. Consumer changes (v3 only)

| Consumer | Now | Change |
|---|---|---|
| C++ `efl/efl/cpp/src/csv_reader.cpp` `read_csv/read_stream/intern_tsv_path` | CSV/TSV from stdin | add `dataset_v3.{h,cpp}`: `load_dataset_v3(dir)`, reads manifest, decompresses traces, builds interned `paths[unique]` once and `tests[] -> path index`. Remove TSV reading and its options (`--input-format tsv`, `--input -`). Intern ids in first-occurrence order of the *expanded* tests so token numbering (and any order-dependent tie) is unchanged |
| C++ `analyzer.cpp` `analyze_file`, `resolve_dataset_stem` | path string | take directory; stem from manifest |
| C++ build | no zstd | libzstd-dev or the vendored single-file `zstddeclib.c` (recommended, no sudo) |
| Python `parser.py` `parse_traces`, `_parse_tsv_stream`, `dataset_stem` | text | `load_v3(dir)` returning the same `TestTrace` objects; unique path tuples shared by reference; same function names so callers do not change |
| Python `csv_support.py` `iter_trace_rows`, `contains_failed_test` | text | iterate `tests.tsv.zst`; failed test check without decoding traces |
| `discovery.py` `_TRACE_CANDIDATE_NAMES`, `_candidate_inputs`, `discover_datasets`; `layout.py:47` `dataset_stem` | looks for traces.tsv(.gz) | looks for `manifest.json` with the right `format` |
| `validation.py:54,69`, `models.DatasetRef` | file path | directory + manifest counts and hashes |
| `efl_benchmark/runner.py` `_run(stdin_gz)`, lines about 215-250 | inflates gz to stdin | pass the directory, remove inflating |
| `evaluation/ground_truth.py` `_read_source_map,_read_tests,derive_ground_truth,_apply_dataset_fault_mapping,_label_tests` | source_changes + summary | read `fault.json` ids directly; `no_ground_truth` stays "unavailable" and is counted; no line-based re-derivation |
| `evaluator.py:63-103`, `evaluation/runner.py:41-42` | signatures of files | signature from manifest hashes |
| `experiments/phase5/common.py` `version_dirs`, `load_version` (and line 186); `selective.py:270`, `extract_efl.py:85`, `thesis_metric.py:51` | TSV + metadata.json | use the shared Python loader; version list = dirs with manifest |

Needs the Python package `zstandard` in efl/.venv (not present; Python >= 3.14 has it in the standard library).

### Using the deduplication
Key is (trace, status); CC flag is a label, not input to the algorithms.

| Consumer | Analyse each unique trace once with weight? | Exact? |
|---|---|---|
| Legacy EFL clustering, CC, best target | yes; duplicates have identical distances and never become anchors; first-occurrence strict `<` tie rule holds | exact for clusters/CC/targets |
| Legacy suspiciousness sums | weight multiplication vs repeated addition | mathematically exact, **not bit-identical**; default is expand by reference, optimise only the failing-target analysis (once per unique failing trace, then replicated) |
| Enhanced (n-gram, cf/cp/nf/np, Op2) | yes, integer counts with weights | exact and bit-identical |
| LM-CE / phase5 spectra and n-gram counts | yes, weights | exact |
| LM-CE cross-validation folds, sampling, leave-one-out | no | changes results unless folds are by trace group; keep per-test expansion (existing behaviour); grouping would be a separate, reported change |

First version: expansion by reference everywhere (bit-identical). Then measured optimisation per algorithm with the same output check. Gain: tcas 172x fewer traces, other Siemens 1.07-1.35x; D4J about none.

## 6. Test plan
1. Writer/reader round trip: random data plus edge cases (no tests, empty trace, one id, id 65535/65536, one very long trace, duplicate with T and F).
2. C++ and Python readers give equal (test_id, status, id sequence) on every fixture; sha256 mismatch, truncated file, wrong format, unknown encoding all raise.
3. Large fixture: streamed generated 200 M id trace, memory below 1.5x the id array.
4. One-time throwaway migration check (not shipped): convert all 132 Siemens v2 directories to v3; compare hash of id sequences; run legacy and enhanced, C++ and Python, on v2 (old code, saved outputs) and v3; every `analysis_summary.json` must be identical (paths excluded).
5. Evaluation tables before/after identical; phase5 `load_version` on three versions, identical arrays.
6. Instrumenter golden tests: one small bug per tool into v3, checked in as fixture.

Order: format module + tests, instrumenter writers, consumers in one change, migration check, delete v2 code and data.
