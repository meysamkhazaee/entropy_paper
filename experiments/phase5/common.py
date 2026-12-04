"""Shared data loading, SBFL and ranking utilities for the phase-5 prototype.

All FL evaluation here is at PREDICATE level:
  * candidates = predicates executed by at least one test (union of traces)
  * fault      = any point in fault.json ``fault_point_ids`` (efl-dataset-v3)
  * rank       = tie-averaged rank of the first tied group containing a fault predicate
                 (same semantics as efl_evaluation.metrics.ranking_metrics, average_rank)
  * EXAM       = rank / #candidates
"""
from __future__ import annotations

import _threads  # noqa: F401  (must precede numpy)

import gzip
import json
import os
import sys
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

ROOT = Path(os.environ.get("EP_ROOT", "/home/meysam/workspace/codes/personal/entropy_paper"))
# efl-dataset-v3 Siemens datasets: <DATA>/<program>/v<k>/full/ (converted from the v2 data by work/v3)
DATA = Path(os.environ.get("EP_DATA", ROOT / "work/v3/siemens/results/siemens"))
sys.path.insert(0, str(ROOT / "efl/efl/python/src/efl"))
import dataset_v3  # noqa: E402  (verbatim reference reader; uses zstandard or the zstd program)
WORK = ROOT / "work/phase5"
RESULTS = ROOT / "experiments/phase5/results"

PROGRAMS = ["printtokens", "printtokens2", "replace", "schedule", "schedule2", "tcas", "totinfo"]
# Versions excluded from accuracy aggregation (phase-2 population: 127 exact-oracle versions)
EXCLUDED = {("printtokens", 4), ("printtokens", 6), ("totinfo", 2), ("replace", 32), ("schedule2", 9)}


@dataclass
class Version:
    program: str
    version: int
    test_ids: list[str]
    failed: np.ndarray            # bool [T]
    cc: np.ndarray                # bool [T] ground-truth CC (only meaningful for passing)
    traces: list[np.ndarray]      # int32 predicate-id sequences
    fault_preds: set[int]
    # derived
    preds: np.ndarray = field(default=None)       # executed predicate ids (sorted)
    cov: np.ndarray = field(default=None)         # float64 0/1 [T, P] coverage matrix
    fault_mask: np.ndarray = field(default=None)  # bool [P]

    @property
    def key(self) -> str:
        return f"{self.program}/v{self.version}"


def version_dirs():
    out = []
    for prog in PROGRAMS:
        for d in (DATA / prog).glob("v*"):
            if (d / "full/manifest.json").exists():
                out.append((prog, int(d.name[1:])))
    return sorted(out)


def _dataset(prog: str, ver: int) -> "dataset_v3.Dataset":
    return dataset_v3.Dataset(DATA / prog / f"v{ver}" / "full")


def _fault(prog: str, ver: int) -> dict:
    return json.loads((DATA / prog / f"v{ver}" / "full" / "fault.json").read_text())


def fault_point_ids(prog: str, ver: int) -> list[int]:
    """fault.json ``fault_point_ids`` (v2: summary.json ``fault_predicate_ids``)."""
    return list(_fault(prog, ver)["fault_point_ids"])


def fault_mapping_rules(prog: str, ver: int) -> list[str]:
    """Mapping rule of every change hunk, in hunk order (v2: metadata.json ``fault_mapping_rules``)."""
    return [loc["lines"][0]["rule"] for loc in _fault(prog, ver)["locations"]]


def load_version(prog: str, ver: int) -> Version:
    ds = _dataset(prog, ver)
    fault = {int(x) for x in ds.fault["fault_point_ids"]}
    unique = [np.frombuffer(ds.trace(i).tobytes(), dtype=ds.trace(i).typecode).astype(np.int32)
              for i in range(len(ds.lengths))]
    ids, failed, cc, traces = [], [], [], []
    for test in ds.tests:
        if not test.included:
            continue
        ids.append(test.test_id)
        failed.append(test.status == "F")
        cc.append(test.cc == 1)
        traces.append(unique[test.trace_index])
    v = Version(prog, ver, ids, np.array(failed), np.array(cc), traces, fault)
    allp = np.unique(np.concatenate([t for t in traces if len(t)] or [np.zeros(0, np.int32)]))
    v.preds = allp
    idx = {p: i for i, p in enumerate(allp)}
    cov = np.zeros((len(traces), len(allp)), dtype=bool)
    for i, t in enumerate(traces):
        if len(t):
            cov[i, np.searchsorted(allp, np.unique(t))] = True
    v.cov = cov.astype(np.float64)  # float for fast weighted spectra
    v.fault_mask = np.isin(allp, list(fault))
    return v


