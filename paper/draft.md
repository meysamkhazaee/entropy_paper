# One Posterior, Two Tasks: Detecting Coincidentally Correct Tests and Localizing Faults with a Fault Posterior Learned from Past Bugs

**Meysam Khazaei**, **Saeed Parsa**
School of Computer Engineering, Iran University of Science and Technology, Tehran, Iran

<!-- Authors: confirm spelling of the first name entry, affiliation, e-mails, ORCID and corresponding author. -->
<!-- Draft 1, 2026-12-20. [TODO ...] marks what is missing. Every number comes from a file in experiments/method/results/ (map in Appendix A). -->

## Abstract

**Context.** A passing test is coincidentally correct (CC) when it executes the faulty code and still passes. CC tests mislead spectrum-based fault localization, and recent detectors train a neural model on the tests of each faulty program to find them.
**Objective.** We study the opposite direction. If we knew how likely each program point is to be faulty, the probability that a passing test is CC would follow directly.
**Method.** We present LFP, a linear model that learns a probability distribution over the location of the fault (a *fault posterior*) from past bugs with known fixes. For a new bug, the posterior mass a passing test executes is its CC probability, and the posterior mass of a line is its suspiciousness. The target bug needs no fault or CC label.
**Results.** We froze the model and wrote down our hypotheses before running it on two sets of Defects4J bugs. On 302 bugs of Defects4J v1.2, LFP reaches a mean per-bug F1 of 0.557, against 0.357 for our re-implementation of TriCoCo, a recent neural detector that also needs no CC labels, and it ranks the first faulty line at a median position of 9, against 19 for Ochiai. On 171 bugs added in Defects4J v2, mostly from projects not used for training, the F1 values are 0.512 and 0.342 (0.509 for LFP on the 168 bugs TriCoCo finished). A variant that ignores all names confirms the same hypotheses. When both use the same learned ranker, detecting and treating CC tests before localization brings no relevant gain over ranking by the posterior.
**Conclusion.** One small, interpretable model serves both tasks. Its main weaknesses are bugs without any CC test and very large test suites in which nearly all passing tests are CC.

## 1. Introduction

Spectrum-based fault localization (SBFL) ranks program elements by how strongly their execution is associated with test failure. It assumes that passing tests speak for the code they execute. A *coincidentally correct* (CC) test breaks this assumption: it executes the faulty code, but the fault does not show in its outcome. CC tests are common. In Defects4J, Abou Assi et al. [1] found many times more CC tests than failing tests. Our data agree: 88,248 of the 450,135 passing tests of our main evaluation set are CC, next to 753 failing tests.

A large body of work therefore tries to detect CC tests, so that they can be removed or relabelled before localization. Early approaches rely on heuristics over suspicious program elements [2], later ones on clustering and classifiers [3, 4]. The most recent detectors are neural. TriCoCo [5] trains a triplet network on the coverage of the tests of one faulty version, and EVANS [6] treats the problem as positive-unlabelled learning. Others are trained on tests with known CC labels [15, 23]. Such labels require knowing the fault, so they are missing exactly when a developer needs the detector. All of these approaches ask the same question: *which passing tests look like failing tests?*

We start from the definition instead. A passing test is CC exactly when it executes a faulty element. CC detection is thus a question about the location of the fault. If a probability distribution over this location were available, the CC probability of a test would be the probability mass of the elements it executes, and nothing else would have to be learned about tests. Fault localization needs the same distribution. The two tasks, usually chained one after the other, become two readings of one object (Figure 1).

This raises three questions. Is there a distribution good enough to compete with dedicated detectors? Does learning it from past bugs pay, compared with deriving it from a fixed formula or a generative model? And is a separate CC-detection step still useful for localization?

We answer them with **LFP** (learned fault posterior), a conditional logit model with 22 features. It learns from past bugs, for which the fix is known, how much evidence each feature gives about the location of the fault. Deriving false-pass decisions from a fault posterior is not new in itself: a recent repository does it for product configurations in software product lines, with a generative model inferred separately for each case [7]. We found no work that learns the posterior from past bugs, applies it to test cases, and tests it on real bugs against a dedicated CC detector.

**Contributions**

1. **A formulation** that obtains CC detection and line ranking from one fault posterior learned from past bugs (Section 3), and evidence that the route from posterior to CC tests does not depend on our particular features: posteriors learned from plain SBFL formulas also outperform TriCoCo.
2. **LFP**, a small and interpretable model, with a variant, LFP-noname, that uses no identifier names.
3. **An evaluation on 473 bugs with hypotheses fixed in advance.** Models, thresholds and hypotheses were committed to version control before each held-out run, and each run was made once. All six hypotheses hold on both sets.
4. **An analysis of the usual two-step pipeline.** Treating detected CC tests before ranking is equivalent to ranking by the posterior directly when both sides use the same learned ranker. Perfect CC labels would help a lot, so the bottleneck is detection error.
5. **A replication** of TriCoCo and EVANS on our traces and on public coverage data, including a negative result for EVANS.

## 2. Background

### 2.1 Coincidental correctness

Let a faulty program have a set of tests $T = T_F \cup T_P$ with failing tests $T_F$ and passing tests $T_P$. Let $E$ be the program points (the units of our instrumentation), $\mathrm{cov}(t,e) \in \{0,1\}$ whether test $t$ executes point $e$, and $F \subseteq E$ the faulty points. Following the definition used by recent detectors [5, 6], a passing test is CC if it executes the fault:

$$\mathrm{CC}(t) \iff t \in T_P \ \wedge\ \exists e \in F: \mathrm{cov}(t,e) = 1. \qquad (1)$$

This is the weak form of CC. It does not require that the program state was infected [1].

### 2.2 The usual two-step pipeline

