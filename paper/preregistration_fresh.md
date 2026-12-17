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

# Addendum 4: learned combinations of SBFL formulas (written 2026-12-17, before any of them is run on the fresh set)

State of knowledge: LFP, FPCC, TriCoCo, EVANS, Ochiai and DStar **have been evaluated on the fresh set and their results are known**.
No learned formula combination and no spectra-only LFP has been run there. Everything below is therefore **secondary**; the six primary
hypotheses of addendum 3 are unchanged. LFP itself is not changed.

Frozen: `experiments/method/lfp_learned_frozen.json` (trained on the 76 dev bugs), code `lfp_learned.py`, `lfp_learned_fresh.py` at
the commit that adds this text. Inputs: 30 formulas per line as -log rank (F) or min-max scaled (Fmm), with or without LFP's two name
features; learners: conditional logit, RankSVM, MLP. Regularisation: the value with the best dev mean rank of its family; the F logits are frozen
with both values (0.01, 0.1), because 0.01 was better in FL and 0.1 in CC detection. All frozen models are reported.

Secondary hypotheses (two-sided Wilcoxon over bugs, log rank for FL, Holm over the eleven):
- FL, with names: LFP vs F+names logit .01 / RankSVM / MLP. On dev these were ties. "On par" is claimed only if the 95 % bootstrap interval of the
  geometric mean rank ratio lies within [0.80, 1.25]; a non-significant p alone is not called equality.
- FL, without names: LFP-noname and LFP spectra-only vs F logit .01.
- CC, per-bug F1: the posterior of the plain formulas (F+names logit .1 and F logit .1) vs TriCoCo (released decision) and vs FPCC. This tests
  whether CC detection from a learned fault posterior works without LFP's features.
- CC, per-bug F1: LFP vs F+names logit .1; LFP-noname vs F logit .1.
Run once; a crash may be repaired only if the repair does not touch models, thresholds or metrics.

# Addendum 5: generative (Bayesian) fault posteriors (written 2026-12-17, before any of them is run on the fresh set)

State of knowledge: the fresh results of LFP, LFP-noname, LFP spectra-only ("spectra logit" of addendum 4), FPCC, TriCoCo, EVANS and Ochiai
**are known** (per-bug F1 0.512, 0.527, 0.520, 0.439, 0.342 for the first five). No generative posterior has been run there. Everything below is **secondary**.

Frozen: code `lfp_bayes.py`, `lfp_bayes_fresh.py` and thresholds `lfp_bayes_frozen.json` (chosen on the 76 dev bugs by LFP's criterion) at the
commit that adds this text. Models: `single` (one fault, uniform over points), `single classes` (uniform over classes), `multi` (several faults,
sampled). Each is reported with its dev threshold and with 0.5, the rule of JBI-FPPD. They are our transfer of the idea to tests, not the original tools.

Secondary hypotheses (two-sided Wilcoxon over bugs, log rank for FL, Holm over the eleven):
- CC, per-bug F1: LFP vs multi, multi at 0.5, single; LFP-noname vs multi; LFP spectra-only vs multi, single; multi vs TriCoCo (released decision).
- FL: LFP, LFP-noname and LFP spectra-only vs single; LFP spectra-only vs multi.

Reading fixed in advance: on dev, learning gave no CC gain when both sides see only spectra. "Learning the posterior improves CC detection" is claimed
as such only if LFP spectra-only beats both multi and single here after Holm. Otherwise the CC gain is attributed to the added evidence, not to
learning, whatever the result of full LFP. A non-significant difference is not called equality.
Run once; a crash may be repaired only if the repair does not touch models, thresholds or metrics.
