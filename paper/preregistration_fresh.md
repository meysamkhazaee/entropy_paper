# Pre-registration addendum 2: fresh held-out set (written 2026-12-14, before any trace of these bugs exists)

Reason: the Defects4J v1.2 test split (306 bugs) has been used to evaluate FPCC and, after this note, TriCoCo /
EVANS on our traces. Any new method designed after seeing those results is evaluated on data nobody has looked at.

Population (paper/fresh_population.json, 229 bugs, Defects4J 3.0.1, not deprecated): Cli 39, Closure 134-176 (43),
Codec 18, Compress 47, Csv 16, Gson 18, JacksonCore 26, JxPath 22. Cli-12 was traced once in a pipeline pilot
(no method result computed on it); it stays in the set. Traces: same instrumenter, options and fault mapping as the
v1.2 run (relevant tests, relevant classes; fault = changed lines of the Defects4J patch plus labelled omissions,
where available). Bugs that fail to trace, have no failing test or no usable fault label are excluded and listed.

Protocol:
1. New methods are developed only on the Defects4J v1.2 dev split (82 bugs) and Siemens; hyper-parameters and
   decision rules are frozen in a file committed (or hashed) before the fresh features are first loaded.
2. On the fresh set every compared method (label-free baselines, FPCC frozen points, TriCoCo, EVANS with their
   dev-chosen thresholds, the new method) is run once, unchanged.
3. Primary: pooled micro F1 and per-bug F1 / MCC of CC detection (Wilcoxon over bugs, Holm); secondary: DStar /
   Ochiai MFR, Top-k under relabel and clean. Ground truth as before (passing test executing a faulty line).