A detector first labels passing tests as CC. The detected tests are then *removed* from the spectrum or *relabelled* as failing, and an SBFL formula such as Ochiai or DStar ranks the program elements. The quality of the second step depends on the errors of the first. Relabelling is especially sensitive: every false alarm adds a "failing" test that does not execute the fault.

### 2.3 Motivating example

Table 1 shows a constructed program with five points and the fault at $e_3$. The failing test $t_1$ executes $e_1, e_2, e_3$. Three tests pass.

**Table 1.** Constructed example. The last two columns show an assumed posterior and the resulting CC probabilities.

| | $e_1$ | $e_2$ | $e_3$ (fault) | $e_4$ | $e_5$ | outcome | $p(t)$ | CC? |
|---|---|---|---|---|---|---|---|---|
| $t_1$ | 1 | 1 | 1 | 0 | 0 | fail | – | – |
| $t_2$ | 1 | 1 | 0 | 1 | 0 | pass | 0.30 | no |
| $t_3$ | 1 | 0 | 1 | 0 | 1 | pass | 0.80 | yes |
| $t_4$ | 1 | 0 | 0 | 1 | 1 | pass | 0.10 | no |
| posterior $\pi$ | 0.10 | 0.20 | 0.70 | 0 | 0 | | | |

Counting shared points does not separate the passing tests: $t_2$ and $t_3$ share two points each with the failing test. Spectra alone cannot separate $e_2$ from $e_3$ either, since each is executed by one passing test. Suppose other evidence, such as the method around the point or its name, favours $e_3$. Then the posterior separates the tests, because it says *which* points matter, and the same numbers rank $e_3$ first. Nothing had to be learned about tests.

## 3. Approach

![Overview of LFP](fig1_overview.svg)

**Figure 1.** Overview. The posterior learned from past bugs is read in two ways for a new bug: as CC probabilities of tests and as suspiciousness of lines.

### 3.1 From a fault posterior to both tasks

Let $\pi(e)$ be the probability that the fault is located at point $e$, with $\sum_e \pi(e) = 1$. If the fault is a single point drawn from $\pi$, Equation (1) gives the probability that a passing test is CC:

$$p(t) = \Pr[\mathrm{CC}(t)] = \sum_{e \in E} \pi(e)\,\mathrm{cov}(t,e). \qquad (2)$$

We predict CC if $p(t) \ge \tau$. The suspiciousness of a source line $\ell$ is the mass of its points:

$$s(\ell) = \sum_{e \in \ell} \pi(e). \qquad (3)$$

Two properties of Equation (2) matter later. For faults that span several points, it is an approximation, because a test may execute only some of them. And since $\pi$ always sums to one, the model cannot express that *no* passing test reaches the fault unless it puts its mass on points that only failing tests execute (Section 5.5).

### 3.2 Learning the posterior

The candidates of a bug are all points executed by at least one failing test. Each candidate has a feature vector $x(e)$, and the posterior is a softmax over the candidates of the same bug:

$$\pi(e) = \frac{\exp(w^\top x(e))}{\sum_{e'} \exp(w^\top x(e'))}. \qquad (4)$$

This is a conditional logit model: the points of one bug compete with each other, and no comparison across bugs is needed. The weights $w$ are learned from past bugs $b$ with known faulty points $F_b$ by minimizing

$$-\frac{1}{|B|}\sum_{b \in B} \log \sum_{e \in F_b} \pi_b(e) + \lambda \lVert w \rVert^2. \qquad (5)$$

The inner sum rewards mass on any faulty point, so the model is not forced to spread it over all of them. Features are standardized with every bug weighted equally. We use $\lambda = 0.1$ and 400 steps of Adam with learning rate 0.05.

The threshold $\tau$ is chosen on the training bugs, from a grid between 0.05 and 0.95, to maximize the sum of pooled and mean per-bug F1. It is the only place where CC labels of past bugs are used. They follow from the known fixes.

For a new bug, the model needs coverage, execution counts, test outcomes and names. It never uses the fault or any CC label of that bug. It is, however, trained on labelled bugs, so we do not call it unsupervised.

### 3.3 Features

**Table 2.** Feature groups. Scores marked † enter as the negative logarithm of their rank within the bug.

| Group | Features | LFP | LFP-noname |
|---|---|---|---|
| Point spectra | DStar†, Ochiai†, Op2†, information gain (value and rank†), shares of failing and passing tests that execute the point, number of passing tests (log), executed by every failing test | ✓ | ✓ |
| Method and file context | Ochiai† and information gain† of the method and of the file, best Ochiai† inside them, their number of candidate points (log) | ✓ | ✓ |
| Execution counts | mean log count in failing runs, and its difference to passing runs | ✓ | ✓ |
| Code | point belongs to a constructor or static initializer | ✓ | ✓ |
| Names | token overlap of failing test class and source file; share of the method's name tokens that occur in failing test names | ✓ | – |
| Execution order | recency of the point and its method in failing runs; surprisal of the transitions into the point under a bigram model of the passing runs; Ochiai† of transitions; transitions unseen in passing runs | – | ✓ |

Scores of different formulas and bugs live on different scales. Ranks within a bug make them comparable, and the logarithm keeps the resolution at the top of the list.

Names need care. The failing tests of Defects4J bugs are often written together with the fix, so their names may point to the fault more clearly than in practice. LFP-noname avoids this risk. It includes execution-order features because they helped it on the development data; they did not help the variant with names.

The model is readable. In LFP, the largest weights belong to the similarity of test class and file name (0.78), the best Ochiai rank within the method (0.46) and the Op2 rank (0.45). In LFP-noname, they belong to the Op2 rank and the best Ochiai rank within the method (both 0.44), followed by that within the file (0.34).

### 3.4 A fixed-formula counterpart

To separate the value of the *route* (Equation 2) from the value of *learning*, we also use FPCC, a posterior without learned weights. It sets $\pi(e) \propto \mathrm{rank}_{\mathrm{DStar}}(e)^{-1.25}$ over the points executed by every failing test and predicts CC if $p(t) \ge 0.3$. Its two constants were chosen on the development bugs.

