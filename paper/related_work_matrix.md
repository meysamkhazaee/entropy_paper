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

## Implications for our evaluation design (to confirm after full-text reading)

1. The protocol of A1 and A3 is Defects4J v1.2 (395 bugs, 6 projects: Chart, Closure, Lang, Math, Mockito, Time), statement level → this is our primary Defects4J scope.
2. Candidate differentiator: execution order (n-grams), which the coverage-based A1/A3 do not use. "No CC labels needed" is NOT unique: A3 trains per version without CC labels, A1 is PU learning. Must be shown empirically against coverage-only variants.
3. Standard metrics in this line: CC precision/recall/F1, and FL gain of SBFL formulas (Ochiai, DStar, …) after cleansing (Top-k, EXAM, MFR/MAR). Our evaluator already covers most; MFR/MAR need checking.
4. A1, A2, A4 come from the same Chongqing group (Xie, Lei, Liu) and share a Defects4J-based setup — that setup is the de-facto current protocol (CC F1 + relabel/trim gain on DStar and MUSE). We should mirror it.
5. Full text read: A1, A3. Still needed: A2, A4–A8, A15–A17.
6. Next step: fetch full text of A1–A8 to fill benchmarks/baselines/code availability columns and pick 3–5 re-implementable baselines.
