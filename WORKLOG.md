# Work log

What was done, why, what came out and where it is, so that another person or agent can continue.
**Rule: every piece of work adds an entry to the change log at the end (newest last), in the same commit as the work.**
Numbers here are copied from the result files named next to them; those files are the authority.

## 1. Start here

**Goal.** Turn the M.Sc. thesis "Entropy-based Fault Localization" (EFL) into a Q1 software-engineering journal paper.
The owner wants a method that really improves on related work, not a purely empirical or negative-result paper.

**Problem.** Coincidental correctness (CC): a passing test that executes a faulty line. Task 1 is to detect CC tests
without CC labels on the target bug. Task 2 is fault localization (FL): rank the faulty line high.

**Where we stand.** See the last entries of the change log for the current state. In short:

| Line of work | Outcome |
|---|---|
| EFL of the thesis (n-gram cross-entropy + clustering) | On Siemens about as good as "every passing test is CC"; order information does not help CC detection |
| FPCC (coverage-based fault posterior, label-free) | Better than TriCoCo on our traces (v1.2 test); no FL gain |
| Flaky tests (sequence models) | Beats published baselines in part, never beats the stack trace |
| **LFP-R (revised LFP)**, current method | On V3-new better than TriCoCo, FPCC, a direct classifier (CC) and Ochiai (FL); gain over LFP and CC detection without names not confirmed (3.21, 3.22). On 70 omission bugs (3.23) also better than LFP in ranking, not in CC detection |
| **LFP (learned fault posterior)**, first version | Confirmed on the fresh set (3.6) and on the v1.2 test bugs (3.18): better than TriCoCo and FPCC in per-bug CC F1 and better than Ochiai in FL, also without names. Pooled F1 is best on v1.2 test but below simple baselines on the fresh set. On Python bugs (3.20) LFP holds in all three hypotheses; without names only the ranking gain holds |

**Working rules of the owner**
- Answer in Persian. Commit only when asked; one-line commit messages; no AI attribution or co-author lines.
- Use `graphify query "<question>" --budget 1500` before broad code search; `graphify update .` after larger changes.
- Heavy jobs must not bring the machine down: run them inside the capped slice (section 4).
- Never tune on test data. New ideas: develop on dev, freeze and commit, then evaluate once.

## 2. Data and splits

| Set | Bugs | Use | Location (not in git) |
|---|---|---|---|
| Siemens | 127 versions | development | `work/v3/siemens`, features in `work/method/features*` |
| Defects4J v1.2 dev | 77 (76 eligible) | development, tuning | `work/d4j/results`, `work/method/features_full` |
| Defects4J v1.2 test | 311 (306 eligible) | **used** for FPCC, TriCoCo, EVANS; not a clean test set any more | same |
| Fresh: Defects4J v2 | 229 (171 eligible) | **used once** for LFP on 2026-12-16, rules in `paper/preregistration_fresh.md`; a further method needs other held-out data | `work/d4j_v2`, `work/method/features_fresh` |
| BugsInPy (Python) | 231 traced (198 eligible) | **used once** for LFP on 2026-12-21, rules in `paper/preregistration_bugsinpy.md` | `work/bugsinpy`, `work/method/features_bugsinpy` |
| V3-new: Defects4J, 4 further projects | 237 traced (155 eligible) | **used once** for LFP-R on 2026-12-24, rules in `paper/preregistration_v3new.md`; all sets are now used | `work/d4j_v3`, `work/method/features_v3new` |
| Omission bugs: excluded from V3-new (70) and V2-fresh (56) | 126 | **used once** for LFP-R on 2026-12-29, rules in `paper/preregistration_omission.md` | `work/method/features_omission`, `work/method/lfpx/omission` |
| Flaky tests (IDoFT) | ID: 27 test fixes; OD: 19 test fixes | secondary study, **used** | `work/flaky` |

`work/` and `docs/` are gitignored: a fresh clone has the code, protocols and summary tables, not the traces.

## 3. What was done (chat of 6-16 December 2026)

### 3.0 Before this chat (2-5 December)
Repo with five submodules, related-work matrix, Siemens and Defects4J traces in the own v3 format, FPCC and its
pre-registered evaluation. Reports: `reports/phase0_health.md`, `phase2_siemens.md`, `phase2_defects4j.md`,
`phase5_prototype.md`, `phase5_method.md`, `instrumenter_audit.md`, `storage_study.md`. Roadmap: `ROADMAP.md`.

### 3.1 EFL end to end on two small programs (6 Dec)
tcas and schedule, 50 versions, basic and enhanced EFL, N = 1..10 (`work/sample2/results_by_N.md`).
- Best: enhanced, N = 1: CC F1 0.80 ("all passing tests are CC" gives 0.79), MCC 0.54. FL equals Ochiai (mean rank 6.89).
- Larger N is worse: F1 0.80 (N=1), 0.68 (N=5), 0.63 (N=10).
- Reason: being CC is a coverage property ("was the faulty line executed?"), so order adds noise.

### 3.2 Attempts to improve CC detection on Siemens (6 Dec): all negative
| Idea | Code | Result |
|---|---|---|
| EFL + FPCC, soft weights | `combine.py` | no gain; their errors overlap |
| PU classifier with coverage, n-gram, EFL and FPCC features | `pu.py` | AUC 0.73 or less (0.79 with the FPCC feature) vs 0.975 for FPCC alone; n-grams make it worse |
| Adaptive threshold per version | `adapt.py` | no label-free rule beats tau = 0.8; an oracle threshold would nearly reach the ceiling (rank 3.86 vs 3.04) |
| Small transformer over traces | `tlm.py` | CC AUC 0.72 vs 0.99 for FPCC; FL worse than Ochiai |

Lesson: relabelling CC tests improves FL only when precision is close to 100 %. "Input perturbation entropy" was proposed
and dropped before coding, because new inputs have no oracle.

### 3.3 Flaky-test root causes (6-8 Dec), `experiments/flaky/`
Idea: passing and failing runs of a flaky test cover almost the same code, so order should matter there.
- **ID tests** (implementation-dependent order, NonDex). Frozen in `frozen.md`; 27 held-out fixes: line rank 98.1 vs stack
  trace 103.5 (p = 0.85); method rank 41.8 vs 29.9 (**worse**, p = 0.01). Better than SFFL. `results/heldout.md`
- **OD tests** (order-dependent; polluters found by running pairs). Frozen in `frozen_od.md`; 19 held-out fixes: line 89.3 vs
  stack trace 74.6, method 11.3 vs 10.8, not significant. Better than RootFinder-like divergence (line, p = 0.01) and
  mostly better than Ochiai. `results_od_effect/heldout.md`
- Verdict: cannot be sold as better than the stack trace. At most a secondary research question.
- Scripts: `flaky.py` (ID), `od.py` (OD), `odtest.py` (OD statistics). An interim OD result with 11 fixes looked better than
  the final one with 19; use only the final one.

### 3.4 TriCoCo and EVANS on our traces (12-16 Dec)
Owner's plan: first compare fairly with the strongest related work, then build a new method; no empirical-only paper.
- `sota.py`: re-implementations following the released code. `sota_run.py`: cached predictions in `work/method/sota/`.
  `sota_eval.py`: evaluation. `sota_validate.py`: is the re-implementation credible?
- Interim v1.2 test (279 bugs), F1 over all tests pooled: FPCC 0.39, TriCoCo 0.19 (0.22 with a dev threshold), EVANS 0.03 (0.27).
  No method improves Ochiai (`results/sota_test_interim/summary.md`).
- **Validity check** (297 test bugs). The papers average per bug, not over pooled tests, so compare like with like. Mean
  of the six projects, F1 from averaged P and R: FPCC 58.5, TriCoCo ours 49.2 / published 55.2, EVANS ours 20.0 / published 68.2.
  - TriCoCo: plausible reproduction. FPCC beats it per bug (146 better, 74 worse, p < 0.001).
  - EVANS: **not reproduced**. The released code has no decision rule, no progressive fine-tuning, and scores with the class
    that its training labels call "different". About 63 % of our bugs have one failing test, where its score is near
    chance. Even a per-bug oracle threshold gives 64.8.
  - Therefore: "better than TriCoCo" is defensible; "better than EVANS" is not. Report its published numbers next to ours.