## 4. Study design

### 4.1 Research questions

- **RQ1 (CC detection).** How well does LFP detect CC tests compared with TriCoCo, a fixed-formula posterior and label-free heuristics?
- **RQ2 (fault localization).** How well does LFP rank the faulty line compared with SBFL formulas and with learned combinations of them?
- **RQ3 (one posterior or two steps).** Does detecting and treating CC tests before ranking improve on ranking by the posterior directly?
- **RQ4 (why it works).** Does learning the posterior pay, and which evidence contributes?
- **RQ5 (limits).** Does LFP work on projects absent from training, and on which bugs does it fail?

### 4.2 Bugs and traces

**Table 3.** Data sets.

| Set | Source | Bugs traced | Evaluated | Passing / failing tests | CC tests | Role |
|---|---|---|---|---|---|---|
| Dev | v1.2, 20 % of each project | 77 | 76 | 95,613 / 159 | 12,473 | all training and tuning |
| **V1-test** | v1.2, the other 80 % | 311 | 302 | 450,135 / 753 ‡ | 88,248 | held out |
| **V2-fresh** | v2 bugs of 8 projects | 229 | 171 | 158,858 / 422 | 51,939 | held out |

‡ The test counts include one bug without a candidate point (Mockito-15), which is excluded from the comparison.

We use Defects4J [8]. Dev and V1-test come from the 395 bugs of version 1.2 (Chart, Closure, Lang, Math, Mockito, Time), the benchmark of TriCoCo and EVANS, without seven bugs deprecated since. The split was drawn at random per project before any method ran. V2-fresh holds bugs that later versions added: 43 further Closure bugs and 186 bugs of seven projects that are not in Dev (Cli, Codec, Compress, Csv, Gson, JacksonCore, JxPath).

We instrumented the classes relevant to each bug and ran the relevant tests, recording the sequence of executed points. Faulty points are the points on lines changed or removed by the Defects4J fix, plus, for fixes that add code, the manually labelled candidate lines of Pearson et al. [13], which exist for v1.2 only. Bugs without a usable label are excluded. On V2-fresh this removes 58 of 229 bugs, 57 of them because the fix only adds code and no omission label exists. We therefore make no claim about pure omission faults. Six V2-fresh bugs have no faulty line that can be ranked and count only for CC detection.

On V1-test, 305 bugs have LFP inputs and 303 have results of all competitors; 302 have both. Mockito-15 has no LFP input, because its failing tests cover no candidate point. Counting it as a failure of LFP changes none of the conclusions.

### 4.3 Compared methods

**CC detection.**
- **TriCoCo** [5], re-implemented from the published code, with its released decision rule. As a check, we compared it with the published F1 on Defects4J v1.2 (Section 5.1). We also report it with a decision threshold tuned on Dev. On V2-fresh it did not finish on three Closure bugs within our limit of four hours per bug, so comparisons with it use 168 bugs.
- **EVANS** [6], our completion of the public artifact, also reported with a threshold tuned on Dev. We could not reproduce its published results and draw no conclusion about its merit (Section 7).
- **FPCC** (Section 3.4).
- **Label-free heuristics:** Tech-I and Tech-II [2], coverage similarity to the failing tests, and "every passing test is CC".

**Fault localization.** Ochiai and DStar, and learned combinations of 30 published SBFL formulas in the spirit of MULTRIC, FLUCCS and CombineFL [9–11]: RankSVM, conditional logit and a small neural network, each with and without LFP's two name features. They are our own implementations of the idea, not the original tools.

**Generative posteriors.** To test whether learning pays, we transferred the idea of Bayesian diagnosis [7, 12] to tests: an executed faulty point causes a failure with unknown probability. We consider one fault (closed form) and several faults (sampling, checked against full enumeration on small cases).

### 4.4 Measures

For CC detection, we use the F1 of each bug and report its mean (**per-bug F1**, primary). A bug without CC tests counts as 1 if nothing is predicted and as 0 otherwise. **Pooled F1** sums the decisions of all bugs. It is dominated by a few bugs with thousands of tests: on V2-fresh, five bugs hold 53 % of all CC tests. For comparison with published numbers, we also give the F1 computed from the averaged precision and recall of each project, as in the script of the competing papers.

For localization, we use the rank of the first faulty line, with ties averaged: mean, median, and Top-$k$. Tests use the logarithm of the rank; effects are given as the geometric mean of the rank ratio.

### 4.5 Hypotheses fixed in advance

For each held-out set, we committed the frozen models, thresholds, evaluation code and hypotheses to the repository before the run, and ran the evaluation once. The protocol is self-imposed; it was not registered with a third party. On both sets the six **primary hypotheses** are the same: LFP and LFP-noname each differ (1) from FPCC in per-bug F1, (2) from TriCoCo in per-bug F1, and (3) from Ochiai in the rank of the first faulty line. We use two-sided Wilcoxon signed-rank tests over bugs with Holm correction over the six.

The order of events matters for reading the results:

1. LFP was developed on Dev only (about 35 configurations) and frozen on 16 December 2026.
2. It was run on V2-fresh (primary hypotheses).
3. The learned formula combinations, the generative posteriors and the comparison with two-step pipelines were added later. They were developed on Dev, frozen, and run once on V2-fresh, whose LFP results were then known. We call these results **secondary**.
4. Three attempts to improve LFP, developed on Dev and V2-fresh, failed and were dropped (Section 6).
5. The unchanged model of step 1 was run on V1-test (primary hypotheses). The competitors' results on V1-test had been known before LFP was designed.

Confidence intervals are 95 % bootstrap intervals over bugs.

## 5. Results

### 5.1 RQ1: CC detection

**Table 4.** CC detection. Best value per column in bold.

