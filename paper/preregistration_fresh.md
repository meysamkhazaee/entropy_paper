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

# Addendum 3: LFP frozen (written 2026-12-16, before the fresh features are first loaded)

State of knowledge: the traces and feature files of the 229 fresh bugs exist (built 2026-12-15); no method has been
run on them and no label statistics have been looked at (only two rows of the Cli-1 test table were printed, to check the file format). The v1.2 test results of FPCC, TriCoCo and EVANS are known.
LFP was developed on the 76 eligible v1.2 dev bugs only (about 35 configurations tried, leave-one-project-out;
logs: experiments/method/results/lfp_dev_*.txt). Siemens was not used for it.

Frozen: `experiments/method/lfp_frozen.json` (weights, standardisation, tau), code `lfp.py`, `lfp_order.py`,
`lfp_eval.py` at the commit that adds this text.
- **LFP** (primary): spectra at point / method / file level, information gain, execution counts, name similarity.
- **LFP-noname** (co-primary): the same without names, plus execution-order features (recency, surprisal under a
  bigram model of the passing runs, transition spectra).
- **names-only**: control for the name signal. TriCoCo and EVANS: released decision (EVANS: our completion) and a
  threshold chosen on dev by the same criterion as LFP's tau (pooled + per-bug F1).

Primary hypotheses (two-sided Wilcoxon over bugs, Holm over the six), for LFP and for LFP-noname:
1. per-bug F1 of CC detection vs FPCC-F1; 2. per-bug F1 vs TriCoCo (released decision);
3. rank of the first faulty line vs Ochiai (posterior summed per line, tie-averaged).
A bug without CC tests counts F1 = 1 if nothing is predicted, else 0 (as in the authors' Evaluation.py).
Everything else is secondary. Failures of TriCoCo / EVANS (timeout, memory) are counted; comparisons with them use the
bugs where they finished. The run without them comes first, because they take much longer; nothing is changed in between.

Known threat, stated in advance: failing tests in Defects4J are usually written with the fix, so their names may hint
at the fault. Hence LFP-noname and names-only are reported next to LFP whatever the outcome.