- E-mail to the authors, to be sent by the owner: `paper/correspondence/evans_authors_email.md`.

### 3.5 LFP, learned fault posterior (16 Dec), the current method
FPCC assigns each line a fault probability by a fixed formula on its DStar rank. LFP learns it from other bugs: a
conditional logit (softmax over the points of a bug) trained to put mass on the faulty points. The target bug's fault and CC
labels are never used, but the method **is trained on labelled bugs of other projects**, so do not call it unsupervised.
- CC probability of a passing test = posterior mass of the points it executes; CC if >= tau. FL = posterior summed per line.
- Files: `lfp.py` (features, model, cross-validation), `lfp_order.py` (execution-order features), `lfp_ablate.py`,
  `lfp_ablate2.py`, `lfp_freeze.py` -> `lfp_frozen.json`, `lfp_eval.py` (frozen evaluation).
- Dev, leave-one-project-out, 76 bugs (`results/lfp_dev_ablation.txt`, `lfp_dev_order.txt`):

| Variant | per-bug F1 | mean rank of first faulty line |
|---|---|---|
| FPCC / Ochiai | 0.50 | 118.7 |
| TriCoCo (74 bugs) | 0.40 | |
| spectra only | 0.44 | 87.0 |
| spectra + execution order (**LFP-noname**) | 0.52 | 102.2 |
| spectra + names (**LFP**) | 0.62 | 69.9 |
| spectra + names + order | 0.58 | 83.4 |
| names only | 0.53 | 207.1 |

- The similarity between the failing test's class name and the source file name carries much of the gain. Information gain
  adds nothing. Order features help only the variant without names (F1, p = 0.008).
- Threat: failing tests in Defects4J are usually written with the fix, so their names may hint at the fault. Always report
  LFP-noname and names-only too.
- About 35 configurations were tried on 76 bugs, so dev numbers are optimistic.

### 3.6 LFP on the fresh set (16 Dec), frozen at commit 4dca925, run once
`results/lfp_fresh/summary.md`. 171 of 229 bugs are eligible. The other 58 have no fault label because the fix only adds code
or has no usable changed line (`excluded.csv`), so nothing is claimed for pure omission faults. FL uses 165 bugs.

| Method | CC F1 per bug | CC F1 pooled | mean / median rank | Top-1 | Top-5 |
|---|---|---|---|---|---|
| **LFP** | 0.512 | 0.359 | **118.8** / 12.5 | 27 | 57 |
| **LFP-noname** | **0.527** | 0.411 | 127.4 / 15 | **34** | **60** |
| FPCC | 0.439 | 0.260 | | | |
| coverage similarity | 0.460 | **0.540** | | | |
| Tech-II | 0.420 | 0.510 | | | |
| names only | 0.479 | 0.476 | 241.5 / 56.5 | 4 | 17 |
| all passing = CC | 0.355 | 0.493 | | | |
| Ochiai | | | 155.7 / 17.5 | 19 | 51 |

- Primary hypotheses tested so far, all confirmed (p <= 0.0001 after Holm over these four): both variants beat FPCC in
  per-bug F1 (LFP 71 better / 39 worse; noname 70 / 45) and Ochiai in rank (91 / 39; 92 / 48).
- LFP-noname is as good as LFP (p = 0.70), so the result does **not** depend on test names. It also beats coverage
  similarity (p = 0.002), which LFP does not clearly do (p = 0.057).
- Closure is the only fresh project also in the training data. Without it (137 bugs, post hoc) the result holds: F1 0.531 / 0.541
  vs FPCC 0.477, rank 85.7 / 89.3 vs Ochiai 97.5 (`lfp_seen.py`, `results/lfp_fresh/seen_unseen.txt`).
- Weak point: pooled F1 is below coverage similarity, Tech-II and even "all passing". A few bugs with very many CC tests
  dominate it and recall there is low.
- **All six primary hypotheses confirmed** (17 Dec; `results/lfp_fresh_sota/`, `lfp_primary.py`; Holm over six, largest p = 0.00013).
  Against TriCoCo, released decision, 168 bugs, per-bug F1: LFP 0.509 vs 0.342 (89 better / 32 worse), LFP-noname 0.525 (87 / 35).
  With a dev-tuned threshold TriCoCo reaches 0.352.
- EVANS: 0.152 as released, 0.331 with a dev threshold. It was **not reproduced** (3.4), so this is no evidence of being better than EVANS.
- TriCoCo / EVANS did not finish on 3 of 171 bugs (Closure-144, 158, 165; presumably the 4 h limit).
- Pooled F1 on the 168 bugs: LFP 0.324, noname 0.383, TriCoCo 0.100, coverage similarity 0.557, all passing 0.524.

### 3.7 One posterior or two steps? RQ3 on dev (17 Dec)
`lfp_twostep.py`, `results/lfp_dev_twostep.txt`. 76 dev bugs, leave-one-project-out. Two-step route: detect CC tests, then relabel or
remove them, then Ochiai / DStar. Its threshold is tuned for FL on the other projects and may be "treat nothing".

| Method | mean / median rank | Top-1 / 5 / 10 |
|---|---|---|
| **LFP direct** | 69.9 / 9.5 | 11 / 30 / 39 |
| LFP-noname direct | 102.2 / 13.5 | 10 / 30 / 37 |
| Ochiai / DStar, untreated | 118.7 / 21, 115.3 / 21 | 4 / 21 / 32 |
| Two steps with LFP: remove, then DStar | 113.6 / 16 | 3 / 20 / 33 |
| Two steps with LFP: weight by probability, then DStar | 113.9 / 14.75 | 4 / 21 / 34 |
| Two steps with LFP: relabel | tuning always chose "treat nothing" | |
| True CC labels: remove, then Ochiai | 41.6 / 11.25 | 3 / 27 / 37 |
| True CC labels: relabel, then Ochiai | 11.0 / 3.5 | 10 / 45 / 56 |

- Direct ranking beats every realistic two-step variant (LFP: p < 0.0001 each; LFP-noname: p <= 0.022 each; uncorrected).
- Two steps gain almost nothing over untreated formulas, with LFP, FPCC or TriCoCo as detector. Relabelling at the threshold
  that is best for CC F1 does harm (mean rank 564 with LFP and Ochiai).
- The route itself is not useless: with perfect labels, relabelling is far better than LFP. Detection errors are the bottleneck.
- **Control with the same learned ranker on both sides** (`lfp_control.py`, `results/lfp_dev_control.txt`): the advantage disappears.
  Direct LFP 69.9; after the CC treatment, with features recomputed and the ranker re-trained: remove at 0.9 69.5, down-weight 69.6,
  relabel at 0.9 67.6 (p = 0.37-0.58). Low thresholds are no better or worse (relabel at 0.5: 86.6, p = 0.0001). Spectra-only features
  show the same pattern. With true CC labels: remove 29.9, relabel 16.1.
- Conclusion: the gain over "detect, then Ochiai" comes from the learned ranker, **not** from skipping a step. What can be claimed:
  one model serves both tasks, and a separate CC step adds no measurable FL gain. "Two steps are worse" cannot be claimed.
  A non-significant difference on 76 bugs is not proof of equality. LFP-noname was not in the control (no order features).
- Dev only. Nothing of this was run on the fresh set.

### 3.8 LFP against learned combinations of SBFL formulas, RQ2 on dev (17 Dec)
`lfp_learned.py`, `results/lfp_dev_learned.txt`. 30 published formulas per line, combined by RankSVM, by LFP's conditional logit or by a small
MLP; leave-one-project-out, 76 bugs, all settings reported. MULTRIC / CombineFL style, not the original tools (no age, churn or
complexity as in FLUCCS).

| Input, learner (best or matching setting) | mean / median rank | LFP better / worse (p) | CC F1 per bug |
|---|---|---|---|
| **LFP** (spectra + names) | 69.9 / 9.5 | | 0.622 |
| formulas as log rank + names, logit | 70.9 / 11 | 28 / 30 (0.35) | 0.568 |
| same, l2 0.1 | 72.3 / 8.25 | 29 / 29 (0.29) | 0.594 |
| formulas as log rank + names, RankSVM | 73.5 / 9.5 | 30 / 26 (0.22) | |
| LFP spectra only | 87.0 / 16.25 | 32 / 14 (0.005) | 0.435 |
| formulas as log rank, logit | 101.7 / 18.5 | 43 / 20 (0.0001) | 0.499 |
| LFP-noname | 102.2 / 13.5 | 44 / 19 (0.02) | 0.516 |
| formulas min-max, RankSVM (classic setup) | 116.2 / 22.75 | 48 / 16 (< 0.0001) | |

