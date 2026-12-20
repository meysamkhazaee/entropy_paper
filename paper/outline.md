# Paper outline (draft 1, 2026-12-17)

Plan for the paper: the claim, the research questions, the sections, and what still has to be run.
Numbers come from `WORKLOG.md` sections 3.4-3.6 and the result files named there.

## 1. The claim

**One sentence.** Finding the faulty line and finding the coincidentally correct (CC) tests are the same inference
problem, so one fault posterior, learned from past bugs, solves both better than methods built for either one.

**Status after the RQ3 control (2026-12-17).** The sentence above still stands: LFP beats FPCC and TriCoCo in per-bug F1 and Ochiai
in rank. What does *not* stand is "one step is better than two". With the same learned ranker on both sides there is no
measurable difference (`WORKLOG.md` 3.7). Proposed wording: one learned posterior serves both tasks, and a separate
CC-detection step adds no measurable localization gain. The owner agreed on 2026-12-17.

**Status after the learned baselines (2026-12-17, dev).** LFP ties in localization with a learned combination of SBFL formulas that
also gets the name features (`WORKLOG.md` 3.8). Localization can therefore not be the main contribution. Proposed order:
(1) CC detection derived from a learned fault posterior, which works with LFP's features and with plain formulas;
(2) localization on par with learned combinations from the same model; (3) no separate CC step needed. The owner agreed on 2026-12-17.

**Status after the frozen run on the fresh set (2026-12-17, secondary).** The order stays. Contribution (1) is supported: posteriors of plain
formulas beat TriCoCo and FPCC. Contribution (2) became stronger: LFP ranks better than the learned combinations with names
(15-18 % lower rank, 10-13 % without Closure), although dev showed a tie. Both must be reported (`WORKLOG.md` 3.9).

**Argument**
1. A passing test is CC exactly when it executes a faulty line. If we knew where the fault is, CC detection would be trivial.
2. Existing work goes the other way: first classify the tests, then relabel or remove them, then rank lines. Errors of the
   first step damage the second.
3. LFP estimates, for each program point, the probability that it is faulty. Summed over the points of a line, this ranks
   lines. Summed over the points a test executes, it is the probability that the test is CC.
4. The weights are learned on labelled bugs of earlier projects. The target bug needs no fault or CC label.

**Working titles**
- One Posterior, Two Tasks: Joint Fault Localization and Coincidental Correctness Detection
- Learning Where the Fault Is to Find the Tests That Miss It

"Entropy" is left out of the title on purpose. Information gain adds nothing in the ablation, and surprisal is only one
of the order features in LFP-noname.

## 2. Research questions

| RQ | Question | Evidence | Status |
|---|---|---|---|
| **RQ1** CC detection | How well does LFP detect CC tests compared with label-free heuristics, FPCC, TriCoCo and EVANS? | fresh set, per-bug and pooled F1, precision, recall | Done |
| **RQ2** Fault localization | How well does LFP rank the faulty line compared with Ochiai, DStar and a learned combination of SBFL formulas? | fresh set, mean and median rank, Top-k | Done; learned baselines as a secondary result (tie on dev, LFP better on the fresh set) |
| **RQ3** One posterior or two steps | Is ranking by the posterior better than detecting CC tests first and then relabelling or removing them? | Ochiai and DStar after relabel / clean with the predictions of LFP, FPCC, TriCoCo, EVANS | Dev done: direct beats two steps with Ochiai / DStar, but **ties** with two steps when both use the learned ranker (`WORKLOG.md` 3.7). **Fresh (secondary, 2026-12-18): same picture, equivalent within [0.80, 1.25] in all six comparisons with the learned ranker (3.13)** |
| **RQ4** Sources of evidence | What do spectra, execution order and name similarity each contribute? | dev ablation; LFP, LFP-noname and names-only on the fresh set | Done; order alone was not isolated on the fresh set |
| **RQ5** Generality and limits | Does LFP hold on projects absent from training, and on which bugs does it fail? | fresh set by project, number of failing tests, number of CC tests | **Done 2026-12-19** (WORKLOG 3.14): fails on bugs without CC tests and on huge Closure bugs; beats TriCoCo elsewhere |

RQ3 was meant to carry the claim of section 1. The two-step variant turned out equally good on dev, so the claim becomes
"one model is enough for both tasks".

### What we can say today

