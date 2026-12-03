# Instrumenter correctness audit (Defects4J / BugsInPy / GrowingBugs)

Status: complete (within the limits of section 5). Read-only audit of copies in `work/audit/tools`; no code changed.
Paths: `D/`=`benchmarks_datasets/defects4j_instrumenter/`, `B/`=`bugsinpy_instrumenter/`, `G/`=`growingbugs_instrumenter/`.

## 1. Defects4J

| # | Sev | Where | Problem | Evidence | Fix |
|---|---|---|---|---|---|
| D1 | critical | `D/.../runner.py:364-380` (JAVA_TOOL_OPTIONS on whole `defects4j test`), agent in every JVM | The agent is also active in the Ant JVM that runs `compile.tests`. Time runs `ZoneInfoCompiler` in that JVM: `NoClassDefFoundError TraceRuntime`, so `defects4j test` dies and every test becomes `U` | Time-11: 8/8 tests `U`, no dataset; without agent the trigger fails as expected | Attach the agent only to the test JVM: compile once, then run JUnit directly with `cp.test`; never through Ant |
| D2 | critical | `D/.../patch.py:76-85` + `trace.py:64-72` | Insertion-only hunks give `faulty_lines=[]`: no ground truth; runner does not fail when the fault set is empty, all CC = 0 | see `data/audit_d4j_patch_classes.csv`: 246 of 854 bugs are pure omission, 12 more only touch braces/comments, 289 mixed | Candidate-line rule for insertions, explicit `fault_kind`, refuse/flag an empty fault set |
| D3 | critical | `D/.../runner.py:282-288,373-387` | Status comes from isolated per-method runs and is never compared with `tests.trigger` | Cli-12: `BugsTest::test13666` is F in isolation, passes in the suite run (`defects4j test -r`), i.e. an order-dependent test; F set != trigger set | Take the oracle from the benchmark (trigger set, `defects4j test -r`), trace separately, exclude on mismatch |
| D4 | major | `D/.../trace.py:75-88` | Exact line match only. Lines without a bytecode line entry (continuation lines, signatures, `else`, declarations) are dropped silently | code | AST-based statement mapping, record the rule per hunk |
| D5 | major | `D/.../runner.py:514-518`, `TestEnumerator.java:74-83` | `@Ignore`d methods and non-test `testX` helpers are enumerated; run of zero tests with rc 0 is `T` | code | Run the enumeration through JUnit, or parse the number of tests run |
| D6 | major | `D/.../commands.py:178-188` | On timeout only the perl child is killed; Ant/Java grandchildren keep running in the same worktree | code | `start_new_session=True` + `killpg` |
| D7 | minor | `trace.py:37` | Files of several JVMs are concatenated by mtime | code | One traced JVM |
| D8 | minor | `runner.py:281` / README | Cost about 4-5 s per test method (one Ant start per method) | Chart-25 5.0 s/test, Cli-12 3.9 s/test | Run JUnit directly |
| D9 | major | `D/.../trace.py:116-120` | No trace cap, the writer holds all tokens as Python strings | Math-19: 22 traces, 671 M events, longest 176.9 M, 3.26 GB raw; Lang-9 370 M; Csv-9 34.9 M | stream, integer ids, a documented cap that excludes with a reason |
| D10 | major | `trace.py`/`runner.py` ("empty_trace") | Tests that execute no instrumented class are excluded (passing count np is distorted) | Lang-1 85/173, Lang-9 52/165, Math-5 35 passing, Math-19 3/25 | policy decision; keep with an empty trace or record count |
| D11 | major | method filter in `runner.py:282-288` | `@RunWith(Parameterized)` classes: the method filter finds no test, result F with empty trace, test is lost | Csv-9 2 tests, Math-5 19 tests (FastCosine/FastSineTransformerTest) | run by class or through JUnit descriptions |
| D12 | minor | runner/CLI | `validate_fixed` is False by default and hardcoded in `run_defects4j`; CLI default selection `all` but README says `relevant`; only `source_dirs[0]` goes to the source map; per-test cache is keyed on the bug, not on scope | code | |

