# Phase 0 Health Check

Date: 2026-12-02. Scope: git state of the five sub-repos, top-level repo setup, baseline test run, code graph. No source code was changed.

## Environment

| Tool | Version |
|---|---|
| OS / kernel | Ubuntu 24.04, Linux 6.8.0-151-generic |
| Python | 3.12.3 (efl venv at `efl/.venv`) |
| g++ | 13.3.0 |
| CMake | 4.5.0 (no ninja installed; Makefile generator used) |
| Java | OpenJDK 11.0.33.1 (`/usr/lib/jvm/java-11-openjdk-amd64`); JDK 8/17/21/25 also installed |
| Maven / Ant | not installed |
| git | 2.43.0 |
| graphify | 0.9.111 |

## Sub-repo git state

`git fetch origin` succeeded for all five repos (network OK). All are on `main`, level with `origin/main` (0 ahead / 0 behind), and every HEAD is contained in `origin/main`, so the submodule pointers can be cloned.

| Repo | HEAD | Last commit | Ahead/Behind | Uncommitted / untracked |
|---|---|---|---|---|
| efl | `dab5245` | 2026-11-25 "Add enhanced EFL mode (Python & C++), ..." | 0/0 | clean |
| siemens_instrumenter | `08a50b7` | 2026-11-25 "update gitignore" | 0/0 | clean (ignored: `input/siemens/`) |
| defects4j_instrumenter | `b29027a` | 2026-11-25 "hi meysam" | 0/0 | untracked: `.defects4j-3.0.1.zip.download-2q1_3bvp` (53 MB partial download); ignored: `defects4j-3.0.1.zip` (142 MB) |
| bugsinpy_instrumenter | `2784280` | 2026-11-25 "add code" | 0/0 | clean |
| growingbugs_instrumenter | `f64fdd7` | 2026-11-25 "commit code" | 0/0 | clean |

## Top-level repository

- `git init -b main` at the project root; the five repos are registered as submodules in place (`.gitmodules` uses the `git@github.com:meysamkhazaee/<name>.git` URLs).
- `.gitignore` excludes `docs/`, `work/`, `output/`, `.venv/`, build dirs, `*.zip` / `*.tar.gz` / `*.tgz`, graphify cache and intermediate files, and OS/editor junk.
- Staged, not committed: `.gitignore`, `.gitmodules`, `ROADMAP.md`, the five submodule entries, and this report.

## Test results

| Suite | Runner | Result |
|---|---|---|
| efl install | `scripts/install_all.sh` | OK. Python packages were installed in source mode (`.pth`) because `wheel` is missing from the venv; C++ release build succeeded. |
| efl Python core | `test_python.sh` (unittest) | 10/10 pass |
| efl C++ | `test_cpp.sh release` (ctest) | 1/1 pass |
| efl automation | `test_automation.sh` | 6/6 pass |
| efl evaluation | `test_evaluation.sh` | 9/9 pass |
| efl parity (inside test_all) | `parity_test.sh` | 2/2 datasets exactly equal |
| efl stage pipeline | `test_stage_pipeline.sh` | pass ("stage pipeline cache/parity/evaluation validation passed") |
| efl `test_all.sh` overall | | exit 0 |
| efl `parity_test.sh` (separate run) | | exit 0; invert_matrix_input and mosavian_example: Python and C++ outputs exactly equal |
| siemens_instrumenter | `python -m unittest discover -s tests` (no test_all.sh) | 6/6 pass |
| defects4j_instrumenter | `bash scripts/test_all.sh`, JAVA_HOME=JDK 11 | 17/17 pass |
| bugsinpy_instrumenter | `bash scripts/test_all.sh` | 5/5 pass |
| growingbugs_instrumenter | `bash scripts/test_all.sh` | 7/7 pass |

Total: 56 unit tests and 2 parity datasets. No failures and no skipped tests. The instrumenter suites ran with the efl venv Python.

## Notes and issues

1. The `scripts/*.sh` files in bugsinpy, defects4j and growingbugs have mode 664 (not executable). Running `./scripts/test_all.sh` fails with exit 126, so they were run with `bash`. Consider running `chmod +x` on them.
2. defects4j_instrumenter has a stale partial download, `.defects4j-3.0.1.zip.download-2q1_3bvp` (53 MB), left beside the complete `defects4j-3.0.1.zip`. It shows up as untracked content in the submodule. It is safe to delete, but it was left in place.
3. `[ERROR] simulated allocation failure` and the `ResourceWarning: unclosed file` lines in the automation log are expected output from `test_cpp_retry`; that test passes. The ResourceWarning points to an unclosed subprocess pipe in `pipeline/automation/src/efl_benchmark/runner.py:242`, which is a minor cleanup item.
4. `wheel` is missing from the venv, so editable installs fall back to source mode. This works and is supported by the installer.
5. Benchmark inputs are not tracked: Siemens input data (`siemens_instrumenter/input/siemens/`, about 320 MB) and the Defects4J zip are gitignored, so a fresh clone must fetch them again.

## Code graph

graphify (AST only, no LLM) was run over the code in `efl/` and `benchmarks_datasets/`, excluding docs, paper, venvs, build dirs, input data, sample CSVs and zips. The result is 191 code files, 1635 nodes, 4866 edges and 102 communities. Output is in `graphify-out/` (`graph.json`, `GRAPH_REPORT.md`, `graph.html`), and the exclude list is saved in `graphify-out/.graphify_build.json` so `graphify update .` will reuse it. Communities are not labelled (placeholder names).