| Statement | Support |
|---|---|
| LFP and LFP-noname beat FPCC in per-bug F1 (0.512 and 0.527 vs 0.439) | primary, confirmed |
| Both beat Ochiai in the rank of the first faulty line (118.8 and 127.4 vs 155.7) | primary, confirmed |
| Both beat our re-implementation of TriCoCo in per-bug F1 (0.509 and 0.525 vs 0.342, 168 bugs) | primary, confirmed |
| The result does not need test names (LFP vs LFP-noname p = 0.70) | secondary |
| A posterior learned from 30 plain formulas also beats TriCoCo in per-bug F1 (0.503 with names, 0.493 without, vs 0.342, 168 bugs) | secondary, Holm |
| LFP ranks better than learned formula combinations that get the names (118.8 vs 132.2-150.1) | secondary, Holm; tie on dev |
| It holds without Closure, the only fresh project also used in training: F1 0.531 and 0.541 vs 0.477; rank 85.7 and 89.3 vs 97.5 | secondary, post hoc, `results/lfp_fresh/seen_unseen.txt` |

### What we must not say

- "Unsupervised" or "label-free": LFP is trained on labelled bugs of other projects.
- "Better than EVANS": its published results could not be reproduced.
- "Better CC detection" without naming the metric: pooled F1 (0.359 and 0.411) is below coverage similarity (0.540) and
  even below "every passing test is CC" (0.493).
- Anything about pure omission faults: 58 of 229 fresh bugs had no usable fault label, almost all for this reason.
- "Entropy improves fault localization".
- "LFP localizes better than MULTRIC / FLUCCS / CombineFL": we compared with our own learned combinations of 30 formulas, not with those tools.
- That this comparison was a primary hypothesis, or that it was clear throughout: on dev it was a tie.
- "LFP's features improve CC detection over plain formulas": the difference is not significant.

## 3. Sections

Page numbers assume about 25 single-column journal pages and are a guide only.

| # | Section | Content | Pages |
|---|---|---|---|
| 1 | Introduction | CC in one small example; the two-step habit and its weakness; the idea; contributions | 2 |
| 2 | Background | Spectra, Ochiai and DStar, CC definition (strong vs weak), notation | 1.5 |
| 3 | Motivation | Relabelling helps only when precision is near 100 %; on v1.2 no CC method improved Ochiai (interim) | 1.5 |
| 4 | Approach | Posterior, the two sums, features in four groups, training by conditional logit, threshold, worked example | 5 |
| 5 | Study design | RQs, data and splits, ground truth, baselines, metrics, statistics, freeze and one-shot protocol | 4 |
| 6 | Results | One subsection per RQ, each ending with a one-sentence answer | 6 |
| 7 | Discussion | Why pooled and per-bug F1 disagree; when to use LFP-noname; cost; failure cases | 2 |
| 8 | Threats to validity | Section 4 below | 1 |
| 9 | Related work | CC detection; SBFL; learned FL; probabilistic FL | 2 |
| 10 | Conclusion and data availability | Replication package: code, frozen model, per-bug results | 0.5 |

**Contributions, as they would appear in the introduction**
1. A formulation that derives line ranking and CC detection from one fault posterior.
2. LFP, a small, interpretable linear model of that posterior, with a variant that uses no names.
3. A pre-registered, one-shot evaluation on 171 Defects4J v2 bugs not used in development.
4. Re-implementations of TriCoCo and EVANS on common traces, with a check against their published numbers.

**Main figures and tables**
- Fig. 1: example program, one posterior feeding both outputs. Fig. 2: pipeline. Fig. 3: per-bug F1 differences.
- Table 1: data and exclusions. Table 2: RQ1. Table 3: RQ2. Table 4: RQ3. Table 5: ablation.

**Left out:** the flaky-test study and the Siemens attempts with n-gram clustering, PU learning and transformers. They do
not support the claim. The n-gram result may get one paragraph in the motivation.

## 4. Threats to state openly

- **Names.** Defects4J failing tests are usually written with the fix, so names may hint at the fault. Answer:
  LFP-noname is co-primary and names-only is a control.
- **Labels.** Training needs labelled bugs. Answer: results on projects absent from training.
- **Selection.** Omission faults are excluded; about 35 configurations were tried on 76 dev bugs. Answer: frozen model,
  separate fresh set.
- **Re-implementation.** EVANS was not reproduced; TriCoCo and EVANS time out on some large Closure bugs. Answer: published
  numbers next to ours, and failure counts.
- **Knowledge of the data.** Baselines added from now on run on a fresh set whose LFP results are known. Answer: tune them
  on dev only and label them as added later.

### EVANS: plan that does not depend on the authors (decided 2026-12-17)

The owner asked to plan as if the authors share nothing. The paper then works like this:

- No hypothesis and no contribution depends on EVANS. TriCoCo, whose re-implementation is credible, is the main competitor.
- EVANS appears in the tables as "EVANS (our re-implementation)", next to its published numbers, with the caveat in the caption.
- We explain the gap instead of hiding it. The artifact has a data sample for Chart only, no decision rule, and an empty
  `self_supervised_model.py`. The bug list shipped with it does not explain the gap (`results/sota_ccinfo.txt`). Even the best
  threshold per bug, chosen with the true labels, gives 64.0 against the published 68.2.
