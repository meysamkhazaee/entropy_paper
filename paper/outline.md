# Paper outline (draft 1, 2026-12-17)

Plan for the paper: the claim, the research questions, the sections, and what still has to be run.
Numbers come from `WORKLOG.md` sections 3.4-3.6 and the result files named there.

## 1. The claim

**One sentence.** Finding the faulty line and finding the coincidentally correct (CC) tests are the same inference
problem, so one fault posterior, learned from past bugs, solves both better than methods built for either one.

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
| **RQ2** Fault localization | How well does LFP rank the faulty line compared with Ochiai, DStar and a learned combination of SBFL formulas? | fresh set, mean and median rank, Top-k | Ochiai and DStar done; **learned baseline missing** |
| **RQ3** One posterior or two steps | Is ranking by the posterior better than detecting CC tests first and then relabelling or removing them? | Ochiai and DStar after relabel / clean with the predictions of LFP, FPCC, TriCoCo, EVANS | Dev done, supports the claim (`WORKLOG.md` 3.7); **missing:** control with a learned ranker after the treatment, held-out run |
| **RQ4** Sources of evidence | What do spectra, execution order and name similarity each contribute? | dev ablation; LFP, LFP-noname and names-only on the fresh set | Done; order alone was not isolated on the fresh set |
| **RQ5** Generality and limits | Does LFP hold on projects absent from training, and on which bugs does it fail? | fresh set by project, number of failing tests, number of CC tests | Seen / unseen split done; rest missing |

RQ3 carries the claim of section 1. If the two-step variant turns out equally good, the claim must be weakened to
"one model is enough for both tasks".

### What we can say today

| Statement | Support |
|---|---|
| LFP and LFP-noname beat FPCC in per-bug F1 (0.512 and 0.527 vs 0.439) | primary, confirmed |
| Both beat Ochiai in the rank of the first faulty line (118.8 and 127.4 vs 155.7) | primary, confirmed |
| Both beat our re-implementation of TriCoCo in per-bug F1 (0.509 and 0.525 vs 0.342, 168 bugs) | primary, confirmed |
| The result does not need test names (LFP vs LFP-noname p = 0.70) | secondary |
| It holds without Closure, the only fresh project also used in training: F1 0.531 and 0.541 vs 0.477; rank 85.7 and 89.3 vs 97.5 | secondary, post hoc, `results/lfp_fresh/seen_unseen.txt` |

### What we must not say

- "Unsupervised" or "label-free": LFP is trained on labelled bugs of other projects.
- "Better than EVANS": its published results could not be reproduced.
- "Better CC detection" without naming the metric: pooled F1 (0.359 and 0.411) is below coverage similarity (0.540) and
  even below "every passing test is CC" (0.493).
- Anything about pure omission faults: 58 of 229 fresh bugs had no usable fault label, almost all for this reason.
- "Entropy improves fault localization".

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

## 5. Biggest risk: novelty against learned fault localization

Reviewers will compare LFP with methods that learn to combine suspiciousness scores: MULTRIC (ICSME 2014), FLUCCS,
DeepFL (ISSTA 2019) and CombineFL (TSE 2019). None of them is in `related_work_matrix.md` yet. Probabilistic FL is close as
well: BARINEL (ASE 2009) models faulty components that fail only intermittently, which is close to CC, and SmartFL
(TSE 2025) infers fault posteriors on Defects4J.

- Learning a ranking from spectra is therefore **not** new. The candidate novelty is deriving CC detection from the same
  learned posterior, and the evidence that this beats the two-step route.
- One quick search found no earlier work that does this. That is not enough to claim "first"; a systematic search and
  full-text reading of the six papers above are needed.

## 6. Work still needed, in order

| # | Work | For | Needed before submission? |
|---|---|---|---|
| 1 | Finish TriCoCo / EVANS on the fresh set; Holm over all six hypotheses | RQ1 | done 2026-12-17, all six confirmed |
| 2 | RQ3: learned ranker on spectra after the CC treatment (dev), then freeze and run RQ3 on held-out bugs | RQ3 | yes |
| 3 | Learned SBFL baseline: same training data, line-level formulas only (MULTRIC / FLUCCS style), tuned on dev | RQ2 | yes |
| 4 | Read and add learned and probabilistic FL papers to the related-work matrix; search for prior joint approaches | novelty | yes |
| 5 | Breakdown by number of failing tests and of CC tests; inspect the bugs that pull pooled F1 down | RQ5 | yes |
| 6 | Frozen LFP on the v1.2 test bugs, as a secondary result on the benchmark the competitors use | RQ1, RQ2 | recommended |
| 7 | Run time of LFP and the baselines | discussion | recommended |

Before items 2, 3 and 6 are run on held-out bugs, their settings are written down and committed, and they are reported as
secondary.

## 7. Open decisions for the owner

1. ~~Is the claim in section 1 the one the paper should stand on?~~ Approved by the owner on 2026-12-17.
2. Venue. `ROADMAP.md` names JSS or IST as tentative targets. They remain the realistic choice; TSE or TOSEM become
   plausible if RQ3 is clearly positive and LFP also beats the learned baseline.
3. Authors and affiliation.
