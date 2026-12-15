# EFL Paper Roadmap

Goal: turn the M.Sc. thesis "Entropy-based Fault Localization (EFL): detecting coincidentally
correct executions with n-gram cross-entropy and clustering" into a Q1 software-engineering
journal paper (tentative target: JSS / IST; final choice after Phase 1).

Workflow: every phase runs on its own branch; results are reviewed and approved before commit.
Large generated data (traces, work/ trees) is never committed — only scripts, manifests, and
summary tables.

## Repository layout

| Path | Role |
|---|---|
| `efl/` (submodule) | Stage 2 analyzers (Python reference + C++), pipeline, evaluation |
| `benchmarks_datasets/siemens_instrumenter/` (submodule) | Stage 1 — Siemens/SIR (C) |
| `benchmarks_datasets/defects4j_instrumenter/` (submodule) | Stage 1 — Defects4J 3.0.1 (Java) |
| `benchmarks_datasets/bugsinpy_instrumenter/` (submodule) | Stage 1 — BugsInPy (Python) |
| `benchmarks_datasets/growingbugs_instrumenter/` (submodule) | Stage 1 — GrowingBugs (Java) |
| `docs/` (not tracked) | Thesis, presentations, related papers |

## Phases

| # | Phase | Deliverables kept in git | Status |
|---|---|---|---|
| 0 | Setup: umbrella repo, ignore rules, code graph, baseline health check | `ROADMAP.md`, `.gitignore`, `reports/phase0_health.md` | done |
| 1 | Literature review 2024–2026: CC detection, FL baselines, benchmarks, metrics; final RQs and venue | `paper/related_work_matrix.md`, `RESEARCH_QUESTIONS.md` | in progress |
| 2 | Dataset generation: Siemens (full), Defects4J (staged), BugsInPy/GrowingBugs, extra benchmarks from Phase 1; dataset statistics | scripts, manifests, stats tables | Siemens done (`reports/phase2_siemens.md`, `scripts/phase2_siemens/`); Defects4J pending |
| 3 | Baselines: re-implement CC-detection baselines on the same traces; reuse published code/results where available | `baselines/` + tests | pending |
| 4 | Main experiments: datasets × N=1..5 × basic/enhanced × baselines; Wilcoxon + Cliff's δ | generated tables/figures + scripts | pending |
| 5 | Method improvement: error analysis, adaptive clustering threshold, smoothing, EFL+SBFL fusion, multi-fault; one branch + ablation per idea; tuning on held-out split | ablation tables | pre-registered FPCC evaluation done (`reports/phase5_method.md`): beats label-free baselines per bug and on Siemens, not on pooled D4J F1, no FL gain; below TriCoCo/EVANS |
| 6 | Paper: LaTeX in venue template, threats to validity, reproducibility package | `paper/` | pending |

## Status notes

- Phase 5 was pulled ahead of Phases 3/4: CC-detection improvements are developed on Siemens only;
  Defects4J results are produced afterwards and serve as the held-out test set (no tuning on it).

## Open decisions

- Defects4J scope (full 854 bugs vs. standard subset) — constrained by ~130 GB free disk.
- Final venue — decided at end of Phase 1.
- `docs/entropy_thesis/entropy-paper/reasearch_questions.docx` is corrupted (not a valid zip); need a healthy copy.