- **Replacement for the missing data:** the GZoltar coverage of the Defects4J v1.2 faults is public at
  http://fault-localization.cs.washington.edu/data, in the `matrix` / `spectra` format both artifacts read. The TriCoCo readme
  names this project as its data source; that EVANS used it too is likely but not stated. Running EVANS, TriCoCo and FPCC on
  it removes "your traces differ" as an explanation. LFP can run there only without order features.

Text for the threats section (the last sentence only if it is true at submission):

> We could not reproduce the published results of EVANS. The public artifact contains neither the decision threshold nor
> the progressive fine-tuning step, and provides coverage data for a sample of one project only. We completed the missing
> steps from the paper and report the results as our re-implementation, next to the published values. We therefore draw no
> conclusion about the relative merit of EVANS. [We contacted the authors on DATE and had received no answer by DATE.]

## 5. Biggest risk: novelty against learned fault localization

Reviewers will compare LFP with methods that learn to combine suspiciousness scores: MULTRIC (ICSME 2014), FLUCCS,
DeepFL (ISSTA 2019) and CombineFL (TSE 2019). None of them is in `related_work_matrix.md` yet. Probabilistic FL is close as
well: BARINEL (ASE 2009) models faulty components that fail only intermittently, which is close to CC, and SmartFL
(TSE 2025) infers fault posteriors on Defects4J.

- Learning a ranking from spectra is therefore **not** new. The candidate novelty is deriving CC detection from the same
  learned posterior, and the evidence that a separate CC step is then unnecessary.
- One quick search found no earlier work that does this. That is not enough to claim "first"; a systematic search and
  full-text reading of the six papers above are needed.

**Result of the first targeted search (2026-12-17; `related_work_matrix.md`, section D).** The core idea is less new than assumed. JBI-FPPD
(public repository since November 2026, for software product lines) also infers a fault posterior first and derives the false-pass decision
from it. Narrower claim, agreed by the owner on 2026-12-17:

> We show that a fault posterior learned from past bugs detects coincidentally correct *tests*, whichever ranker produces it, and does so better
> than TriCoCo, a detector trained on the tests themselves.

JBI-FPPD must be cited as the closest work. Because its model needs only coverage and outcomes, a test-level adaptation is a natural label-free
baseline and answers the question "why learn the posterior?".

## 6. Work still needed, in order

| # | Work | For | Needed before submission? |
|---|---|---|---|
| 1 | Finish TriCoCo / EVANS on the fresh set; Holm over all six hypotheses | RQ1 | done 2026-12-17, all six confirmed |
| 2 | RQ3: freeze the comparison and run it on held-out bugs: **done 2026-12-18** (WORKLOG 3.13) | RQ3 | done |
| 3 | Learned SBFL baselines, frozen, on the fresh set as a secondary result, for FL and CC | RQ1, RQ2 | done 2026-12-17 |
| 4 | Related work: first search done 2026-12-17; full texts and citation search missing | novelty | yes |
| 4b | Test-level adaptation of a generative fault posterior (JBI-FPPD / BARINEL style) as a baseline: **done 2026-12-17** (dev: LFP better, but not in CC with spectra alone; fresh, secondary: LFP better in both tasks, also with spectra alone; WORKLOG 3.11, 3.12). Report both sets and the result without Closure | novelty, RQ1 | done |
| 5 | Breakdown by number of failing tests and of CC tests; inspect the bugs that pull pooled F1 down: **done 2026-12-19** (WORKLOG 3.14) | RQ5 | done |
| 6 | Frozen LFP on the v1.2 test bugs: **done 2026-12-20**, all six hypotheses confirmed (WORKLOG 3.18). Main result next to the fresh set; the public-coverage comparison (3.15) supports FPCC vs TriCoCo | RQ1, RQ2 | done |
| 7 | English draft 1: **written 2026-12-20**, `paper/draft.md`; open points are marked TODO and C there | all | done |
| 7 | Run time of LFP and the baselines | discussion | recommended |

Before items 2 and 6 are run on held-out bugs, their settings are written down and committed, and they are reported as
secondary.

## 7. Open decisions for the owner

1. ~~Is the claim in section 1 the one the paper should stand on?~~ Approved by the owner on 2026-12-17.
2. Venue. `ROADMAP.md` names JSS or IST as tentative targets. They remain the realistic choice; TSE or TOSEM become
   plausible if RQ3 is clearly positive and LFP also beats the learned baseline.
3. Authors and affiliation.
