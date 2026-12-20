# Related Work Matrix (Phase 1 — draft v0)

Status legend: **V** = existence/venue verified via publisher or index page; **U** = seen only as a
citation record, must be verified before citing; details marked "TBD" need the full text.

## A. Coincidental-correctness (CC) detection — direct competitors

| # | Work | Venue / year | Idea | Benchmarks | Baselines | Code? | Status |
|---|---|---|---|---|---|---|---|
| A1 | EVANS — "Sifting Truth from Coincidences" (Liu, Xie, Lei, Wu, Wang) | ASE 2025, pp. 1503–1515, DOI 10.1109/ASE63991.2025.00127 | PU learning: failed = positive, passed = unlabeled; pseudo-negative selection + weakly supervised contrastive learning | Defects4J, 395 bugs, 6 projects | RF, CBCFL, ContraCC, FCCI, NeuralCCD, MLCCI, TriCoCo, CORE (re-implemented with coverage features only) | states open-sourced; link not extracted | V, full text read |
| A2 | "From Sparse to Structured" — diffusion-enhanced, feature-aligned CC detection (Xie et al.) | ASE 2025, pp. 406–418 | Diffusion augmentation for sparse coverage data | TBD | TBD | TBD | V |
| A3 | TriCoCo (Xie, Lei, Yan, Li, Mao, Yu, Lo) | IEEE TSE 50(12):3265–3289, 2024, DOI 10.1109/TSE.2024.3481893 | Triplet network on coverage; one model per faulty version, trained on failing tests + heuristically estimated genuine passing tests (no CC labels used for training) | Defects4J v1.2, 395 bugs, 6 projects; 333,018 tests, 5,045 failing, 58,524 CC | Tech-I, Tech-II, SVM, RF, CBCFL, NeuralCCD, MLCCI | anonymous.4open.science/r/TriCoCo-6B24 (not checked) | V, full text read |
| A4 | CORE — "Combining Coverage and Expert Features with Semantic Representation for CC Detection" (Xie, Lei, Li, Yan, Zhang — Chongqing Univ.) | ASE 2024, ACM SIGSOFT Distinguished Paper | Unified model: coverage + expert features + semantic representation of test & focal methods | Defects4J | 6 SOTA CC baselines (unnamed on page) | not listed | V — ~40% avg F1 gain; FL gain ≈50% for DStar (SBFL), ≈44% for MUSE (MBFL) under relabeling |
| A5 | SCD4FL — "Semantic context based CC test cases detection for FL" | Automated Software Engineering (Springer) 2024, DOI 10.1007/s10515-024-00466-5 | Semantic context from intersections of execution slices; enhances coverage matrix | 420 faulty versions of 9 benchmarks (incl. Defects4J) | 6 FL methods, 2 CC detection methods | TBD | V |
| A6 | "Representation learning for coincidental correctness in fault localization" (Hu) | IST 191, 2026, DOI 10.1016/j.infsof.2025.107978 | Representation learning | TBD | TBD | TBD | U |
| A7 | SCOPE (Liu et al.) | IST 188, 2025, DOI 10.1016/j.infsof.2025.107873 | TBD | TBD | TBD | TBD | U |
| A8 | GraMuS (Huang et al.) | JSS 233, 2026, DOI 10.1016/j.jss.2025.112700 | TBD | TBD | TBD | TBD | U |
| A9 | MLCCI (Wu, Tian, Yang, Li, Liu, Chen) | COMPSAC 2023, pp. 800–809 | Random forest over 60 expert features from 20 SBFL formulas | Defects4J (as re-run by A1, A3) | TBD | TBD | V (cited by A1, A3) |
| A10 | Random-forest detection of CC tests | arXiv 2006.08605 | Ensemble flags mislabeled passing tests, then flip/trim | TBD | TBD | TBD | V |
| A11 | CBCFL (Yu, Lei, Xie, Fu, Liu) | ICPC 2022, pp. 482–493, DOI 10.1145/3524610.3527891 | Clustering on failure context | six large programs | TBD | anonymous.4open.science/r/CBCFL-A0CB (not checked) | V, PDF available |
| A12 | Kernel-based CC detection (Feyzi & Parsa) | arXiv 1803.09226 / journal | SVM with sequence-matching kernel | Siemens + others | — | — | V (in docs/) |
| A13 | Slicing-based CC detection (Feyzi & Parsa 2018) | Computing, DOI 10.1007/s00607-018-0591-z | Program slicing | Siemens | — | — | V (in docs/) |
| A14 | Fuzzy / weighted-fuzzy CC classification (2016, 2019); Trimming/Cleansing (2010, 2014); ML-driven (2023); Trace-matrix optimization (2023) | various | — | mostly SIR | — | — | in docs/ |