def eligible(prog: str, ver: int, v: Version | None = None) -> bool:
    return (prog, ver) not in EXCLUDED


# ---------------------------------------------------------------- SBFL
FORMULAS = ("ochiai", "dstar2", "tarantula", "op2")


def sbfl(cov: np.ndarray, fail_w: np.ndarray, pass_w: np.ndarray, formula: str) -> np.ndarray:
    """Weighted spectrum: each test contributes fail_w to ef/nf and pass_w to ep/np.

    Hard cleanse  -> pass_w = 0 for predicted CC.
    Relabel       -> fail_w = 1, pass_w = 0 for predicted CC.
    Soft weighting-> pass_w = 1 - w * prob for predicted CC.
    """
    covf = cov if cov.dtype == np.float64 else cov.astype(np.float64)
    ef = fail_w @ covf
    ep = pass_w @ covf
    F = fail_w.sum()
    P = pass_w.sum()
    nf = F - ef
    with np.errstate(divide="ignore", invalid="ignore"):
        if formula == "ochiai":
            den = np.sqrt(F * (ef + ep))
            s = np.where(den > 0, ef / den, 0.0)
        elif formula == "dstar2":
            den = ep + nf
            s = np.where(den > 1e-12, ef * ef / np.maximum(den, 1e-12), np.where(ef > 0, np.inf, 0.0))
        elif formula == "tarantula":
            fr = ef / F if F > 0 else np.zeros_like(ef)
            pr = ep / P if P > 0 else np.zeros_like(ep)
            den = fr + pr
            s = np.where(den > 0, fr / np.where(den > 0, den, 1), 0.0)
        elif formula == "op2":
            s = ef - ep / (P + 1.0)
        else:
            raise ValueError(formula)
    return s


def rank_metrics(scores: np.ndarray, fault_mask: np.ndarray) -> dict:
    """Tie-averaged rank of first fault-containing tie group (higher score = more suspicious)."""
    n = len(scores)
    if n == 0 or not fault_mask.any():
        return {"rank": np.nan, "exam": np.nan, "n": n}
    s = np.where(np.isfinite(scores), scores, 1e300)
    order = np.argsort(-s, kind="stable")
    ss = s[order]
    fm = fault_mask[order]
    # groups via isclose
    best_fault_score = ss[fm].max()
    tol = 1e-12 * max(abs(best_fault_score), 1e-3)
    higher = np.sum(ss > best_fault_score + tol)
    ties = np.sum(np.abs(ss - best_fault_score) <= tol)
    rank = higher + (ties + 1) / 2.0
    return {"rank": float(rank), "exam": float(rank / n), "n": n}


def fl_summary(ranks: np.ndarray) -> dict:
    r = np.asarray(ranks, dtype=float)
    return {
        "MFR": float(np.nanmean(r)),
        "Top1": float(np.nanmean(r <= 1)),
        "Top3": float(np.nanmean(r <= 3)),
        "Top5": float(np.nanmean(r <= 5)),
        "Top10": float(np.nanmean(r <= 10)),
    }


def cliffs_delta(a, b) -> float:
    """Cliff's delta d = P(a<b) - P(a>b) on paired/unpaired samples (here: lower rank better,
    so positive delta means a (treatment) tends to be lower=better than b (raw))."""
    a = np.asarray(a, float)
    b = np.asarray(b, float)
    gt = (a[:, None] > b[None, :]).sum()
    lt = (a[:, None] < b[None, :]).sum()
    return float((lt - gt) / (len(a) * len(b)))


def wilcoxon_improve(treat, raw) -> tuple[float, float]:
    """One-sided Wilcoxon signed-rank (treat rank < raw rank). Returns (p_less, p_two_sided)."""
    from scipy.stats import wilcoxon
    t = np.asarray(treat, float)
    r = np.asarray(raw, float)
    d = t - r
    if np.allclose(d, 0):
        return 1.0, 1.0
    try:
        pl = wilcoxon(t, r, alternative="less", zero_method="wilcox").pvalue
        p2 = wilcoxon(t, r, alternative="two-sided", zero_method="wilcox").pvalue
    except ValueError:
        return 1.0, 1.0
    return float(pl), float(p2)


def load_efl_cache(alg: str, n: int) -> dict | None:
    p = WORK / "efl_cache" / f"{alg}_N{n}.json.gz"
    if not p.exists():
        return None
    with gzip.open(p, "rt") as fh:
        return json.load(fh)
