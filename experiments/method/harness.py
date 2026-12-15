"""Evaluation harness: per-bug data, CC-detection metrics and statement(line)-level SBFL.

Protocol (paper/preregistration.md):
  * CC: included passing tests; ground truth = `cc` column.
  * FL: line = (file, line); a line is covered by a test if the test executes any point on it.
    Candidates = lines executed by >= 1 included test. Formulas Ochiai, DStar2, Op2, Barinel.
    Treatments: original, relabel (predicted CC -> failing), clean (predicted CC removed),
    soft (passing weight 1 - p; exploratory). Tie-averaged rank (primary), worst-case (sensitivity).
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path

import numpy as np
import scipy.sparse as sp

EP = Path(__file__).resolve().parents[2]
FEATURES = EP / "work" / "method" / "features"
FEATURES_D4J = Path(os.environ.get("EFL_FEATURES_D4J", EP / "work" / "method" / "features_full"))
FORMULAS = ("ochiai", "dstar2", "op2", "barinel")


@dataclass
class Bug:
    path: Path
    meta: dict
    status: np.ndarray        # per included test: True = passing
    cc: np.ndarray            # per included test: 1/0/-1
    trace: np.ndarray         # per included test: unique-trace index
    uni: sp.csr_matrix        # unique traces x (points+1), counts
    pt_line: np.ndarray       # point id -> line id (0 = none)
    n_lines: int
    fault_points: np.ndarray
    raw: dict = field(repr=False, default_factory=dict)

    @property
    def key(self) -> str:
        b = self.meta["benchmark"]
        return f"{b['project']}-{b['bug']}"

    @property
    def project(self) -> str:
        return self.meta["benchmark"]["project"]

    @property
    def passing(self) -> np.ndarray:
        return self.status

    @property
    def failing(self) -> np.ndarray:
        return ~self.status

    @cached_property
    def cov_pt(self) -> sp.csr_matrix:
        """unique traces x points, binary."""
        m = self.uni.copy()
        m.data = np.ones_like(m.data, dtype=np.float64)
        return m

    @cached_property
    def cov_line(self) -> sp.csr_matrix:
        """unique traces x lines, binary."""
        npts = self.uni.shape[1]
        P = sp.csr_matrix((np.ones(npts - 1), (np.arange(1, npts), self.pt_line[1:])), shape=(npts, self.n_lines))
        m = (self.cov_pt @ P).tocsr()
        m.data[:] = 1.0
        return m

    @cached_property
    def fault_lines(self) -> np.ndarray:
        return np.unique(self.pt_line[self.fault_points]) if self.fault_points.size else np.zeros(0, np.int64)

    def ngrams(self, n: int) -> sp.csr_matrix:
        """unique traces x n-gram vocabulary, counts (n = 1 gives point unigrams)."""
        if n == 1:
            return self.uni
        r = self.raw
        ptr = r[f"ng{n}_ptr"]
        return sp.csr_matrix((r[f"ng{n}_cnt"].astype(np.float32), r[f"ng{n}_idx"], ptr),
                             shape=(len(ptr) - 1, len(r[f"ng{n}_vocab"])))

    @property
    def cc_eligible(self) -> bool:
        return self.meta["manifest_status"] == "ok" and self.meta["label_status"] in ("ok", "partial") \
            and bool(self.failing.any())


class _Lazy(dict):
    """npz members loaded on first access (n-gram arrays are large and often unused)."""

    def __init__(self, z):
        super().__init__()
        self._z = z

    def __missing__(self, key):
        v = self._z[key]
        self[key] = v
        return v


def load(path: Path) -> Bug:
    z = np.load(path, allow_pickle=False)
    r = _Lazy(z)
    meta = json.loads(str(r["meta"]))
    npts = int(r["n_points"])
    uptr = r["uni_ptr"]
    uni = sp.csr_matrix((r["uni_cnt"].astype(np.float64), r["uni_idx"], uptr), shape=(len(uptr) - 1, npts + 1))
    # line ids: (file, line) -> 1..L ; point 0 -> 0
    pf, pl = r["pt_file"].astype(np.int64), r["pt_line"].astype(np.int64)
    keys = pf[1:] * (1 << 32) + pl[1:]
    uk, inv = np.unique(keys, return_inverse=True)
    pt_line = np.concatenate([[0], inv + 1]).astype(np.int64)
    return Bug(path=path, meta=meta, status=(r["test_status"] == "T"), cc=r["test_cc"].astype(np.int64),
               trace=r["test_trace"], uni=uni, pt_line=pt_line, n_lines=len(uk) + 1,
               fault_points=r["fault_points"], raw=r)


def bug_paths(root: Path = FEATURES, benchmark: str | None = None) -> list[Path]:
    base = root / benchmark if benchmark else root
    return sorted((p for p in base.glob("*/v*.npz") if ".tmp" not in p.name),
                  key=lambda p: (p.parent.name, int(p.stem[1:])))


# ---------------------------------------------------------------- CC metrics

def confusion(pred: np.ndarray, bug: Bug) -> dict:
    """pred: bool per included test (failing tests ignored)."""
    p = bug.passing
    y = bug.cc[p] == 1
    q = pred[p].astype(bool)
    return dict(tp=int((q & y).sum()), fp=int((q & ~y).sum()), fn=int((~q & y).sum()), tn=int((~q & ~y).sum()))


def prf(tp: float, fp: float, fn: float, tn: float = 0.0) -> dict:
    pr = tp / (tp + fp) if tp + fp else np.nan
    rc = tp / (tp + fn) if tp + fn else np.nan
    f1 = 2 * tp / (2 * tp + fp + fn) if tp + fp + fn else np.nan
    den = np.sqrt(float(tp + fp) * (tp + fn) * (tn + fp) * (tn + fn))
    mcc = (tp * tn - fp * fn) / den if den > 0 else 0.0
    return dict(P=pr, R=rc, F1=f1, MCC=mcc)


# ---------------------------------------------------------------- SBFL

def spectra(bug: Bug, wfail: np.ndarray, wpass: np.ndarray):
    """Per-test weights -> (ef, ep, F, P) per line, aggregated over unique traces."""
    U = bug.uni.shape[0]
    tf = np.bincount(bug.trace, weights=wfail, minlength=U)
    tp = np.bincount(bug.trace, weights=wpass, minlength=U)
    C = bug.cov_line
    ef = C.T @ tf
    ep = C.T @ tp
    return ef, ep, wfail.sum(), wpass.sum()


def scores(formula: str, ef, ep, F, P):
    nf = F - ef
    with np.errstate(divide="ignore", invalid="ignore"):
        if formula == "ochiai":
            s = ef / np.sqrt(F * (ef + ep))
        elif formula == "dstar2":
            s = ef ** 2 / (ep + nf)
            s = np.where((ep + nf) <= 1e-12, np.where(ef > 0, np.inf, 0.0), s)
        elif formula == "op2":
            s = ef - ep / (P + 1.0)
        elif formula == "barinel":
            s = ef / (ef + ep)
        else:
            raise ValueError(formula)
    return np.nan_to_num(s, nan=0.0, posinf=np.inf)


def weights(bug: Bug, treatment: str, pred: np.ndarray | None = None, prob: np.ndarray | None = None):
    f = bug.failing.astype(np.float64)
    p = bug.passing.astype(np.float64)
    if treatment == "original" or pred is None:
        return f, p
    q = pred.astype(bool) & bug.passing
    if treatment == "relabel":
        return f + q, p - q
    if treatment == "clean":
        return f, p - q
    if treatment == "srelabel":
        pr = np.clip(prob, 0, 1) * bug.passing
        return f + pr, p * (1.0 - pr)
    if treatment == "soft":
        pr = np.clip(prob, 0, 1) * bug.passing
        return f, p * (1.0 - pr)
    raise ValueError(treatment)


def fl(bug: Bug, treatment: str = "original", pred=None, prob=None, formulas=FORMULAS) -> dict | None:
    """Per formula: first faulty rank (avg and worst ties), mean faulty rank, n candidates."""
    cand = np.asarray(bug.cov_line.sum(axis=0)).ravel() > 0
    cand[0] = False
    fl_lines = bug.fault_lines
    fl_lines = fl_lines[cand[fl_lines]]
    if fl_lines.size == 0:
        return None
    wf, wp = weights(bug, treatment, pred, prob)
    ef, ep, F, P = spectra(bug, wf, wp)
    idx = np.flatnonzero(cand)
    out = {}
    for fm in formulas:
        s = scores(fm, ef[idx], ep[idx], F, P)
        order = np.sort(s)[::-1]
        neg = -order  # ascending
        fs = scores(fm, ef[fl_lines], ep[fl_lines], F, P)
        gt = np.searchsorted(neg, -fs, side="left")          # strictly greater
        ge = np.searchsorted(neg, -fs, side="right")         # greater or equal
        avg = gt + (ge - gt + 1) / 2.0
        worst = ge.astype(np.float64)
        out[fm] = dict(first=float(avg.min()), first_worst=float(worst.min()), mean=float(avg.mean()),
                       n=int(idx.size))
    return out