| A15 | NeuralCCD (Tao, Lei, Xie, Hu) | SANER 2023, pp. 85–96 | MLP on expert features, ensemble | Defects4J (as re-run by A1, A3) | TBD | TBD | V (cited by A1) |
| A16 | ContraCC (Li, Lei, Xie, Wang, Liu, Deng) | ISSRE 2023, pp. 252–263 | Contrastive representation learning | Defects4J (as re-run by A1) | TBD | TBD | V (cited by A1) |
| A17 | FCCI (Sabbaghi, Keyvanpour, Parsa) | JSS 168:110635, 2020 | Fuzzy expert system | Defects4J (as re-run by A1) | TBD | TBD | V (cited by A1) |

### Published CC-detection results on Defects4J (as reported by A1 Table III; P / R / F1 pooled per project)

| Method | Chart | Closure | Lang | Math | Mockito | Time |
|---|---|---|---|---|---|---|
| TriCoCo | .90/.59/.71 | .76/.35/.48 | .96/.48/.64 | .93/.30/.46 | .72/.32/.44 | .55/.63/.58 |
| EVANS | .73/.70/.71 | .67/.70/.68 | .66/.68/.67 | .77/.73/.75 | .77/.75/.76 | .69/.41/.52 |

DStar MFR on the 395 bugs (A1 Table VI): original 360.12; relabel TriCoCo 220.20, EVANS 230.40; clean TriCoCo 208.64, EVANS 241.97. Top-1: original 13; relabel EVANS 25; clean TriCoCo 22.

### Prior art that limits our claims

- A3 RQ2 already reports a controlled precision/recall ceiling study (synthetic CC predictions, relabel and trim, MFR) and concludes that FL is more sensitive to precision than to recall. Our ceiling study is a replication/extension (C programs, per-version analysis, additional treatments), not a first result.
- A3 ground truth: passing test covering any faulty statement; omission faults use the manually labelled candidate locations from fault-localization.cs.washington.edu. We should use the same ground truth on Defects4J.

## B. Empirical studies on CC (motivation)

| Work | Key fact |
|---|---|
| Abou Assi et al., "Coincidental Correctness in the Defects4J Benchmark" (arXiv 1808.09233) | Defects4J has ~38.1× more strong-CC tests and ~60.5× more weak-CC tests than failing tests |
| Abou Assi & Masri, "How detrimental is CC to coverage-based fault detection and localization?" | Weak vs strong CC definitions |
| Wu, Liu et al., IEEE Trans. Reliability 2022 | Trimming CC tests linked to a fault helps or keeps accuracy; removing irrelevant CC tests can hurt (multi-fault) |

## C. Modern FL baselines (context / RQ on FL effectiveness)

| Work | Benchmark | Note |
|---|---|---|
| AgentFL (arXiv 2403.16362) | Defects4J v1.2.0 (395 bugs) | 157 bugs Top-1 |
| LLM4FL (arXiv 2409.13642) | Defects4J v2.0.0 (675 bugs) | +18.55% Top-1 over AutoFL, +4.82% over SoapFL/AgentFL (v2) |
| FlexFL (arXiv 2411.10714) | Defects4J | +42 / +63 bugs vs AutoFL / AgentFL (GPT-3.5) |
| Survey: learning-based dynamic FL, from ML to LLMs (SMU) | — | Treats CC as a core test-suite issue |

## D. Closest work to "CC detection from a fault posterior" (search of 2026-12-17)

How far each was read: **C** = code and README, **P** = relevant parts of the text, **S** = abstract or search summary only.

| # | Work | What it does | Overlap with us | Difference | Read |
|---|---|---|---|---|---|
| D1 | **JBI-FPPD**, "Joint Bayesian Inference for False-Passing Product Detection in Software Product Lines" (github.com/Songluhaining/JBI-FPPD, repository created 2026-11-09; venue unknown) | Samples a joint posterior over faulty statement groups from test outcomes; a product is false-passing if the posterior probability that it contains a faulty group is >= 0.5 | **Same core idea**: fault posterior first, false-pass decision derived from it; also gives a fault ranking | Decides about product configurations, not test cases; six product-line systems; generative model, inferred per case, no learning from past bugs | C |
| D2 | BARINEL (Abreu, Zoeteweij, van Gemund, ASE 2009) | Bayesian multiple-fault diagnosis; a faulty component can behave correctly with some probability g | Models passing runs through a faulty component, that is CC, inside FL | Ranks fault candidates; no CC output seen | S |
| D3 | Bandyopadhyay and Ghosh (ICST 2012 and others; dissertation 2013) | Iterates between Ochiai ranking and removing likely CC tests; the number of passing tests covering the next most suspicious statements bounds the number of CC tests | Uses the fault ranking to decide about CC tests | Needs tester feedback; CC likelihood comes from a separate coverage-based measure; Siemens and Unix programs | P |
| D4 | Masri and Abou Assi (Tech-I, Tech-II) | CC likelihood from suspicious program elements | Suspicious elements used to find CC tests | Heuristic weights and clustering, no posterior | our re-implementation |
| D5 | Zhou, Wang, Zhao, "A Fault-Localization Approach Based on the Coincidental Correctness Probability" (QRS 2015, 10.1109/QRS.2015.48) | Estimates a CC probability per execution by data- and control-flow analysis, uses it in FL | CC as a probability | Goes from CC to FL, the other direction | S |
| D6 | Kang et al., "A Bayesian Framework for Automated Debugging" (arXiv 2212.13773) | Posterior over fault location and patch; explains SBFL formulas | Fault posterior | CC only appears in the references | P |
| D7 | SmartFL (TSE 2025, arXiv 2503.23224) | Factor graph over values and statements, all 835 bugs of Defects4J 2.0 | Fault posterior on the same benchmark, models error propagation | Never mentions CC; needs dynamic dependencies | P |
| D8 | MULTRIC, FLUCCS, DeepFL, CombineFL (TSE 2019, arXiv 1803.09939) | Learn to combine suspiciousness scores and other features; DeepFL and CombineFL are also evaluated across projects | Learned ranking, our second task; DeepFL has text-similarity features, so name similarity is not new either | No CC detection seen | S, D8 CombineFL: P |