| Method | V1-test: per-bug F1 | pooled F1 | pooled P / R | V2-fresh: per-bug F1 | pooled F1 |
|---|---|---|---|---|---|
| **LFP** | **0.557** | **0.497** | 0.594 / 0.427 | 0.512 | 0.359 |
| **LFP-noname** | 0.499 | 0.474 | 0.479 / 0.470 | **0.527** | 0.411 |
| FPCC | 0.453 | 0.353 | 0.454 / 0.289 | 0.439 | 0.260 |
| TriCoCo | 0.357 | 0.135 | 0.733 / 0.074 | 0.342 § | 0.100 § |
| TriCoCo, threshold tuned on Dev | 0.353 | 0.176 | 0.504 / 0.106 | 0.352 § | 0.134 § |
| Coverage similarity | 0.387 | 0.389 | 0.254 / 0.829 | 0.460 | **0.540** |
| Tech-II | 0.371 | 0.407 | 0.279 / 0.753 | 0.420 | 0.510 |
| Tech-I | 0.352 | 0.351 | 0.214 / 0.963 | 0.384 | 0.494 |
| Every passing test | 0.299 | 0.328 | 0.196 / 1.000 | 0.355 | 0.493 |
| EVANS (our completion) | 0.165 | 0.097 | 0.549 / 0.053 | 0.152 § | 0.005 § |
| EVANS, threshold tuned on Dev | 0.299 | 0.341 | 0.216 / 0.811 | 0.331 § | 0.476 § |

§ On the 168 bugs where TriCoCo and EVANS finished. LFP and LFP-noname reach a per-bug F1 of 0.509 and 0.525 there.

**Table 5.** Primary hypotheses on CC detection. Better / worse: number of bugs.

| Comparison (per-bug F1) | V1-test: better / worse | mean difference | $p_{Holm}$ | V2-fresh: better / worse | mean difference | $p_{Holm}$ |
|---|---|---|---|---|---|---|
| LFP vs TriCoCo | 170 / 56 | 0.200 [0.152, 0.246] | < 0.0001 | 89 / 32 | 0.167 [0.104, 0.229] | < 0.0001 |
| LFP vs FPCC | 154 / 63 | 0.103 [0.067, 0.141] | < 0.0001 | 71 / 39 | 0.073 [0.036, 0.111] | 0.0001 |
| LFP-noname vs TriCoCo | 156 / 72 | 0.142 [0.095, 0.189] | < 0.0001 | 87 / 35 | 0.183 [0.119, 0.247] | < 0.0001 |
| LFP-noname vs FPCC | 124 / 93 | 0.046 [0.009, 0.084] | 0.0083 | 70 / 45 | 0.088 [0.050, 0.127] | 0.0001 |

All four hypotheses on CC detection hold on both sets. On V1-test, LFP has a higher mean per-bug F1 than TriCoCo and FPCC in each of the six projects. TriCoCo is precise but finds few CC tests: its pooled recall is 0.074. Tuning its threshold on Dev does not change this picture. Tuning helps EVANS, but only to about the level of declaring every passing test CC.

Pooled F1 tells a different story on the two sets. LFP is best on V1-test. On V2-fresh, it is below coverage similarity (0.540) and even below declaring every passing test CC (0.493). The interval of LFP is wide, [0.22, 0.53], and the difference to coverage similarity is not significant, −0.18 [−0.39, 0.07]. Section 5.5 traces this to a few very large bugs.

**Comparison with published numbers.** Table 6 uses the averaging of the competing papers. Our TriCoCo is below its published mean (49.3 vs 55.2), above it in Mockito and Math, and far below it in Closure. LFP exceeds the published TriCoCo value in five of six projects. It is slightly below the published mean of EVANS (67.0 vs 68.2), which we could not reproduce. Published values come from other traces and 395 bugs, so only the comparisons on the same traces are controlled.

**Table 6.** F1 (%) from averaged precision and recall per project, V1-test. Published values are for all 395 bugs of v1.2 and other traces.

| Method | Chart | Closure | Lang | Math | Mockito | Time | Mean |
|---|---|---|---|---|---|---|---|
| LFP | 74.1 | 63.9 | 72.7 | 68.2 | 65.8 | 57.4 | 67.0 |
| LFP-noname | 56.8 | 59.5 | 68.4 | 61.6 | 66.5 | 55.3 | 61.4 |
| FPCC | 57.1 | 55.6 | 62.6 | 58.1 | 62.9 | 54.5 | 58.4 |
| TriCoCo (ours) | 58.7 | 32.9 | 57.9 | 49.2 | 45.5 | 51.5 | 49.3 |
| TriCoCo (published) | 71 | 48 | 64 | 46 | 44 | 58 | 55.2 |
| EVANS (ours) | 32.5 | 12.4 | 24.9 | 26.8 | 8.5 | 14.3 | 19.9 |
| EVANS (published) | 71 | 68 | 67 | 75 | 76 | 52 | 68.2 |

**Detectors trained on CC labels.** CORE [15] reports a mean F1 of 79.2 over the six projects, and 84.0 when DEFACC [16] augments its training data. These values answer a different question, because CORE is trained on CC labels of tests of the bug it is evaluated on. According to the paper, the tests of all 395 bugs are pooled, non-CC tests are sampled down to the number of CC tests, and the result is split into ten equal folds of tests. The scripts in the public artifact follow another procedure, which also uses such labels: for each evaluated bug, a separate coverage network is trained on the true CC labels of a part of its passing tests and applied to the rest. To obtain these labels, one must know where the fault is. With coverage as the only input, the EVANS authors measured an F1 of only 34–41 % for CORE [6].

We measured how much such a design matters, with one random forest on 11 simple coverage features of each test (75 Dev bugs, post hoc; Table 7).

**Table 7.** The same classifier and features under different evaluation designs (Dev). Balanced: non-CC tests sampled as in the CORE paper, range over five samples.