### Empirical (Defects4J 3.0.1, Java 11, `relevant`, limit 400; Closure limit 60)

| Bug | tests | F / CC / clean pass | fault points | F == trigger | wall s | s/test | events, longest | traces gz |
|---|---|---|---|---|---|---|---|---|
| Chart-25 | 9 | 4/1/4 | 2 (2 of 6 hunks) | yes | 92 | 5.0 | | 51.8 KB |
| Chart-8 | 23 | 1/2/20 | mapped | yes | 121 | 2.9 | | 0.5 KB |
| Cli-12 | 36 | 4/5/26 | mapped | **no**: +`BugsTest::test13666` | 175 | 3.9 | | 2.3 KB |
| Csv-9 | 111 (106 included) | 1/0/105 | 0 (omission) | **no**: +2 parameterized | 410 | 3.4 | 34.9 M, 34.85 M | 1.66 MB |
| Lang-1 | 173 (85 empty) | 1/3/84 | mapped | yes | about 632 | 3.65 | | 2.4 KB |
| Lang-9 | 165 (52 empty) | CC = 0 | 0 (omission) | yes | about 1008 | 6.1 | 370 M | 22.1 MB |
| Math-5 | 257 | 1/0/202; 35 empty T | 1 | **no**: +19 parameterized F | 819 | 5.3 | 0.68 M, 202 223 | 15 KB |
| Math-19 | 25 | CC = 0 | 0 (omission) | yes | 519 | 11.1 | 671 M, 176.9 M | 45.7 MB |
| Closure-20 | 60 of the relevant set | 1/0/59 | 1 | yes | 1212 | 29.3 (4 parallel bugs) | 6.07 M, 286 481 | 1.81 MB |
| Time-11 | 8 | all U | - | **no dataset** (D1) | 66 | - | - | - |

- F set vs trigger set: 10 bugs run, 9 produced data; equal in 6, different in 3 (Cli-12 1 extra, Csv-9 2 extra, Math-5 19 extra), no missing trigger test in the 9. Total 22 extra F; only 1 (Cli-12) is included in the dataset, the other 21 have an empty trace and are dropped. Time-11 fails completely.
- Where a fault point exists (6 bugs) every mapped point is executed by at least one failing test and labels are internally consistent with the mapped points. Coverage cross-check with Cobertura (Cli-12, Chart-8): 10/10 agree.
- Ground truth by patch shape (854 bugs): 246 pure insertion, 12 effectively insertion, so 258 (30 %) have no ground truth; 289 mixed (some hunks lost); 307 all explicit. 553 multi-hunk, 127 multi-file, 1588 of 3047 hunks are insertions (`data/audit_d4j_patch_classes.csv`).
- Lang-1 and Lang-9 were resumed after an interruption, so their wall time is the sum of the recorded test times.

## 2. BugsInPy

