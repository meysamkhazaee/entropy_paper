# Pre-registration, addendum 10: fourth held-out set, "V3-new" (part A written 2026-12-24, before any trace of these bugs exists)

**Why.** All three held-out sets (V1-test, V2-fresh, BugsInPy) have been used and their results are known. A revised model may use them as development data,
but then needs bugs that nobody has looked at.

**Population** (`paper/v3new_population.json`, 237 bugs, Defects4J 3.0.1, all active bugs of the four projects never used so far):
Collections 28, JacksonDatabind 110, JacksonXml 6, Jsoup 93. No project occurs in Dev, V1-test, V2-fresh or BugsInPy.

**Data.** Same instrumenter, options, fault mapping and exclusion rules as V2-fresh. Bugs that fail to trace, have no failing test, no usable fault label or
no candidate point are excluded and listed.

**Rules.** The features of these bugs are loaded only after part B (methods, settings, hypotheses) and the frozen models are committed. Until then only
the number of finished traces and error messages of the tracing are looked at. The set is evaluated once and the result is reported whatever it is.

# Part B: methods and hypotheses (written 2026-12-24, before any feature of these bugs is computed)

**State of knowledge.** Tracing is under way; only counts of finished bugs, error messages and the summary line of a few traces (number of tests) were seen.
One repair of the instrumenter so far: test classes that the JDK cannot compile (JacksonDatabind's TestSOAP) are dropped if they hold no trigger test.
Development used Dev, V1-test, V2-fresh and BugsInPy (750 bugs, 25 projects), leave-one-project-out; summary in `results/lfpx_lopo.txt`.

**LFP-R** (`lfpx.py`, `lfpx_data.py`, `lfpx_frozen.json`). Conditional logit over the candidate points of a bug, as before, with 72 features (57 without names). Two targets:
- *location posterior*: trained on the faulty points; ranks lines (posterior summed per line).
- *reach posterior*: trained to maximise log E_pi[F1(T_e, CC tests)], where T_e are the passing tests that run point e. Used for CC detection.
- Decision: the set of tests with the highest expected F1 under the reach posterior, no threshold. May be empty.
New evidence: stack traces of the failing tests, spectra weighted by similarity to the failing runs, coverage by tests of the same class, ranks among methods.
**LFP-R-noname**: the same without identifier names. It keeps the grouping of tests into classes and the position of stack frames.

**Controls, trained on the same 750 bugs**: *LFP-1, retrained* (old features, threshold); *direct* (boosted trees that classify tests from CC labels of past bugs, same kind
of evidence; `lfpx_base.py`), with and without names. **Others, unchanged**: LFP-1 as frozen on 16 December, TriCoCo (released rule; also with tuned threshold), FPCC, Tech-I, Tech-II, coverage
similarity, every passing test, Ochiai, DStar. EVANS is not run (not reproduced, days of computing).

**Primary hypotheses** (two-sided Wilcoxon over bugs, Holm over the nine; ranks on the log scale):
1. LFP-R vs TriCoCo, per-bug F1. 2. LFP-R vs FPCC, F1. 3. LFP-R vs direct, F1 (does the route through the fault pay with equal information?).
4. LFP-R vs LFP-1 retrained, F1. 5. LFP-R vs Ochiai, rank. 6. LFP-R vs LFP-1 retrained, rank.
7. LFP-R-noname vs TriCoCo, F1. 8. LFP-R-noname vs FPCC, F1. 9. LFP-R-noname vs Ochiai, rank.
Secondary: pooled F1, bugs with and without CC tests, Top-k, results per project, the two mixed variants (location posterior with the F1 decision; reach posterior with a threshold).
Comparisons with TriCoCo use the bugs on which it finishes (four hours per bug).

**Rules.** `lfpx_eval.py build`, then `lfpx_eval.py run` once. Repairs only if something crashes, without touching models, thresholds or metrics. The result is reported whatever it is.

**Correction (2026-12-24, still before any feature of these bugs was computed).** The commit that added part B does not contain the model file it names:
the freeze script was cut off by a time limit. The file `lfpx_frozen.json` is added together with this paragraph. Methods, settings and hypotheses are unchanged.
SHA-256 of the direct classifiers (too large for the repository), `direct_frozen.pkl`: f37b64857da7c6d88e1f10a3b8dbf6164af14ff9fa0612b4466dcaf92b8f588b