| Design | Folds over bugs | Folds over tests | Every passing test |
|---|---|---|---|
| All tests, per-bug F1 | 0.411 | 0.851 | – |
| All tests, pooled F1 | 0.317 | 0.974 | – |
| Balanced, pooled F1 | 0.48–0.55 | 0.99 | 0.67 |
| Balanced, mean of project F1 | 0.63–0.67 | 0.97 | 0.54 |

Labelled tests of the target bug are enough to make a trivial classifier look almost perfect. Balancing alone also raises the F1. F1 values are therefore comparable only if the target bug is equally unlabelled in both evaluations, as it is for LFP, TriCoCo and EVANS. We did not run CORE under our protocol, so we make no statement about how it would perform there.

**Independent coverage data.** To rule out that our traces favour our methods, we repeated the comparison on public GZoltar coverage of Defects4J v1.2 [13] (348 bugs). LFP was not run there. FPCC, with its frozen constants, reaches a mean of 59.4 and TriCoCo 44.1. The route through a fault posterior thus also holds on coverage that we did not produce. These data overlap with our Dev bugs and differ from the input of the TriCoCo paper in the number of tests.

> **RQ1.** LFP detects CC tests better than TriCoCo and a fixed-formula posterior on both held-out sets, with and without names. This holds for the typical bug. On V2-fresh, pooled over all tests, simple similarity is at least as good.

### 5.2 RQ2: fault localization

**Table 8.** Rank of the first faulty line.

| Method | V1-test (302 bugs): mean / median | Top-1 / 3 / 5 / 10 | V2-fresh (165 bugs): mean / median | Top-1 / 3 / 5 / 10 |
|---|---|---|---|---|
| **LFP** | **138.5 / 9** | 36 / 91 / **123** / **160** | **118.8 / 12.5** | 27 / 49 / 57 / **77** |
| **LFP-noname** | 160.4 / 12.5 | **47** / **95** / 115 / 144 | 127.4 / 15 | **34** / **50** / **60** / **77** |
| DStar | 194.8 / 19 | 14 / 63 / 91 / 124 | 153.1 / 17.5 | 20 / 42 / 51 / 66 |
| Ochiai | 195.0 / 19 | 13 / 62 / 90 / 124 | 155.7 / 17.5 | 19 / 40 / 51 / 64 |
| Formulas + names, RankSVM | – | – | 132.2 / 17 | 20 / – / 54 / 69 |
| Formulas + names, logit ($\lambda = 0.1$) | – | – | 136.4 / 15.5 | 25 / – / 56 / 73 |
| Formulas + names, logit ($\lambda = 0.01$) | – | – | 150.1 / 16.5 | 25 / – / 56 / 70 |
| Formulas + names, neural | – | – | 137.7 / 15.5 | 24 / – / 55 / 71 |

Both primary hypotheses on localization hold on both sets ($p_{Holm} < 0.0001$). On V1-test, the rank of LFP is 0.54 times that of Ochiai [0.48, 0.62], and that of LFP-noname 0.65 times [0.58, 0.73]. On V2-fresh, the ratios are 0.73 [0.62, 0.85] and 0.71 [0.61, 0.82].

The comparison with learned formula combinations is secondary and mixed. On Dev, LFP and the combinations that also receive the name features were tied. On V2-fresh, LFP ranks the faulty line 15–18 % higher in the list than the three combinations with names fixed for this test (RankSVM, neural, and logit with $\lambda = 0.01$) ($p_{Holm} \le 0.0015$); without the Closure bugs, 10–13 % (post hoc). We conclude that LFP is at least on par with them. Absolute ranks remain high, as is usual for statement-level localization from spectra.

> **RQ2.** LFP places the faulty line clearly higher than Ochiai and DStar, with and without names. Against learned combinations of SBFL formulas with the same names, it tied on Dev and was better on V2-fresh.

### 5.3 RQ3: one posterior or two steps?

We compare direct ranking by LFP with pipelines that first treat the CC tests LFP detects. Route A then applies DStar. Its thresholds were tuned on Dev, where relabelling never helped; Route A therefore has no relabelling row in Table 9. Route B recomputes all spectra features and applies a version of LFP's ranker trained on bugs treated in the same way. Only Route B isolates the effect of the CC step, because both sides use the same kind of ranker. Since Dev had suggested a tie, we fixed an equivalence margin of [0.80, 1.25] for the rank ratio before the run.

**Table 9.** Direct ranking against two steps on V2-fresh (secondary). A ratio below 1 favours direct ranking.

| Treatment of detected CC tests, then ranker | Rank ratio direct / two steps | $p_{Holm}$ | Equivalent |
|---|---|---|---|
| A: remove, DStar | 0.75 [0.65, 0.86] | 0.0001 | no |
| A: weight by $1-p(t)$, DStar | 0.81 [0.70, 0.93] | 0.005 | no |
| B: remove, learned ranker | 1.00 [0.97, 1.03] | 1 | yes |
| B: weight, learned ranker | 1.01 [0.96, 1.05] | 1 | yes |
| B: relabel, learned ranker | 0.92 [0.82, 1.02] | 1 | yes |

Direct ranking beats Route A, but this reflects the better ranker. In Route B, all intervals lie inside the margin, also for the spectra-only variant and without Closure. The claim needs one qualification. Removal uses a cautious threshold (0.9) and changes the rank in only 51 of 165 bugs. On those bugs, the ratio is still 1.01 [0.91, 1.11], but for relabelling equivalence is not established on the affected bugs (0.86 [0.68, 1.05]). For the spectra-only variant, weighting was about 5 % better than direct ranking (ratio 1.05 [1.00, 1.11], $p_{Holm} = 0.052$).

With the *true* CC labels, the same pipeline would improve the rank by a factor of 1.8 (removal) to 2.9 (relabelling). The idea of treating CC tests is sound; the detected labels are not yet good enough. Treating more tests makes this visible: with a threshold of 0.5, LFP's ranks become worse.