| # | Sev | Where | Problem | Evidence | Fix |
|---|---|---|---|---|---|
| B1 | critical | `B/.../runner.py:266-274` | Any non-zero exit code except pytest 5 is `F`: pytest 2/3/4 (collection, internal, usage errors), missing pytest, import errors | PySnooper-1 all tests: 29/29 `F` rc 4 (missing module `python_toolbox`; in a repaired env 29/29 pass). thefuck-2: 18/18 `F` rc 3 (here the internal error came from the pytest I injected through PYTHONPATH; the labelling is still wrong) | Use junit-xml per test; only "failed" = F; errors = U |
| B2 | critical | `B/.../patch.py:91-106`, `trace.py` suffix match | Diff covers the whole worktree incl. `build/lib` created by setup; suffix match turns it into "every line is faulty" | PySnooper-1: 614/614 predicates faulty; PySnooper-3: 340/340 faulty, 3/3 passing tests CC | Use `bug_patch.txt` / `git diff` of tracked files only; exact path match |
| B3 | critical | `B/.../trace.py` fallback `preceding[-1]` | Nearest preceding point, any function (same class as the Siemens bug); `def`/decorator/comment lines map to a neighbour | code; GrowingBugs has the same function | AST enclosing-statement rule |
| B4 | critical | `patch.py` | Insertion hunks have no fault lines (as D2) | code | as D2 |
| B5 | critical | `B/.../py_tracer/sitecustomize.py:72-108` | `sys.settrace` is replaced by programs that trace themselves (PySnooper); trace truncated | PySnooper-3: failing test has 51 events, true fault line 26 not in trace | `sys.monitoring` (3.12) or a C/AST-injection tracer |
| B6 | major | `B/.../runner.py:125` | On a checkout cache hit the function returns the parent instead of `<dest>/<project>` | 2nd run: wrong worktree, system Python used | return the nested root in both branches |
| B7 | major | `runner.py:369-381` / bug.info | `python_version` and `pythonpath` of bug.info ignored; pytest not installed; env = whatever `python3` is | PySnooper-1 has no pytest in env | uv/pyenv per bug, install pytest, set PYTHONPATH |
| B8 | major | `metadata.py:72-82` + `test_discovery.py:82-101` | unittest targets and enumerated ids are not unified: duplicates | youtube-dl-1: `test_match_str` is both T1 and T67 (2 F instead of 1) | normalise ids |
| B9 | major | `test_discovery.py:22-41` | parametrised tests are one test; a passing variant is hidden by a failing one | thefuck-2: 1 of 31 cases fails, whole function is F | collect with pytest `--collect-only` |
| B10 | major | `runner.py:401` | `trigger_tests = tests[:5]` is not the trigger set; oracle never compared with run_test.sh | code | read run_test.sh targets |
| B11 | major | `test_discovery.py:90-97` | `relevant` = only the bug's test file | PySnooper-1 has 1 test | coverage-based relevant set |
| B12 | major | BugsInPy `bugsinpy-compile` | It appends PYTHONPATH to `~/.bashrc` of the user | script source (audit ran with HOME redirected) | run with a private HOME |

CC spot check (thefuck-2, coverage.py as reference): the 2 tests labelled CC execute the faulty statement (line 120 group), 2 sampled non-CC tests do not. OK. The CC label depends on the machine PATH (trace length 18 991).

Other BugsInPy notes: buffered events are duplicated across `fork`; `ast_scanner.py:125-131` does not map `def`/decorator lines; files with SyntaxError are skipped silently; runtime line events on continuation lines are dropped; `lstrip("./")` strips characters, not a prefix; nested test classes and inherited tests are not found; the thefuck trace depends on the machine PATH (nondeterministic).

### Empirical (Python 3.8.20 from uv; the Python 3.7 in bug.info is not available from uv)

| Bug | tests | F / CC / pass | fault points | events, longest | gz | s | note |
|---|---|---|---|---|---|---|---|
| thefuck-2 | 18 | 1/2/15 | | 24 024, 18 991 | 1.9 KB | 29 | trigger is 1 of 31 parametrised cases |
| youtube-dl-1 | 80 | 2 (duplicate id)/0/78 | 1 of 40 255 | 876 037, 20 704 | 1.6 MB | 196 | real failing test: 1 |
| PySnooper-3 | 5 | CC = all passing (3/3) | 340/340 | 51 in failing test | 0.2 KB | | B2, B5 |
| PySnooper-1 | 29 after repair | no failing test | 614/614 | | | | does not reproduce in this UTF-8 environment; not a tool defect by itself |

Only 3 projects were tried and none gives a correct result without repair; the BugsInPy tool needs the largest rewrite.

## 3. GrowingBugs

Near copy of the Defects4J tool: D2, D3, D5-D12 apply from the code (D1 could not be tested for Time). Additional:

| # | Sev | Where | Problem | Evidence | Fix |
|---|---|---|---|---|---|
| G1 | critical | `G/.../trace.py:116` | Nearest preceding point fallback, any method. The result depends on luck | Cli-2 line 309 (`}`) -> point of line 308, the implicit return: spurious fault point. Csv-17: 13/13 continuation-line hunks do land on the right `return` statement | AST statement mapping (exact -> enclosing statement only), record rule |
| G2 | critical | `commands.py` timeout + no cap (D6, D9) | Infinite-loop bug: the 300 s timeout leaves Java running and one raw trace reached 13.2 GB while being merged | Cli-41 (the benchmark trigger fails by OutOfMemoryError) | process-group kill, size cap; mark bug unusable or use a cap policy |
| G3 | minor | `java-agent/build` | Agent is built in a shared directory inside the tool; parallel first runs race | code | build in the work dir with a lock |
| G4 | major | result path | Sub-project not in the path: two sub-projects of the same bug id collide | code | add it to the path and key |
| G5 | - | setup | Full framework not set up here | GitHub repo 5.7 GB, projects 7.4 GB, `repos.sh` git-clones hundreds of repositories, Maven absent | Docker image or user-local Maven (decision) |

### Empirical (minimal framework: Cli + Csv, Java 8; each bug run once, alone in its checkout)

| Bug | tests | F / CC / clean pass | fault points | F == trigger | wall s | s/test | events, longest | gz |
|---|---|---|---|---|---|---|---|---|
| Cli-2 | 69 (2 empty) | 2/13/52 | 2 (1 spurious, G1) | **no**: +`BugsTest::test13666` (as D4J Cli-12) | 208 | 2.7 | 56 219, 3 477 | 4.9 KB |
| Cli-50 | 51 | 2/12/37 | 2 | yes | 173 | 2.9 | 20 638, 3 568 | 3.3 KB |
| Cli-51 | 305 (1 empty) | 5/150/149 | 4 points (2 of 7 hunks mapped, 5 are insertions) | **no**: +`BugsTest::test13666` | 610 | 1.9 | 140 033, 4 357 | 15.5 KB |
| Csv-17 | 192 (20 excluded) | 2/166/4 | 13 | **no**: +2 parameterized (excluded) | 449 | 2.2 | 14.87 M, 14.80 M | 0.94 MB |
| Cli-41 | aborted | | | | | | 13.2 GB raw | |

F == trigger in 1 of 4; no trigger test missing. Fault points executed by at least one failing test: Cli-2 2/2, Cli-50 2/2, Cli-51 1/4, Csv-17 9/13. Cli-51 and Csv-17 CC is inflated by multi-location faults: the faulty statements of unrelated locations are executed by passing tests. That is inherent to the any-location CC definition, and is a definition decision, not a labelling bug.

## 4. Fixes in order

1. One shared Java core: JUnit runner in one JVM per test class, agent only in it (D1, D3, D8, D11), oracle = trigger set + whole-suite status, mismatch -> excluded with reason.
2. Shared patch/AST mapping module (D2, D4, B3, B4, G1) with rule per hunk and omission candidates.
3. Failure classes: only assertion/exception test failures are F; errors, timeouts, collection problems are U (B1).
4. Process-group kill, trace cap, integer streaming (D6, D9, G2).
5. BugsInPy: own runner rewrite (B1, B2, B5-B12).

## 5. Limits and honesty notes

- Sample: 10 D4J, 4 (+1 aborted) GrowingBugs, 4 BugsInPy bugs. Rates are not estimates for the whole benchmarks, except the static patch table. Lang-1/Lang-9/Math/Csv used `--tests 400` and Closure 60.
- My own mistakes, corrected: an earlier GrowingBugs batch was started twice in the same checkouts (Cli-2, Cli-51, Csv-17 ran concurrently). Its output was discarded, including a spurious `U`; all four bugs were re-run once each and only those numbers are in this file. The first BugsInPy runs had harness faults of mine (PYTHONPATH pytest injection, symlinked checkouts); see B1.
- GrowingBugs Cli-41 ran once in the first batch, in its own checkout; G2 stands on it, but the first GrowingBugs batch shared the machine with other jobs and it was not repeated.
- Timings were taken with other jobs on the machine.
- The GrowingBugs coverage cross-check was not done; spot checks of CC exist for D4J (10 tests) and thefuck-2 (4) only.