- **LFP is not better at FL than a learned formula combination that also gets the names.** It clearly beats combinations without names,
  but that is the extra information, not the features or the learner.
- Without names the evidence is weak: LFP spectra only vs the best formula combination 35 / 28, p = 0.07; LFP-noname 37 / 30, p = 0.11.
  LFP-noname vs LFP spectra only: p = 0.90, so order features bring no FL gain.
- The learner hardly matters with names (logit, RankSVM, MLP 71-79 with log-rank input). Log-rank scaling helps when names are used.
- **Useful finding:** the step from posterior to CC detection also works with plain formulas (per-bug F1 0.50-0.59; TriCoCo 0.40 on 74 bugs).
  The contribution is therefore that step, not LFP's feature set. CC differences between these variants were not tested.

### 3.9 Learned formula combinations on the fresh set (17 Dec), frozen at commit c0e5d3d, run once, **secondary**
`lfp_learned_fresh.py`, `results/lfp_fresh_learned_frozen/summary.md`, rules in addendum 4. LFP's fresh results were known before.

| Method | mean / median rank | Top-1 / 5 / 10 | LFP better / worse | CC F1 per bug |
|---|---|---|---|---|
| **LFP** | 118.8 / 12.5 | 27 / 57 / 77 | | 0.512 |
| **LFP-noname** | 127.4 / 15 | 34 / 60 / 77 | 64 / 69 | 0.527 |
| formulas + names, RankSVM | 132.2 / 17 | 20 / 54 / 69 | 71 / 45 | |
| formulas + names, logit 0.1 | 136.4 / 15.5 | 25 / 56 / 73 | 73 / 40 | 0.506 |
| formulas + names, MLP | 137.7 / 15.5 | 24 / 55 / 71 | 71 / 39 | 0.443 |
| LFP spectra only | 138.4 / 15.5 | 26 / 55 / 72 | 53 / 47 | 0.520 |
| formulas + names, logit 0.01 | 150.1 / 16.5 | 25 / 56 / 70 | 75 / 39 | 0.508 |
| formulas, logit 0.1 | 172.1 / 17.5 | 21 / 52 / 66 | 88 / 38 | 0.494 |

- FL: LFP beats the three formula combinations with names (Holm p <= 0.0015); its rank is 15-18 % lower (geometric mean). LFP-noname and LFP
  spectra-only beat the combination without names (p < 0.0001). **This differs from the tie on dev (3.8)**; report both.
- CC: the posterior of plain formulas beats TriCoCo and FPCC, with and without names (all p <= 0.0006). LFP's features add nothing significant to
  CC detection (p = 0.61 with names; noname p = 0.12). So the step works with any of these posteriors.
- Without Closure (137 bugs, post hoc, uncorrected; `lfp_learned_seen.py`, `seen_unseen.txt`) the FL gain over combinations with names
  shrinks to 10-13 % (p = 0.003-0.015); CC results hold. Closure alone shows 30-40 %.
- Limits: own re-implementation of the idea, not MULTRIC / FLUCCS / CombineFL themselves; pooled CC F1 is still weak (0.27-0.57).

### 3.10 Why pooled CC F1 is weak, and a rule that did not fix it (17 Dec, dev)
`lfp_pooled.py`, `lfp_ef1.py` (dev); `lfp_pooled_fresh.py` (post hoc description of the recorded fresh results, nothing tuned).
- **Ranking is fine, the cut-off is not.** Median AUC per bug is 1.00, but one threshold does not fit all bugs. Dev pooled F1 of LFP: 0.486; best
  single threshold 0.600, best threshold per bug 0.696 (both need the true labels). LFP-noname: 0.428, 0.541, 0.742.
- **A few bugs decide the number.** Dev: 5 of 76 bugs make 64 % of LFP's errors, mostly missed CC tests (Closure-68, -66, -95). Fresh: 5 bugs hold
  53 % and 20 bugs 90 % of all CC tests; Closure-174, -169, -160, -154 lose 23,984 CC tests.
- **Tuning the threshold for pooled F1 changes nothing** (same thresholds chosen).
- **Expected-F1 rule: no reliable gain.** Choose, per bug, the test set with the highest expected F1 under the posterior. Without a parameter: LFP
  pooled 0.517, per bug 0.592 (p = 0.67); LFP-noname 0.315 and 0.476 (p = 0.48), so worse. With a tuned temperature: 0.526 and 0.324.
  Not adopted.
- Uncertainty on the fresh set (bootstrap over bugs): LFP 0.359 [0.22, 0.53], all passing 0.493 [0.34, 0.63], coverage similarity 0.540 [0.40, 0.67].
  LFP minus coverage similarity -0.18 [-0.39, +0.07]: the deficit is not significant, which is not proof that there is none. LFP minus FPCC
  +0.10 [+0.01, +0.22].
- Without the 10 bugs with the most CC tests (post hoc) LFP has 0.523, LFP-noname 0.551, coverage similarity 0.300, all passing 0.231.
- For the paper: report pooled F1 with its interval and the concentration; per-bug F1 stays primary. A threshold-free measure (AUC per bug) is
  a candidate, but has not been compared with the other methods.

### 3.11 Is it worth learning the posterior? Generative (Bayesian) posteriors on dev (17 Dec)
`lfp_bayes.py`, `results/lfp_dev_bayes.txt`. Own test-level transfer of the idea of JBI-FPPD and BARINEL (a faulty element fails with probability q),
not their tools. `single`: one fault, closed form; `multi`: any number of faults, sampled (matches full enumeration within 0.003 on small cases; two
seeds never differ by more than 0.1). Uses coverage and outcomes only. 76 dev bugs, LFP and tuned thresholds leave-one-project-out.

| Method | CC F1 per bug | LFP better / worse (p) | mean / median rank | LFP better / worse (p) |
|---|---|---|---|---|
| **LFP** | 0.622 | | 69.9 / 9.5 | |
| LFP-noname | 0.516 | 34 / 15 (0.002) | 102.2 / 13.5 | 44 / 19 (0.02) |
| LFP spectra only | 0.435 | 37 / 11 (< 0.0001) | 87.0 / 16.25 | 32 / 14 (0.005) |
| Bayes multi, tuned threshold | 0.481 | 42 / 18 (0.003) | 181.3 / 21.25 | 45 / 17 (< 0.0001) |
| Bayes multi, threshold 0.5 as in JBI-FPPD | 0.321 | 51 / 10 (< 0.0001) | same | same |
| Bayes single, tuned threshold | 0.441 | 42 / 14 (0.001) | 114.8 / 20.5 | 46 / 14 (< 0.0001) |
| FPCC / Ochiai | 0.500 | 39 / 17 (0.006) | 118.7 / 21 | 47 / 14 (< 0.0001) |

- FL: learning pays, even with spectra only (vs Bayes single p = 0.004, multi p = 0.004).
- CC: full LFP beats every Bayesian variant. **With the same evidence learning does not help**: LFP spectra only 0.435 vs 0.481 and 0.441 (p = 0.57, 0.72);
  LFP-noname vs Bayes multi p = 0.40. On dev the CC gain comes from the extra evidence (names) that a learned model can take in.
- The tuned threshold uses CC labels of other projects, so only the 0.5 rows are fully label-free.
- Dev only; p-values uncorrected. Not run on the fresh set, where the variants without names did much better than on dev (3.6, 3.9).

### 3.12 Generative posteriors on the fresh set (17 Dec), frozen at commit 89290d8, run once, **secondary**
`lfp_bayes_fresh.py`, `results/lfp_fresh_bayes_frozen/summary.md`; hypotheses: addendum 5. 171 bugs, 165 with a rankable fault.