> **RQ3.** With the same learned ranker, a separate CC step adds no relevant localization gain over the posterior itself. Better detection, not a different pipeline, is what could change this.

### 5.4 RQ4: why does it work?

**The route matters more than the features.** Posteriors learned from plain SBFL formulas also beat TriCoCo and FPCC in CC detection on V2-fresh: 0.506 with names and 0.494 without (all $p_{Holm} \le 0.0006$, secondary). The difference between LFP and these posteriors is not significant.

**Learning pays, with a caveat.** On V2-fresh, spectra-only LFP sees the same evidence as the generative posteriors and still detects CC tests better: 0.520 against 0.438 (several faults) and 0.414 (one fault), $p_{Holm} \le 0.005$. Its ranks are also better (ratio 0.88 to both). On Dev, however, the same comparison showed no gain in CC detection (0.435 vs 0.481 and 0.441). The threshold 0.5 that a generative model suggests performs poorly on tests (0.280). Notably, the multi-fault model also outperforms TriCoCo (0.433 vs 0.342, $p_{Holm} = 0.015$), which again points to the route as the main factor.

**Names help on some projects only.** On V1-test, names raise the per-bug F1 from 0.499 to 0.557 and lower the mean rank from 160.4 to 138.5 (descriptive). On V2-fresh, the two variants do not differ ($p = 0.70$ for F1, $p = 0.92$ for rank). Names alone are a surprisingly strong CC detector there (0.479) but a poor ranker (median rank 56.5). One explanation is that similar names lead to the right file, which is often enough to find the tests that execute the fault, but not to the right line.

**Execution order contributes little.** On Dev, order features raised the F1 of the variant without names from 0.44 to 0.52 and did not improve its ranks. Adding them to the full model did not help. On the held-out sets, spectra-only LFP and LFP-noname are close in CC detection (0.494 and 0.499 on V1-test; 0.520 and 0.527 on V2-fresh).

> **RQ4.** The step from a fault posterior to CC tests is the main factor: it works with learned, formula-based and generative posteriors. Learning adds to it on V2-fresh. Names help on V1-test and are not needed for the conclusions.

### 5.5 RQ5: limits

**Unseen projects.** Without Closure, V2-fresh contains only projects that are absent from training (137 bugs). LFP reaches 0.531 and LFP-noname 0.541 there, against 0.477 for FPCC, and mean ranks of 85.7 and 89.3 against 97.5 for Ochiai (post hoc, uncorrected $p \le 0.005$).

**Table 10.** Per-bug F1 on V2-fresh by the number of CC tests (post hoc, descriptive).

| CC tests of the bug | Bugs | LFP | LFP-noname | TriCoCo | Every passing test |
|---|---|---|---|---|---|
| 0 | 21 | 0.10 | 0.19 | 0.24 | 0.10 |
| 1–10 | 47 | 0.57 | 0.50 | 0.48 | 0.21 |
| 11–100 | 70 | 0.65 | 0.65 | 0.36 | 0.40 |
| > 100 | 33 | 0.42 | 0.52 | 0.16 | 0.63 |

**Bugs without CC tests.** LFP raises a false alarm in 19 of 21 such bugs. The cause is structural: the posterior sums to one, so tests that execute its top points always receive a high probability.

**Very large bugs.** In some Closure bugs, almost every passing test executes the fault, for example 6,977 of 7,102 in Closure-174. LFP flags only 55 of them. The ten bugs with the most errors, all from Closure, account for 75 % of LFP's wrong decisions, which explains its weak pooled F1.

**Exact localization is not required.** When the faulty line is outside LFP's top ten, the mean F1 is still 0.55, against 0.60 when it is inside (bugs with CC tests). Equation (2) sums over a region, so mass on neighbouring code that the same tests execute is enough.

> **RQ5.** LFP carries over to unseen projects. It fails on bugs without CC tests and misses most CC tests when nearly all passing tests are CC.

## 6. Discussion

**Implications for research.** CC detectors are usually compared with each other as classifiers of tests. Our results suggest that a fault localizer whose scores can be read as probabilities is also a CC detector, and a strong baseline for dedicated ones. New detectors should be compared with the posterior of a simple ranker. Detectors that learn from CC labels should be evaluated with folds over bugs, since folds over tests can double the F1 (Section 5.1).

**Implications for practice.** The model is a weighted sum that can be inspected. A developer can see both why a line is suspicious and which passing tests probably execute the fault. Such tests are useful starting points for a missing assertion.

**Cost.** Applying LFP is cheap once the tests have been traced. On a random sample of 39 V1-test bugs and one CPU core, computing the features took a median of 5 ms and at most 0.8 s per bug, and scoring all points, tests and lines at most 0.02 s. The order features of LFP-noname cost more: 0.6 s in the median, 11 s at the 90th percentile and 81 s at most. These times exclude running the instrumented tests, which every coverage-based method needs.

**What did not work.** We tried to repair the weaknesses of Section 5.5 on Dev and V2-fresh. Training the posterior jointly on fault and CC labels changed the F1 from 0.545 to 0.550 ($p = 0.09$). A second model that replaces the fixed threshold by a decision based on the context of the bug lowered it from 0.521 to 0.443. Choosing, per bug, the set of tests with the highest expected F1 brought no reliable gain on Dev. Training on more bugs (Dev and V2-fresh) did not help on Dev either. We report these attempts so that others need not repeat them. A model that can express "no passing test reaches the fault" remains open.

## 7. Threats to validity

