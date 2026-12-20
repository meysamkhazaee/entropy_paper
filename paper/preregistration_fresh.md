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

# Addendum 6: RQ3, one posterior or two steps (written 2026-12-18, before any two-step variant is run on the fresh set)

State of knowledge: the fresh ranks of LFP, LFP-noname, LFP spectra-only, Ochiai and DStar **are known**, and so is the CC detection of LFP there.
No treatment of detected CC tests (removal, down-weighting, relabelling) has been run on the fresh set. Everything below is **secondary**.
On dev, direct ranking beat "detect, treat, then Ochiai / DStar" but tied with "detect, treat, then the learned ranker".

Frozen: `experiments/method/lfp_rq3_frozen.json` (thresholds and re-trained rankers, dev only), code `lfp_rq3_fresh.py`, `lfp_control.py`,
`lfp_twostep.py` at the commit that adds this text. CC tests are detected with the frozen LFP models. All settings are reported, including
those that were poor on dev, TriCoCo and FPCC as detectors, and the true CC labels as a ceiling (descriptive only).

Secondary hypotheses (two-sided Wilcoxon over bugs on log rank, Holm over the ten):
- Route A, fixed formula: LFP direct vs LFP > remove > DStar and LFP > soft > DStar; the same two for LFP-noname. Relabelling is left out, because
  its dev threshold in the leave-one-project-out runs was "never treat".
- Route B, the same learned ranker on both sides: LFP direct vs remove at 0.9, soft, relabel at 0.9 (the best dev settings of each kind); the
  same three for spectra-only.

Reading fixed in advance, from the 95 % bootstrap interval of the geometric mean ratio rank(direct) / rank(two steps), margin [0.80, 1.25]:
- "One posterior serves both tasks, a separate CC step adds no relevant FL gain" is claimed only if the upper bound is at most 1.25 in all six route B
  comparisons. "Equivalent" needs the whole interval inside the margin. A non-significant p alone is not called equality.
- If a two-step variant of route B is significantly better after Holm, this is reported as such and the claim is dropped for that feature set.
- Route A alone does not support "two steps are worse", since it mixes the extra step with a weaker ranker.
The same table without Closure (the project shared with the training data) is reported next to it.
Run once; a crash may be repaired only if the repair does not touch models, thresholds or metrics.

# Addendum 7: frozen LFP on the Defects4J v1.2 test bugs (written 2026-12-20, before any LFP model is run on them)

State of knowledge: on these bugs the results of FPCC, TriCoCo, EVANS, the label-free baselines, Ochiai and DStar **are known** (303 bugs). **No LFP model
has been run on them**; only the LFP input files were built (110 files, no method output printed). LFP was designed after the competitors' test
results had been seen. The six projects are the ones LFP was trained on (other bugs of them), so this set says nothing about unseen projects.

Frozen, unchanged since addendum 3: `lfp_frozen.json` (LFP, LFP-noname; trained on the 76 dev bugs) and, since addendum 4, "spectra logit" of
`lfp_learned_frozen.json`. Three later ideas were developed on dev + fresh and rejected there, so nothing new is tested: joint training on fault and CC
labels (LFP-2), a learned decision stage (LFP-C), and training on dev + fresh instead of dev. Code: `lfp_test_eval.py` at the commit that adds this text.

Hypotheses, the same six as in addendum 3 (two-sided Wilcoxon over bugs, Holm over the six), for LFP and for LFP-noname:
1. per-bug F1 of CC detection vs FPCC-F1; 2. per-bug F1 vs TriCoCo (released decision); 3. rank of the first faulty line vs Ochiai (log rank).
Everything else is descriptive: spectra-only LFP, EVANS (our completion, not a faithful reproduction), the dev-threshold variants, pooled F1, per-project
tables, and F1 from averaged P and R per project as in the papers, next to the published numbers.

Bugs without LFP input (Mockito-15: its failing tests cover no candidate point) are left out of the main comparison and listed. Sensitivity analysis: they
count as "LFP predicts no CC test" in F1, and as the Ochiai rank in FL.
Run once; a crash may be repaired only if the repair does not touch models, thresholds or metrics. All outcomes are reported.