| Method | CC F1 per bug | CC F1 pooled | mean / median rank |
|---|---|---|---|
| LFP | 0.512 | 0.359 | 118.8 / 12.5 |
| LFP-noname | 0.527 | 0.411 | 127.4 / 15 |
| LFP spectra only | 0.520 | 0.381 | 138.4 / 15.5 |
| Bayes multi (tau 0.05 / 0.5) | 0.438 / 0.280 | 0.214 / 0.039 | 146.5 / 18.5 |
| Bayes single (tau 0.1 / 0.5) | 0.414 / 0.341 | 0.276 / 0.109 | 153.2 / 17.5 |
| FPCC; TriCoCo; Ochiai | 0.439; 0.342; - | | Ochiai 155.7 / 17.5 |

- **All eleven hypotheses significant after Holm** (adjusted p ≤ 0.015). The condition fixed in advance holds: LFP spectra-only beats multi (p = 0.005) and
  single (p = 0.002) in CC, so "learning the posterior improves CC detection" may be claimed for this set.
- **This differs from dev** (3.11: no CC gain with spectra only, 0.435 vs 0.481, leave-one-project-out). Report both. Names add nothing to CC here.
- Without Closure (137 bugs, post hoc, uncorrected; `lfp_bayes_seen.py`, `seen_unseen.txt`): smaller but same direction. CC spectra-only vs multi 0.538 vs 0.496
  (p = 0.036), vs single 0.460 (p = 0.007); **full LFP vs multi not significant** (p = 0.15); FL 8-15 % lower rank (p 0.004-0.04; the interval of spectra-only vs multi includes 1).
- FL gain of spectra-only is modest: rank ratio 0.88 vs both. Bayes multi also beats TriCoCo in CC (0.433 vs 0.342, p = 0.015): a label-free posterior
  with one tuned threshold is already better, which supports the general idea but is not new with respect to JBI-FPPD.
- Not the original JBI-FPPD / BARINEL tools.

### 3.13 RQ3 on the fresh set (18 Dec), frozen at commit f2a9851, run once, **secondary**
`lfp_rq3_fresh.py`, `results/lfp_fresh_rq3_frozen/summary.md`; hypotheses, margin [0.80, 1.25] and reading: addendum 6. 165 rankable bugs.
Ratio = rank(direct) / rank(two steps), geometric mean, 95 % bootstrap interval; below 1 = direct better.

| Two steps | LFP | Spectra only (route A: LFP-noname) |
|---|---|---|
| A: remove, then DStar | 0.75 [0.65, 0.86], p_holm 0.0001 | 0.75 [0.65, 0.86], 0.0002 |
| A: weight, then DStar | 0.81 [0.70, 0.93], 0.005 | 0.78 [0.68, 0.90], 0.003 |
| B: remove at 0.9, then learned ranker | 1.00 [0.97, 1.03] | 1.00 [0.97, 1.02] |
| B: weight, then learned ranker | 1.01 [0.96, 1.05] | **1.05 [1.00, 1.11], p_holm 0.052** |
| B: relabel at 0.9, then learned ranker | 0.92 [0.82, 1.02] | 0.97 [0.90, 1.04] |

- The condition fixed in advance holds: all six route B intervals lie inside the margin, also without Closure. **Claim allowed: one posterior serves both
  tasks; a separate CC step adds no relevant FL gain.** Not allowed: "two steps are worse".
- Spectra-only with soft weights is slightly better than direct (about 5 %, uncorrected p 0.009, just above 0.05 after Holm; without Closure 4 %, p 0.06). Report it.
- Post hoc (`lfp_rq3_post.py`, `changed_only.txt`): equality is partly because treatment at 0.9 leaves most ranks alone (51 of 165 changed). On the
  changed bugs only: 1.01 [0.91, 1.11] (remove), 1.01 [0.91, 1.12] (weight), relabel 0.86 [0.68, 1.05]; spectra-only weight 1.11 [1.01, 1.24]. So no gain for
  LFP there either, but equivalence for relabelling is not shown on that subset. Treating more tests (tau 0.5, 0.35) harms LFP: ratio 0.61-0.77, p <= 0.0025.
- With true CC labels the treated learned ranker is much better (ratio 1.8 remove, 2.9 relabel): the CC step is useless because of detection errors, not in principle.
- Route A without Closure: removal still significant (0.81, p_holm 0.003 and 0.007), soft weights not after Holm (0.08, 0.12).

### 3.14 RQ5: where LFP works and fails (19 Dec), post hoc, descriptive
`lfp_rq5.py {dev|fresh}`, `results/lfp_{dev,fresh}_rq5/summary.md` (+ `traits.csv`). Frozen models only; nothing tuned; p uncorrected. Fresh, 171 bugs:

| Group | bugs | LFP | LFP-noname | Bayes multi | FPCC | TriCoCo | all passing |
|---|---|---|---|---|---|---|---|
| no CC test | 21 | **0.095** | 0.19 | 0.14 | 0.14 | 0.24 | 0.10 |
| 1-10 CC tests | 47 | 0.57 | 0.50 | 0.38 | 0.51 | 0.48 | 0.21 |
| 11-100 | 70 | 0.65 | 0.65 | 0.63 | 0.53 | 0.36 | 0.40 |
| > 100 | 33 | 0.42 | 0.52 | 0.31 | 0.33 | 0.16 | **0.63** |
| CC share > 0.75 | 21 | 0.48 | 0.58 | 0.56 | 0.46 | 0.16 | **0.96** |
| 1 failing test | 105 | 0.56 | 0.55 | 0.46 | 0.47 | 0.34 | 0.36 |
| 2-3 failing tests | 46 | 0.38 | 0.45 | 0.38 | 0.37 | 0.32 | 0.35 |

1. **Bugs without CC tests are LFP's largest per-bug loss**: it flags tests in 19 of 21 (F1 = 0 each), worse than every competitor. Cause by
   construction: the posterior always sums to 1, so the tests that run the top points always get a high CC probability; "no passing test reaches the
   fault" cannot be expressed. Dev shows it less (4 of 8). This costs about 0.1 of the mean per-bug F1 on fresh. A candidate for future work, not to be fixed with fresh data.
2. **Opposite failure on large Closure bugs**: almost every passing test is CC (e.g. Closure-174: 6,977 of 7,102), LFP flags a few dozen. The 10
   largest bugs hold 75 % of LFP's errors (5 hold half), all Closure; this is why pooled F1 is weak (3.10). There "all passing" wins.
3. LFP beats TriCoCo in every group except "no CC test" (wins/losses 21/11, 43/13, 25/5 for 1-10, 11-100, > 100 CC tests).
4. CC detection does not need exact FL: fresh F1 0.55 when the fault is outside LFP's top 10 vs 0.60 inside (dev 0.58 vs 0.78). The CC probability
   sums mass over the faulty region. F1 falls with size: Spearman rho -0.37 with passing tests, -0.35 with candidate points; +0.21 with posterior mass on the fault.
5. LFP-noname is better than LFP on bugs with several failing tests and with many CC tests; LFP is better with 1-10 CC tests.
6. 35 of 150 fresh bugs with CC tests have F1 < 0.2: few CC tests (median share 0.03 vs 0.17), larger test suites (321 vs 202 passing), fault outside the top 10 in 18.

### 3.15 TriCoCo, EVANS and FPCC on public Defects4J coverage (finished 20 Dec)
Coverage of others (GZoltar, fault-localization.cs.washington.edu), `uw_build.py`, `uw_eval.py`, `results/uw/`. 368 of 395 bugs built, 350 usable, 348 with
TriCoCo and EVANS results. Nothing tuned there; FPCC keeps its frozen point. Averaged like the papers (F1 from averaged P and R, mean of six projects):

| Method | mean of projects | mean per-bug F1 |
|---|---|---|
| **FPCC** | **59.4** | **48.0** |
| TriCoCo, our re-implementation | 44.1 | 35.8 |
| TriCoCo, published | 55.2 | |
| EVANS, ours (released rule) / every unlabelled test = CC | 18.2 / 40.9 | 17.0 / 35.2 |
| EVANS, per-bug oracle threshold | 67.2 | 62.3 |
| EVANS, published | 68.2 | |
| all passing = CC | 41.2 | 35.7 |