**Internal validity.** *Re-implementation.* TriCoCo and EVANS are our re-implementations. The TriCoCo results are close to the published ones in some projects and lower in others, so part of its deficit may be ours. LFP also exceeds TriCoCo's published mean, but on different traces. We could not reproduce EVANS. Its public artifact contains neither the decision threshold nor the progressive fine-tuning step, and provides coverage data for a sample of one project only. We completed the missing steps from the paper. Even the best threshold per bug, chosen with the true labels, gave 67.2 on public coverage, below the published 68.2. We therefore make no claim of superiority over EVANS.
*Different information.* LFP learns from the fixes of past bugs, whereas TriCoCo uses only the tests of the target bug. The comparison shows what past fixes are worth, not that one learning algorithm is better than the other. FPCC, which uses past bugs only to set two constants, also outperforms TriCoCo.
*Knowledge of the data.* The results of the competitors on V1-test were known when LFP was designed, and those of LFP on V2-fresh when the secondary experiments were designed. Models and settings were nevertheless chosen on Dev only.

**Construct validity.** *Definition of CC.* Like recent detectors, we call every passing test that executes a faulty point CC, even if the fault could not have been triggered. *Fault labels* come from the fixes, which may contain unrelated changes; pure omission faults are excluded where no label exists. *Names* of failing tests may reveal the fault, because the tests are often written with the fix. All primary hypotheses therefore also use LFP-noname. *Conventions.* The score for bugs without CC tests affects per-bug F1. We use the convention of the published evaluation script. As a check added afterwards, we repeated the four comparisons on the bugs that have CC tests, where the convention plays no role. All differences remain significant on both sets ($p_{Holm} \le 0.003$): LFP reaches 0.570 against 0.355 for TriCoCo on V1-test (267 bugs) and 0.568 against 0.357 on V2-fresh (147 bugs).

**External validity.** All bugs are from Java projects in Defects4J, most of them with one failing test. V1-test shares its projects with the training data; V2-fresh covers seven unseen projects, all of them Java libraries or tools.

**Conclusion validity.** Bugs of one project are not independent, and Wilcoxon tests ignore this. We report per-project values and results without Closure.

## 8. Related work

**Detecting CC tests.** Masri and Abou Assi [2] introduced heuristics that derive a CC likelihood from suspicious program elements. Clustering [3] and ensembles of random forests [4] followed. Recent work is neural: NeuralCCD [23] combines several feature groups; ContraCC [14] uses contrastive learning; CORE [15] combines coverage and expert features with semantic representations of test code and focal methods; TriCoCo [5] trains a triplet network; EVANS [6] uses two-stage positive-unlabelled learning; and DEFACC [16] generates additional CC samples to balance the training data of other detectors. NeuralCCD, CORE and DEFACC need tests with known CC labels; TriCoCo and EVANS do not. LFP differs in the object it learns: the location of the fault, not the class of a test.

**CC inside fault localization.** Bandyopadhyay and Ghosh [17] alternate between ranking statements and removing likely CC tests, with feedback from the tester. Zhou et al. [18] estimate a CC probability from data and control flow and use it for localization. Both go from CC to the fault. We go from the fault to CC.

**Probabilistic fault localization.** BARINEL [12] models components that fail only intermittently, which is how CC appears in diagnosis. SmartFL [19] infers fault probabilities from a factor graph over program values. Kang et al. [20] derive SBFL formulas from a Bayesian view of debugging. None of them, as far as we found, reports CC tests. The closest work is JBI-FPPD [7], a recent repository for software product lines. It samples a joint posterior over faulty statement groups and calls a product false-passing if the posterior probability that it contains a fault is at least 0.5. Our work differs in three ways: the posterior is learned from past bugs, the decision is about test cases, and the evaluation uses real bugs and dedicated CC detectors. Our generative baselines transfer its idea to tests.

**Learned fault localization.** MULTRIC [9], FLUCCS [10], DeepFL [21] and CombineFL [11] learn to combine suspiciousness scores and other features. LFP belongs to this family as a ranker, and we claim no novelty for learning to rank or for name similarity. A recent survey covers the field up to large language models [22]. We do not compare with LLM-based localizers, which work mostly at method level and use the source code.

## 9. Conclusion

A passing test is coincidentally correct if it executes the fault, so a model of where the fault is also says which tests are coincidentally correct. We learned such a model from past bugs. On two held-out sets with 473 bugs in total, it detected CC tests better than TriCoCo and ranked faulty lines higher than Ochiai, under hypotheses fixed in advance. A separate detection step before localization brought no relevant gain with the same ranker, although perfect CC labels would. The open problem is calibration: recognizing bugs that have no CC tests at all, and bugs in which almost every passing test is one.

## Data availability

Code, frozen models, the committed hypotheses, per-bug results and a log of all experiments, including failed ones, are in our repository. [TODO archive with DOI; state how the traces can be obtained.]

## References

<!-- Checked against Crossref on 2026-12-20, except where marked C. -->