**Consequence.** "First to derive false-pass or CC decisions from a fault posterior" cannot be claimed (D1), and D3 and D4 already use suspicious
code to find CC tests. Not found so far: a posterior **learned from past bugs** that yields **test-level** CC detection, shown to work with different
rankers on real bugs. The search was a few queries, not a systematic review; citation search on D1, D3 and D4 is still missing, and so are
full texts of D2, D5 and D8 and of A2 and A4-A8.

## Implications for our evaluation design (to confirm after full-text reading)

1. The protocol of A1 and A3 is Defects4J v1.2 (395 bugs, 6 projects: Chart, Closure, Lang, Math, Mockito, Time), statement level → this is our primary Defects4J scope.
2. Candidate differentiator: execution order (n-grams), which the coverage-based A1/A3 do not use. "No CC labels needed" is NOT unique: A3 trains per version without CC labels, A1 is PU learning. Must be shown empirically against coverage-only variants.
3. Standard metrics in this line: CC precision/recall/F1, and FL gain of SBFL formulas (Ochiai, DStar, …) after cleansing (Top-k, EXAM, MFR/MAR). Our evaluator already covers most; MFR/MAR need checking.
4. A1, A2, A4 come from the same Chongqing group (Xie, Lei, Liu) and share a Defects4J-based setup — that setup is the de-facto current protocol (CC F1 + relabel/trim gain on DStar and MUSE). We should mirror it.
5. Full text read: A1, A3. Still needed: A2, A4–A8, A15–A17.
6. Next step: fetch full text of A1–A8 to fill benchmarks/baselines/code availability columns and pick 3–5 re-implementable baselines.

## E. Search log, 2026-12-19 (second pass)

Queries (web search, extended where noted): CC detection 2025-2026; learned / cross-project CC detection on Defects4J; CC with a probabilistic or
Bayesian posterior; works citing TriCoCo; CC papers at TOSEM, ICSE, FSE, ISSTA, ASE, JSS, IST in 2025; CORE, SCOPE, GraMuS by name.
- **Nothing new beyond A1-A17 and D1-D8.** No paper found that computes a per-test CC posterior from a fault posterior learned from past bugs.
- **CORE (A4)**, from the ASE 2024 abstract: combines coverage and expert features with a semantic representation of the *test code and focal
  methods*; about 40 % F1 gain over six baselines on Defects4J; DStar +50 % and MUSE +44 % after relabelling. Its test-code semantics overlap with our
  name-similarity features, so names cannot be sold as new; whether CORE trains across bugs is not stated in the papers we could read. 2026-12-20: the EVANS paper (same group) calls CORE "fully supervised" and reports 34-41 % F1 with coverage only. DEFACC (A2, full text read) is an add-on for supervised detectors, Defects4J 1.4, 10-fold cross-validation, unit of the folds not stated; it reports CORE 79.2 % and CORE + DEFACC 84.0 % (mean of project F1). Its public artifact is empty. CORE (full text and public code read 2026-12-20, anonymous.4open.science/r/ASE2024CODE-9409): tests of all 395 bugs pooled, non-CC sampled to 51,577 = number of CC tests, 10 folds of 10,314 tests (section 4.1). The released scripts `cc/ablation_exp/EFCIdentify*.py` instead split versions per project and then train a separate coverage network per evaluated version on the true CC labels of part of its passing tests. Both use labels of the target bug.
- **SCOPE (A7)** and **GraMuS (A8)**: still not found by name in any index reached; keep status U, do not cite until verified.
- New citation for the background: survey "Learning-based Dynamic Fault Localization: From Traditional Machine Learning to Large Language
  Models", ACM, DOI 10.1145/3787202 (classifies TriCoCo as deep-learning CC detection). Status S.
- DEFACC is the tool name of A2 (ASE 2025, DOI 10.1109/ASE63991.2025.00041).
Still missing for a systematic review: full texts of A2, A4, A6-A8 and D2, D5, D8, and a backward/forward citation search through a scholarly index.
Sources: conf.researchr.org ASE 2024 and 2025 programmes, IEEE Xplore 10720528, ACM DL 10.1145/3787202, arXiv 2006.08605, 1803.09226, 2212.13773.