- FPCC vs TriCoCo per bug: 184 better, 76 worse (bugs with CC tests), p < 0.0001; it is also above TriCoCo's published mean.
- EVANS cannot be reproduced here either: even the best threshold per bug, chosen with the true labels, stays below the published value.
- Totals still differ from the TriCoCo paper (510,710 tests, 870 failing, 102,765 CC vs 333,018 / 5,045 / 58,524), so this is not the papers' input. Our TriCoCo
  is lower than published on 4 of 6 projects (Time 13 vs 58) and 1-3 points higher on Math and Mockito; report both numbers and do not claim that the published ones are wrong.

### 3.16 LFP-2: posterior also trained on CC labels (19-20 Dec, development): no gain, not adopted
`lfp2.py`, `results/lfp2_cv_LFP.txt`. 247 bugs (v1.2 dev + fresh, which is development data from now on), leave-one-project-out, 13 projects. Adding
lam * cross-entropy of the CC labels to the training loss: per-bug F1 0.545 (lam 0 = LFP), 0.550 (lam 1, p = 0.09), 0.545 (lam 3); FL unchanged.
Bugs without CC tests 0.17 -> 0.21. The linear posterior has no room for this; the single threshold is the weak point.

### 3.17 LFP-C: learned decision stage instead of one threshold (20 Dec, development): worse, not adopted
`lfp_cal.py`, `results/lfp_cal_cv.txt`. A logit or gradient-boosted model on p(t) and bug context, nested leave-one-project-out, 244 bugs (3 without passing
tests left out): per-bug F1 0.521 (single threshold), 0.443 (logit), 0.443 (GBM); LFP-noname 0.469, 0.414, 0.401 (p < 0.0001 each). It did not repair
the bugs without CC tests either. Note: with nested thresholds LFP itself is 0.521, against 0.539 with LFP's usual tau selection on the same bugs.
Training on dev + fresh instead of dev does not help on the 76 dev bugs (0.582 vs 0.622, p = 0.45). **LFP stays as frozen on 16 Dec.**

### 3.18 Frozen LFP on the Defects4J v1.2 test bugs (20 Dec), hypotheses at commit 0240581, run once
`lfp_test_eval.py`, `results/lfp_test_v12/summary.md`, addendum 7. First time any LFP model ran here; the model is the one frozen on 16 Dec. 302 bugs: LFP inputs
exist for 305, competitor results for 303; Mockito-15 has no candidate point (sensitivity analysis with it: same conclusions).

| Method | per-bug F1 | pooled F1 | paper-style F1, mean of 6 projects | mean / median rank | Top-1 / 5 / 10 |
|---|---|---|---|---|---|
| **LFP** | **0.557** | **0.497** | **67.0** | **138.5 / 9** | 36 / 123 / 160 |
| LFP-noname | 0.499 | 0.474 | 61.4 | 160.4 / 12.5 | 47 / 115 / 144 |
| LFP spectra only | 0.494 | 0.462 | 60.9 | 177.8 / 16.25 | 30 / 100 / 132 |
| FPCC | 0.453 | 0.353 | 58.4 | | |
| TriCoCo, ours (published) | 0.357 | 0.135 | 49.3 (55.2) | | |
| EVANS, ours (published) | 0.165 | 0.097 | 19.9 (68.2) | | |
| Ochiai | | | | 195.0 / 19 | 13 / 90 / 124 |

- **All six hypotheses confirmed** (Holm). LFP: vs FPCC 154 / 63, vs TriCoCo 170 / 56, rank ratio to Ochiai 0.54 [0.48, 0.62], p < 0.0001 each. LFP-noname: vs
  FPCC 124 / 93 (p = 0.008), vs TriCoCo 156 / 72, rank ratio 0.65 [0.58, 0.73], p < 0.0001 both.
- LFP is ahead of TriCoCo and FPCC on all six projects in per-bug F1, and best of all compared methods in pooled F1 (descriptive; next: tech2 0.407,
  cov_sim 0.389). On fresh, pooled F1 was weak (3.10), so both must be reported.
- Limits: same six projects as the training bugs (unseen projects: see 3.6); names help here (0.557 vs 0.499), so the name threat applies; EVANS'
  published 68.2 is above our 67.0 and could not be reproduced, so no claim against it.
- Per-bug F1 here counts a bug with neither CC tests nor predictions as 1; `results/sota_test` uses 0, hence FPCC 0.453 here and 0.419 there.

### 3.19 Supervised detectors and the unit of the folds (20 Dec, dev bugs, post hoc)

CORE / DEFACC report 79-84 % mean F1, far above LFP (67.0) and TriCoCo (55.2). They need CC labels of tests and use 10-fold
cross-validation; the unit of the folds is not stated. `lfp_protocol.py`: the same random forest on the same 11 coverage features
reaches per-bug F1 **0.411 with folds over bugs and 0.851 with folds over tests** (pooled 0.317 / 0.974); one forest per bug on raw
coverage, folds over tests: 0.697 / 0.992. So these numbers are not comparable with detectors that get no label of the target bug.
**CORE read later the same day** (PDF from the owner, plus the public code): tests of all bugs pooled, balanced to 50 % CC, folds over tests;
the released scripts (`EFCIdentify.py`, `EFCIdentify2.py`) train on the true CC labels of other passing tests of the evaluated bug. With this
set-up (`lfp_protocol.py core`, 5 samples) the simple forest gets a mean project F1 of 0.97 with folds over tests and 0.63-0.67 over bugs.
Seen but not in the paper: in CORE's Table 2 the precision and recall of RF (e.g. Closure 20 % / 100 %) imply far more false positives than
the balanced set has non-CC tests, so these baselines were probably evaluated on unbalanced data. CORE itself was not run by us. The paper says so (draft 5.1) and no longer calls TriCoCo the state of the art without this qualification.

### 3.20 Frozen LFP on BugsInPy (21 Dec), hypotheses in `paper/preregistration_bugsinpy.md` (commit b23c82c), run once
Third held-out set, Python. Pipeline `experiments/bugsinpy/`, features and inputs `lfp_bugsinpy.py`, evaluation `lfp_eval.py run bugsinpy [--sota]`, statistics
`lfp_bugsinpy_stats.py`; results in `results/lfp_bugsinpy/`, `results/lfp_bugsinpy_sota/`, `results/lfp_bugsinpy_stats.txt`. 244 bugs, 231 traced, 198 eligible
(140 with CC tests, 191 rankable). 46 excluded, reasons in `results/bugsinpy_excluded.csv`; the list was committed (719871d) before any method ran.

| Method | per-bug F1 | pooled F1 | mean / median rank | Top-1 / 5 / 10 |
|---|---|---|---|---|
| **LFP** | **0.661** | **0.678** | 57.0 / 3.5 | 45 / 116 / 138 |
| LFP-noname | 0.576 | 0.585 | 53.8 / 4 | 48 / 112 / 131 |
| names only | 0.632 | 0.598 | 81.9 / 7.5 | 21 / 75 / 108 |
| FPCC | 0.597 | 0.566 | | |
| TriCoCo (dev threshold) | 0.567 (0.527) | 0.418 (0.447) | | |
| coverage similarity | 0.518 | 0.468 | | |
| EVANS (dev threshold), not reproduced | 0.325 (0.254) | 0.146 (0.214) | | |
| Ochiai | | | 58.5 / 6 | 20 / 90 / 126 |

- **Four of six primary hypotheses hold** (Holm over six). LFP: vs TriCoCo 65 / 36 (p = 0.005), vs FPCC 60 / 25 (p = 0.0012), rank ratio to Ochiai 0.71 [0.64, 0.80]
  (p < 0.0001). LFP-noname: rank ratio 0.76 [0.69, 0.84] (p = 0.0005), but **no gain in CC F1** vs TriCoCo (58 / 57) or FPCC (47 / 50), Holm p = 1.
- So on Python the CC-detection advantage depends on names (names alone 0.632), unlike on the two Java sets. "Names are not needed" may be claimed for Java only.
- TriCoCo is better on the 58 bugs without CC tests (0.66 vs 0.53); LFP is better on all groups with CC tests.
- Not repeated on Python: learned formula combinations, two-step pipelines, generative posteriors. The set is now **used**.

### 3.21 LFP-R: revised model (24 Dec), development on all 750 used bugs

The three held-out sets are used up, so Dev, V1-test, V2-fresh and BugsInPy are now development data (leave-one-project-out, 25 projects).
A fourth set, V3-new (237 bugs: Collections, JacksonDatabind, JacksonXml, Jsoup), was fixed before tracing (`paper/preregistration_v3new.md`).