1. R. Abou Assi, C. Trad, M. Maalouf, W. Masri. Coincidental Correctness in the Defects4J Benchmark. Software Testing, Verification and Reliability 29(3), 2019. doi:10.1002/stvr.1696
2. W. Masri, R. Abou Assi. Cleansing Test Suites from Coincidental Correctness to Enhance Fault-Localization. ICST 2010, pp. 165–174. doi:10.1109/ICST.2010.22
3. Y. Miao, Z. Chen, S. Li, Z. Zhao, Y. Zhou. A Clustering-Based Strategy to Identify Coincidental Correctness in Fault Localization. International Journal of Software Engineering and Knowledge Engineering 23(5):721–741, 2013. doi:10.1142/S0218194013500186
4. S. Dass, X. Xue, A. Siami Namin. Ensemble Random Forests Classifier for Detecting Coincidentally Correct Test Cases. COMPSAC 2020, pp. 1326–1331. doi:10.1109/COMPSAC48688.2020.00-72
5. H. Xie, Y. Lei, M. Yan, S. Li, X. Mao, Y. Yu, D. Lo. Towards More Precise Coincidental Correctness Detection With Deep Semantic Learning. IEEE Transactions on Software Engineering 50(12):3265–3289, 2024. doi:10.1109/TSE.2024.3481893
6. C. Liu, H. Xie, Y. Lei, Z. Wu, J. Wang. Sifting Truth from Coincidences: A Two-Stage Positive and Unlabeled Learning Model for Coincidental Correctness Detection. ASE 2025, pp. 1503–1515. doi:10.1109/ASE63991.2025.00127
7. JBI-FPPD: Joint Bayesian Inference for False-Passing Product Detection in Software Product Lines. github.com/Songluhaining/JBI-FPPD, 2026. [C: authors and venue unknown]
8. R. Just, D. Jalali, M. D. Ernst. Defects4J: A Database of Existing Faults to Enable Controlled Testing Studies for Java Programs. ISSTA 2014, pp. 437–440. doi:10.1145/2610384.2628055
9. J. Xuan, M. Monperrus. Learning to Combine Multiple Ranking Metrics for Fault Localization. ICSME 2014, pp. 191–200. doi:10.1109/ICSME.2014.41
10. J. Sohn, S. Yoo. FLUCCS: Using Code and Change Metrics to Improve Fault Localization. ISSTA 2017, pp. 273–283. doi:10.1145/3092703.3092717
11. D. Zou, J. Liang, Y. Xiong, M. D. Ernst, L. Zhang. An Empirical Study of Fault Localization Families and Their Combinations. IEEE Transactions on Software Engineering 47(2):332–347, 2021. doi:10.1109/TSE.2019.2892102
12. R. Abreu, P. Zoeteweij, A. J. C. van Gemund. Spectrum-Based Multiple Fault Localization. ASE 2009, pp. 88–99. doi:10.1109/ASE.2009.25
13. S. Pearson, J. Campos, R. Just, G. Fraser, R. Abreu, M. D. Ernst, D. Pang, B. Keller. Evaluating and Improving Fault Localization. ICSE 2017, pp. 609–620. doi:10.1109/ICSE.2017.62. Data: fault-localization.cs.washington.edu
14. M. Li, Y. Lei, H. Xie, J. Wang, C. Liu, Z. Deng. Contrastive Coincidental Correctness Representation Learning. ISSRE 2023, pp. 252–263. doi:10.1109/ISSRE59848.2023.00074
15. H. Xie, Y. Lei, M. Li, M. Yan, S. Zhang. Combining Coverage and Expert Features with Semantic Representation for Coincidental Correctness Detection. ASE 2024, pp. 1770–1782. doi:10.1145/3691620.3695542
16. H. Xie, C. Liu, Y. Lei, Z. Wu, J. Wang. From Sparse to Structured: A Diffusion-Enhanced and Feature-Aligned Framework for Coincidental Correctness Detection. ASE 2025, pp. 406–418. doi:10.1109/ASE63991.2025.00041
17. A. Bandyopadhyay, S. Ghosh. Tester Feedback Driven Fault Localization. ICST 2012, pp. 41–50. doi:10.1109/ICST.2012.84
18. X. Zhou, H. Wang, J. Zhao. A Fault-Localization Approach Based on the Coincidental Correctness Probability. QRS 2015, pp. 292–297. doi:10.1109/QRS.2015.48
19. Y. Wu, Y. Liu, Y. Yin, M. Zeng, Z. Ye, X. Zhang, Y. Xiong, L. Zhang. SmartFL: Semantics Based Probabilistic Fault Localization. IEEE Transactions on Software Engineering 51(7):2161–2180, 2025. doi:10.1109/TSE.2025.3574487
20. S. Kang, W. Choi, S. Yoo. A Bayesian Framework for Automated Debugging. ISSTA 2023, pp. 880–891. doi:10.1145/3597926.3598103
21. X. Li, W. Li, Y. Zhang, L. Zhang. DeepFL: Integrating Multiple Fault Diagnosis Dimensions for Deep Fault Localization. ISSTA 2019, pp. 169–180. doi:10.1145/3293882.3330574
22. C. Liu, Y. Lei, H. Xie, J. Wang, Y. Yu, D. Lo. Survey on Learning-based Dynamic Fault Localization: From Traditional Machine Learning to Large Language Models. ACM Computing Surveys 58(9):1–39, 2026. doi:10.1145/3787202
23. Z. Tao, Y. Lei, H. Xie, J. Hu. NeuralCCD: Integrating Multiple Features for Neural Coincidental Correctness Detection. SANER 2023, pp. 85–96. doi:10.1109/SANER56733.2023.00018

## Appendix A. Where the numbers come from (remove before submission)

| Text | File under `experiments/method/results/` |
|---|---|
| Tables 4–6 and 8, V1-test | `lfp_test_v12/summary.md` |
| Tables 4, 5, 8, V2-fresh; unseen projects | `lfp_fresh/summary.md`, `lfp_fresh_sota/`, `lfp_fresh/seen_unseen.txt`, `lfp_fresh/pooled_uncertainty.txt` |
| Public coverage | `uw/sota.txt` |
| Learned formula combinations | `lfp_fresh_learned_frozen/`, `lfp_dev_learned.txt` |
| Generative posteriors | `lfp_fresh_bayes_frozen/`, `lfp_dev_bayes.txt` |
| Table 9 | `lfp_fresh_rq3_frozen/summary.md`, `changed_only.txt` |
| Table 10, limits | `lfp_fresh_rq5/summary.md` |
| Failed attempts | `lfp2_cv_LFP.txt`, `lfp_cal_cv.txt`, `lfp_dev_ef1.txt` |
| Table 7 | `lfp_dev_protocol_ab.txt`, `lfp_dev_protocol_core.txt` |
| Bugs with CC tests only | `lfp_withcc.txt` |
| Run time | `lfp_runtime.txt` |
| Weights, thresholds | `../lfp_frozen.json`, `../frozen.json` |
