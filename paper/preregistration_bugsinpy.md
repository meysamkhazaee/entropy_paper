# Pre-registration, addendum 9: third held-out set, BugsInPy (written 2026-12-21)

**State of knowledge.** Both Defects4J held-out sets have been used and their results are known. No fault localization or CC detection method has
been run on any BugsInPy bug. A pilot of the tracing pipeline on a few bugs (cookiecutter 1-3, httpie 1, tqdm 1 and similar) printed test, event and CC counts
only. The question: do the frozen models, trained on 76 Java bugs, carry over to another benchmark and another language?

**Population.** BugsInPy (commit 11c5f1e), 244 bugs of 12 projects: ansible 18, black 23, cookiecutter 4, fastapi 16, httpie 5, luigi 33, sanic 5, scrapy 40,
thefuck 32, tornado 16, tqdm 9, youtube-dl 43. Left out before any run: pandas, matplotlib and spacy (compiled extensions, one build per bug), keras (TensorFlow,
training runs) and PySnooper (3 bugs; it uses the interpreter's trace hook itself).

**Data.** Same definitions as for Defects4J where Python allows it (`experiments/bugsinpy/`):
- Buggy version = buggy commit with the test files of the fix (as `bugsinpy-checkout`), plus data files that the fix added for its tests.
- Tests = test files of the project's own suite that load a modified source file; one process per file, no network. F = fails on the buggy and passes on the
  fixed version. P = passes on the buggy version. Everything else is excluded with a reason (skipped, no verdict, status differs in the traced run,
  more than 20 million events). Limits: 60 s per test, 180 s when traced, one hour per bug and run.
- Point = line on which a statement inside a function starts, all non-test files of the package. Code that runs at import has no point (in Java, class
  initialisers have points; this is a difference).
- Fault = points of the lines that the BugsInPy patch changes or removes, same mapping rules (exact, statement, method entry, block entry). Bugs whose fix only
  adds code, or changes only import-time code, have no label and are excluded, as on V2-fresh.
- A bug is excluded and listed if its environment cannot be built, no test fails on the buggy and passes on the fixed version, or no failing test executes a point.
- Names: the test module plays the part of the Java test class (`tests.test_utils::TestUtil.test_x`), `__init__` the part of `<init>`; parameters are replaced by an index.

**Methods**, all unchanged: LFP and LFP-noname (`lfp_frozen.json`, weights, standardisation and thresholds), names-only, FPCC-F1, Tech-I, Tech-II, coverage similarity,
"every passing test", Ochiai, DStar, TriCoCo (released decision and threshold tuned on Dev). EVANS is run only if time allows; it was not reproduced.

**Primary hypotheses**: the same six as before, two-sided Wilcoxon over bugs, Holm over the six, for LFP and LFP-noname each: (1) per-bug F1 vs FPCC-F1,
(2) per-bug F1 vs TriCoCo, released decision, (3) rank of the first faulty line vs Ochiai. A bug without CC tests counts 1 if nothing is predicted, else 0.
Comparisons with TriCoCo use the bugs on which it finishes (four hours per bug).
Secondary: pooled F1, Top-k, results per project, bugs with CC tests only.

**Rules.** The set is evaluated once. Repairs of the pipeline are allowed until the data set is complete, and only if they do not look at any method output. The result is
reported in the paper whatever it is. If a hypothesis fails here, the paper says so in the abstract or the limits, and no model is retrained for it.