**Diagnosis.** LFP-1 ranks the tests almost perfectly (median AUC 1.0; per-bug oracle threshold F1 0.927), so the loss is in where to cut.
The best single faulty point explains the CC set (oracle 0.977).

**Revised model.** Two conditional logits on the same 72 features: a *location* posterior (faulty points) for ranking and a *reach* posterior
(trained on the expected F1 of the tests that run a point) for CC detection; the CC set is the one with the highest expected F1, without a threshold.

| development, 750 bugs | per-bug F1 | median rank | Top-1 |
|---|---|---|---|
| LFP-R | 0.634 | 5 | 199 |
| LFP-R-noname | 0.563 | 7 | 155 |
| LFP-1, retrained | 0.578 | 7 | 118 |
| direct classifier of tests (same evidence, CC labels of past bugs) | 0.542 | - | - |
| FPCC / TriCoCo | 0.494 / 0.414 | - | - |
| Ochiai | - | 12 | 56 |

These are development numbers: settings were chosen on the same bugs. Full tables: `experiments/method/results/lfpx_lopo.txt`.

**Negative or neutral:** boosted trees instead of the logit, context interactions, blends and extra reach features give no gain. Settings hardly matter
(F1 0.62-0.64 for kappa 1-100, lambda .03-.1). Dropping any one feature group leaves F1 at 0.61-0.64; the extra name features matter most
(0.613 without), then stack traces (0.620 without). Some reduced sets score up to 0.639, within noise; the registered model was not changed for that.

**Mistake, repaired before any feature of V3-new was computed:** commit 41c482e is titled "Freeze LFP-R", but the freeze script had been cut off by a time limit
and the commit holds no model file. The models were frozen and committed in the next commit; only then was feature extraction started.

### 3.22 LFP-R on V3-new (24 Dec), run once: five of nine hypotheses hold

237 bugs traced (11 needed the TestSOAP repair and a second run), 155 usable: 81 have no fault label (their fix only adds code), Collections-18 has no failing test in the trace.
TriCoCo finished on all 155. Models and hypotheses at 5e6b7d4, results at 8cc2533, `experiments/method/results/lfpx_v3new/`.

| | per-bug F1 | pooled F1 | median rank | Top-1 |
|---|---|---|---|---|
| LFP-R | 0.500 | 0.457 | 8 | 28 |
| LFP-R-noname | 0.396 | 0.373 | 11 | 24 |
| LFP-1, retrained | 0.424 | 0.467 | 8 | 13 |
| direct classifier | 0.384 | 0.434 | - | - |
| FPCC / TriCoCo | 0.342 / 0.313 | 0.194 / 0.093 | - | - |
| Ochiai | - | - | 10.5 | 7 |

- **Hold (Holm over nine):** LFP-R vs TriCoCo (+0.187), FPCC (+0.158), direct classifier (+0.116, p 0.015), Ochiai (rank ratio 0.61); LFP-R-noname vs Ochiai (0.76).
- **Do not hold:** LFP-R vs LFP-1 retrained in F1 (+0.076, p 0.084) and rank (0.79, p 0.057); LFP-R-noname vs TriCoCo (p 0.12) and FPCC (p 0.35).
- Post hoc (`lfpx_v3new_posthoc.py`): the gain over LFP-1 and part of the gain over the direct classifier come from the 23 bugs without CC tests (false alarms
  on 12 instead of 22). On the 132 bugs with CC tests, LFP-R beats TriCoCo and FPCC, but not LFP-1 (+0.013) or the direct classifier (+0.053, p 0.12).
- Read with 3.20: CC detection without names has now failed to beat TriCoCo on two held-out sets in a row. The paper says so in abstract and conclusion.
- Infrastructure: `lfpx_eval.py build` hung for almost three hours (worker replacement in ProcessPoolExecutor); replaced by a multiprocessing pool. No method was touched.

### 3.23 Frozen LFP-R on omission faults (29 Dec), hypotheses in `paper/preregistration_omission.md`, run once: five of seven hold
Bugs excluded from V3-new and V2-fresh because the fix only adds code. Label rule: executable lines next to the insertion in the same method (`om_labels.py`),
checked against the manual labels of v1.2 (`results/omission_labels.txt`). Same frozen models, `om_eval.py`, `results/omission/summary.md`. TriCoCo finished on all 126 bugs.

| Set | Method | CC F1 per bug | median rank | Top-1 |
|---|---|---|---|---|
| Primary, V3-new, 70 bugs (67 with CC tests) | **LFP-R** | **0.471** | **6.5** | **16** |
| | LFP-R-noname | 0.422 | 13.5 | 14 |
| | LFP-1 retrained | 0.407 | 19.8 | 4 |
| | direct classifier | 0.406 | | |
| | FPCC / TriCoCo | 0.284 / 0.232 | | |
| | Ochiai | | 29.5 | 2 |
| Secondary, V2-fresh, 56 bugs (55 ranked) | **LFP-R** | **0.644** | 12 | 9 |
| | LFP-1 retrained / direct | 0.549 / 0.481 | 14 / - | 5 / - |
| | FPCC / TriCoCo / Ochiai | 0.406 / 0.308 / - | - / - / 29.5 | - / - / 4 |

- Hold (primary set, Holm): F1 vs TriCoCo (+0.239) and FPCC (+0.187); rank vs Ochiai (x0.41) and vs LFP-1 retrained (x0.58); LFP-R-noname rank vs Ochiai (x0.57).
- Do **not** hold: F1 vs the direct classifier (+0.065, p 0.32) and vs LFP-1 retrained (+0.064, p 0.28). So the gain of LFP-R over LFP-1 is confirmed for ranking, not for CC detection.
- Secondary set (training data contains other bugs of these projects): the same, and the direct classifier is beaten too (+0.163, Holm p 0.005); LFP-1 in F1 again not (p 0.13).
- 70 bugs instead of the 71 announced: the test for whole members was extended to annotations before the registration, but the number in the text was the older one (JacksonDatabind-20).
- Still outside: 11 bugs of V3-new and 1 of V2-fresh whose fix adds only whole members, one without inserted code, one without a failing test; all of BugsInPy's omission faults (no manual labels to check the rule on Python).
- Post hoc (`om_posthoc.py`, `results/omission/posthoc.txt`), V3-new and the 70 omission bugs together, 225 bugs, uncorrected: LFP-R vs LFP-1 retrained F1 +0.072 (p 0.017), rank x0.72;
  LFP-R-noname vs TriCoCo +0.116 (p 0.0007), vs FPCC +0.080 (p 0.066). A sign of a small gain, not a confirmation.

## 4. Running things

- Python: `work/method/.venv/bin/python`, run from `experiments/method/`.
- Resource cap (12 CPUs, 20 GB for all jobs together):
  `systemd-run --user --scope -q --slice=efl_method.slice -p MemoryMax=8G <command>`
- Background pipeline: user service `efl-pipeline` (`work/method/pipeline/pipeline.sh`), resumable, restarts after a reboot. State in
  `pipeline.log` and `state/`. Do not edit the script while it runs. `health.log` records load, memory and temperature.
- The machine rebooted twice on 14 Dec for an unknown reason (no out-of-memory or kernel error in the logs).
- LFP: `lfp.py feats`, `lfp.py cv`, `lfp_freeze.py`, `lfp_eval.py feats fresh`, `lfp_eval.py run fresh [--sota]`.

## 5. Pitfalls

- `/tmp` is cleared on reboot. The authors' code is kept in `work/method/sota_src/`.
- Pooled F1 is dominated by a few Closure and Mockito bugs; the papers report per-bug averages. Report both and say which.
- TriCoCo and EVANS take about an hour or more per large Closure bug; run one process per bug (a worker pool hung).
- `test_trigger` in the feature files marks the benchmark's trigger tests; no method may use it.

## 6. Open items

- EVANS: plan as if the authors never answer (owner, 2026-12-17; `paper/outline.md`, section 4). Whether the e-mail was sent is
  not recorded here; the paper may mention it only if it was.
- Public GZoltar coverage: finished 2026-12-20, see 3.15.
- Final v1.2 and Siemens tables for TriCoCo and EVANS: done (pipeline ended 2026-12-18; `results/sota_{dev,test,siemens,all}/`). The final dev selection changed `sota_frozen.json` (TriCoCo-dev 0.05 -> 0.003, EVANS-dev 0.0001 -> 0); the fresh run is not affected (it reads `lfp_frozen.json`). v1.2 test, 303 bugs, per-bug F1: FPCC 0.419, TriCoCo 0.313 (147 / 70, p_holm < 0.0001), TriCoCo-dev 0.336, EVANS 0.062, EVANS-dev 0.290. (These values score an empty prediction on a bug without CC tests as 0; 3.18 and the paper score it as 1, like the authors' script: 0.452, 0.356, 0.352, 0.164, 0.300 on the same 303 bugs.) Siemens, 97 versions: FPCC 0.783, TriCoCo 0.372, EVANS 0.365, EVANS-dev 0.672. No CC treatment improves Ochiai on v1.2 test.
- Paper: draft research questions, structure and the list of missing experiments are in `paper/outline.md`; the owner
  approved the central claim on 2026-12-17. Venue: EMSE (owner, 2026-12-20). Master text: `paper/emse/main.tex`; `paper/draft.md` is frozen and only keeps the map from numbers to result files (Appendix A).
- RQ3 (with the control) is done on the fresh set as a secondary result (3.13).
- **Novelty:** JBI-FPPD (Nov 2026, product lines) already derives a false-pass decision from a fault posterior. "First" cannot be claimed. Narrower
  claim proposed in `paper/outline.md`, section 5; a generative-posterior baseline at test level is done on dev (3.11) and fresh (3.12).
- Pooled CC F1 is weak and matters more now that CC detection is the main contribution (owner agreed on 2026-12-17).

## 7. Change log

| Date | Change | Result / files |
|---|---|---|
| 2026-12-06 | EFL end to end on tcas and schedule, N up to 10 | no gain from larger N; 3.1 |
| 2026-12-06 | Combination, PU, adaptive threshold, transformer on Siemens | all negative; 3.2 |
| 2026-12-06 | Flaky ID study, frozen and evaluated | does not beat the stack trace; 3.3 |
| 2026-12-07/08 | Flaky OD study, data extended, evaluated with the same frozen settings | does not beat the stack trace; 3.3 |
| 2026-12-14 | TriCoCo / EVANS re-implemented; fresh set pre-registered; capped, self-resuming pipeline | 3.4, `paper/preregistration_fresh.md` |
| 2026-12-15 | Interim comparison on v1.2 test; fresh traces and features built (229/229) | commit f247f69 |
| 2026-12-16 | Validity check of the re-implementations; e-mail draft to the EVANS authors | TriCoCo credible, EVANS not reproduced; 3.4 |
| 2026-12-16 | LFP developed on dev, execution-order features added, two variants frozen before opening the fresh set | 3.5, commit 4dca925 |
| 2026-12-16 | LFP and LFP-noname evaluated once on the fresh set; TriCoCo / EVANS started there; this log, `CLAUDE.md` and the logging rule added | beats FPCC (CC) and Ochiai (FL), also without names; pooled F1 weak; 3.6 |
| 2026-12-17 | Draft research questions and paper structure; fresh results split by seen / unseen project | `paper/outline.md`; holds on unseen projects; main risk is novelty against learned FL (MULTRIC, FLUCCS, DeepFL, CombineFL); 3.6 |
| 2026-12-17 | RQ3 on dev: direct ranking vs detect-then-treat | direct clearly better than Ochiai / DStar after CC treatment; ranker confound open; `lfp_twostep.py`, 3.7 |
| 2026-12-17 | TriCoCo / EVANS finished on the fresh set; frozen comparison and Holm over six | all six primary hypotheses confirmed; 3.6 |
| 2026-12-17 | EVANS without the authors: checked the bug list in their artifact, found public coverage data | list (256 bugs) does not explain the gap: our EVANS 8.7, oracle threshold 58.0, FPCC 63.8, TriCoCo 52.3 on the 249 shared bugs; `sota_ccinfo.py`, `results/sota_ccinfo.txt` |
| 2026-12-17 | RQ3 control: learned ranker on both sides (dev) | **negative for the strong claim**: no difference between one and two steps; 3.7 |
| 2026-12-17 | Started FPCC / TriCoCo / EVANS on public Defects4J coverage | `uw_build.py`, `uw_eval.py`, service `efl-uw`; section 6 |
| 2026-12-17 | RQ2 on dev: LFP vs learned combinations of 30 SBFL formulas | **FL: tie** when the baseline also gets the names; CC detection from the posterior works with plain formulas too; 3.8 |
| 2026-12-17 | Learned formula baselines frozen on dev; secondary hypotheses written before their fresh run | `paper/preregistration_fresh.md` addendum 4, `lfp_learned_fresh.py`, `lfp_learned_frozen.json`; `results/lfp_dev_learned_frozen/` is in-sample (code check only) |
| 2026-12-17 | Frozen formula baselines run once on the fresh set (secondary) | 9 of 11 hypotheses significant: LFP better in FL also when the baseline gets the names; plain-formula posteriors beat TriCoCo and FPCC in CC; LFP features add no CC gain; 3.9 |
| 2026-12-17 | Diagnosis of the weak pooled CC F1; expected-F1 decision rule tried on dev | cause: one threshold for all bugs and a few huge Closure bugs; the rule is **negative** (not adopted); 3.10 |
| 2026-12-17 | First targeted search for prior work on CC detection from a fault posterior | JBI-FPPD has the same core idea for product lines; claim must be narrowed; `paper/related_work_matrix.md` section D |
| 2026-12-17 | Generative (Bayesian) fault posteriors as baseline on dev | LFP better in both tasks; but with spectra alone learning gives **no CC gain**; 3.11 |
| 2026-12-17 | Public coverage downloaded and built; FPCC run on it | totals do not match the TriCoCo paper; TriCoCo / EVANS training started; section 6 |
| 2026-12-17 | Bayesian baselines frozen on dev; secondary hypotheses and their reading written before the fresh run | `paper/preregistration_fresh.md` addendum 5, `lfp_bayes_fresh.py`, `lfp_bayes_frozen.json`; `results/lfp_dev_bayes_frozen/` is in-sample for the learned models and tau (code check only) |
| 2026-12-17 | Frozen Bayesian baselines run once on the fresh set (secondary) | all 11 hypotheses significant; learning helps CC also with spectra alone, **unlike dev**; weaker without Closure (full LFP vs multi p = 0.15); 3.12 |
| 2026-12-18 | RQ3 frozen on dev (two-step routes with fixed formulas and with the re-trained learned ranker); hypotheses, equivalence margin and reading written before the fresh run | `paper/preregistration_fresh.md` addendum 6, `lfp_rq3_fresh.py`, `lfp_rq3_frozen.json`; `results/lfp_dev_rq3_frozen/` is in-sample (code check only) |
| 2026-12-18 | Frozen RQ3 comparison run once on the fresh set (secondary) | direct beats detect-then-DStar; **equivalent** to two steps with the learned ranker in all six comparisons (margin 0.80-1.25); spectra-only with soft weights 5 % better than direct, borderline; 3.13 |
| 2026-12-19 | RQ5 breakdown by failing / CC tests, size and project (post hoc) | LFP fails on bugs without CC tests (flags tests in 19 of 21) and under-flags huge Closure bugs; beats TriCoCo in every other group; 3.14 |
| 2026-12-19 | Pipeline finished: final v1.2 test and Siemens tables of TriCoCo / EVANS / FPCC | same picture as interim; FPCC beats TriCoCo per bug on both; section 6 |
| 2026-12-19 | Second related-work search; LFP-2 (posterior trained on fault and CC labels) started on dev + fresh; v1.2 test inputs being built | nothing new beyond A1-A17 / D1-D8; CORE's test-code semantics overlap with our name features; `paper/related_work_matrix.md` E; `lfp2.py`, `lfp_build_test.py` |
| 2026-12-20 | Public-coverage comparison finished | FPCC 59.4 vs TriCoCo 44.1 (published 55.2); EVANS not reproducible even with an oracle threshold (67.2 vs 68.2 published); 3.15 |
| 2026-12-20 | LFP-2 (joint training on fault and CC labels) on dev + fresh | **negative**, not adopted; 3.16 |
| 2026-12-20 | LFP-C (learned decision stage) and more training data on dev + fresh | **negative**, not adopted; 3.17 |
| 2026-12-20 | Hypotheses for frozen LFP on the v1.2 test bugs written before the run | `paper/preregistration_fresh.md` addendum 7, `lfp_test_eval.py`; `results/lfp_dev_v12/` is in-sample (code check) |
| 2026-12-20 | Frozen LFP run once on the 302 v1.2 test bugs | **all six hypotheses confirmed**; per-bug F1 0.557 vs TriCoCo 0.357 and FPCC 0.453; median rank 9 vs Ochiai 19; 3.18 |
| 2026-12-20 | English paper draft 1 written (about 7,000 words, all sections, Tables 1-9, Figure 1); run time measured on 39 v1.2 test bugs | `paper/draft.md`, `paper/fig1_overview.svg`, `lfp_time.py`, `results/lfp_runtime.txt`; main tables compared with the result files; tuned variants of TriCoCo and EVANS are reported too. Open: full texts of CORE / DEFACC, references marked C, archive with DOI, venue and authors |
| 2026-12-20 | Post hoc check on bugs with CC tests only, so the F1 convention for bugs without CC tests plays no role | LFP and LFP-noname still beat TriCoCo and FPCC on both held-out sets (p_holm <= 0.003); `lfp_withcc.py`, `results/lfp_withcc.txt` |
| 2026-12-20 | References completed from Crossref (CORE author list corrected); DEFACC read; effect of test-level folds measured on dev | 3.19; `lfp_protocol.py`, `results/lfp_dev_protocol_{ab,c}.txt`; draft 5.1, 6, 7, 8 revised. Open: full text of CORE, authors of reference 7 |
| 2026-12-20 | CORE full text and code read; its data set-up reproduced on dev with a simple forest; authors added to the draft | 3.19, draft 5.1 with new Table 7 (later tables renumbered), `results/lfp_dev_protocol_core.txt`. Open: name spelling (Khazaei / Khazaee Sabor), e-mails, venue |
| 2026-12-20 | Paper moved to the Springer Nature LaTeX template (v3.1, `sn-basic`, author-year) for EMSE | `paper/emse/` (main.tex, references.bib, class and style). All numbers compared with the draft; references, citations, braces and table columns checked by script. **Not compiled yet**: no LaTeX on this machine. Abstract cut to 250 words. Open: TODOs in main.tex (names, e-mails, funding, data DOI); EMSE author instructions not read (page needs a login) |
| 2026-12-20 | Paper compiled (19 pages, no undefined references, no overfull boxes) and every page looked at | Tectonic 0.17.0 in `work/tools`; build with `paper/emse/build.sh` -> `work/tex/main.pdf`. The class needs its `pdflatex` option also under XeTeX and does not work with `adjustbox`. First author: Khazaei (confirmed by the owner) |
| 2026-12-20 | Zenodo package built and tested (not published) | `paper/artifact/` (builder, README, licences, `reproduce.sh`, `zenodo.json`); archives in `work/zenodo/`: code and results 5 MB, trace features 1.85 GB, raw traces 2.1 GB, 617 bugs. Unpacked in a new folder with a new Python environment: weights and thresholds identical, per-bug results of V2-fresh and V1-test identical. Left out: `fld.tsv` (no licence), public GZoltar coverage, authors' code, flaky-test work. Open: owner confirms the licences (MIT, CC BY 4.0), uploads and puts the DOI into `main.tex` |
| 2026-12-20 | Word version of the paper | `python3 paper/emse/make_docx.py` -> `work/tex/main.docx` (generated from `main.tex`, which stays the master; needs `work/tools/pandoc` and the CSL file there). 15 pages in LibreOffice, not opened in Word itself. Schema check passed; all 367 decimal and thousands numbers before the references are the same as in the PDF. Open places are marked yellow. The style gives no DOI for conference papers and no URL for JBI-FPPD |
| 2026-12-21 | Third held-out set started: BugsInPy (owner agreed) | Protocol `paper/preregistration_bugsinpy.md`, written before any method ran. New tracing pipeline in `experiments/bugsinpy/` (C line tracer, pytest plugin, one Docker container per bug, no network for tests), writes efl-dataset-v3; 244 bugs of 12 pure-Python projects. The older `benchmarks_datasets/bugsinpy_instrumenter` was not used (one process per test, v2 format). Run: `experiments/bugsinpy/run_all.sh` (unit `bip-all`, resumable), then `experiments/method/lfp_bugsinpy.py`, then `lfp_eval.py run bugsinpy` once. Pilot: cookiecutter-1 does not reproduce (its bug needs a non-UTF-8 locale) |
| 2026-12-21 | BugsInPy finished and evaluated once; result added to the paper | 3.20: four of six hypotheses hold, the two on CC detection without names fail. `paper/emse/main.tex`: new RQ6 (Section 5.6, Tables 11 and 12), abstract, contributions, data, threats, conclusion. PDF 21 pages, Word 16 pages, all decimal numbers equal in both. Repaired before the evaluation, without method output: test files with unusual names (httpie-5, scrapy-26, scrapy-36 redone). Replication package extended with the Python bugs (848 bugs), still not published |
| 2026-12-21 | Replication archives rebuilt with the 231 Python bugs and tested | Unpacked in a new folder (project Python environment, not a new one): `reproduce.sh python` starts from the trace features and gives per-bug results identical to the shipped ones. `fresh`, `v12` and `train` were not repeated after the rebuild. Not published |
| 2026-12-24 | Method and novelty reviewed; LFP-R developed on the 750 used bugs; fourth held-out set fixed and traced; nine hypotheses registered | 3.21; `lfpx*.py`, `lfpx_frozen.json`, `paper/preregistration_v3new.md` part B |
| 2026-12-24 | LFP-R evaluated once on V3-new; paper extended | **five of nine hypotheses hold**; 3.22. `paper/emse/main.tex`: Section 3.5, RQ7 (Section 5.7, Tables 13-15), abstract, contributions, threats, conclusion, four missing related papers |
| 2026-12-24 | Replication package extended with LFP-R and V3-new | `lfpx_repro.py` recomputes LFP-R, LFP-R-noname and the retrained LFP from the trace features: identical on all 155 bugs. The direct classifier is not shipped, only its per-bug results. Not published |
| 2026-12-24 | All three archives rebuilt (1085 bugs) and tested in a new folder | `reproduce.sh quick` and `v3new`: identical results on V3-new. `fresh`, `v12`, `python` and `train` not repeated after this rebuild. Not published |
| 2026-12-29 | Omission faults: label rule, bugs and seven hypotheses fixed before any run | Bugs excluded so far because the fix only adds code. Rule (executable lines next to the insertion, `om_labels.py`) agrees with the manual labels of v1.2: 113 bugs, common line 94 %, CC F1 0.90 mean / 1 median, same Ochiai rank 87 %. `paper/preregistration_omission.md`, `om_eval.py` |
| 2026-12-29 | LFP-R evaluated once on omission faults | **five of seven hypotheses hold**; 3.23, `results/omission/` |
| 2026-12-30 | Paper restructured around LFP-R; omission result added | LFP-R is the method, LFP its first version (Section 3.5); five research questions instead of seven, each over all sets; 11 tables instead of 15; all 34 primary hypotheses (26 hold) in Tables 5 and 9. Precision/recall, Top-3/5 and per-set tables moved out of the text (they are in `results/`). Values of Tables 4, 5, 8, 9 compared with the per-bug results: no mismatch. |
| 2026-12-30 | Word version and package files updated to the new paper | `make_docx.py`: 11 tables, all 449 decimals equal to the PDF. `om_repro.py`: LFP-R, LFP-R-noname and retrained LFP recomputed on the 126 omission bugs from the trace features and `results/omission/labels.json`: identical. `reproduce.sh omission`, README table numbers |
| 2026-12-30 | Code archive rebuilt (5.6 MB) and the whole package tested in a new folder | Data and trace archives unchanged (they already hold all 1085 bugs). Checksums of all three archives OK; `reproduce.sh quick`, `omission`, `v3new`, `fresh` and `python`: identical results. `v12` and `train` not repeated. Log: `work/zenodo/reproduction-test-2026-12-30.log`. Not published |
