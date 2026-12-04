"""Label-free CC baselines (pre-registered, not tuned). Each returns a bool array over included tests."""
from __future__ import annotations

import numpy as np

from harness import Bug


def _test_cov(bug: Bug, level: str = "pt"):
    C = bug.cov_pt if level == "pt" else bug.cov_line
    return C[bug.trace]  # tests x elements (sparse rows duplicated per test)


def all_pass(bug: Bug) -> np.ndarray:
    return bug.passing.copy()


def core_all(bug: Bug) -> np.ndarray:
    C = bug.cov_pt
    ft = np.unique(bug.trace[bug.failing])
    core = np.asarray(C[ft].sum(axis=0)).ravel() == len(ft)
    core[0] = False
    k = int(core.sum())
    hit = np.asarray(C[:, core].sum(axis=1)).ravel() if k else np.zeros(C.shape[0])
    per_trace = hit == k
    return per_trace[bug.trace] & bug.passing


def _ft_pt(bug: Bug):
    """fraction of failing / passing tests executing each point."""
    C = bug.cov_pt
    U = C.shape[0]
    nf = np.bincount(bug.trace, weights=bug.failing.astype(float), minlength=U)
    np_ = np.bincount(bug.trace, weights=bug.passing.astype(float), minlength=U)
    ef = C.T @ nf
    ep = C.T @ np_
    F, P = nf.sum(), np_.sum()
    return ef, ep, F, P


def tech1(bug: Bug, theta: float = 0.8, return_cce: bool = False):
    """Masri & Assi 2010, Technique I: CCE = {e : fT(e) = 1, 0 < pT(e) <= theta}; CC if executes any CCE."""
    ef, ep, F, P = _ft_pt(bug)
    fT = ef / F
    pT = ep / max(P, 1)
    cce = (fT >= 1 - 1e-12) & (pT > 0) & (pT <= theta)
    cce[0] = False
    hit = np.asarray(bug.cov_pt[:, cce].sum(axis=1)).ravel() if cce.any() else np.zeros(bug.cov_pt.shape[0])
    pred = (hit > 0)[bug.trace] & bug.passing
    if return_cce:
        return pred, cce, ef, ep, F, P
    return pred


def tech2(bug: Bug, theta: float = 0.8, k: float = 0.6) -> np.ndarray:
    """Technique II: rank Tech-I's tests by mean Tarantula weight of their CCEs + fraction of CCEs covered;
    keep the top k (fraction)."""
    pred, cce, ef, ep, F, P = tech1(bug, theta, return_cce=True)
    if not pred.any():
        return pred
    with np.errstate(divide="ignore", invalid="ignore"):
        fr, pr = ef / F, ep / max(P, 1)
        w = np.nan_to_num(fr / (fr + pr))
    C = bug.cov_pt[:, cce]
    wc = w[cce]
    cnt = np.asarray(C.sum(axis=1)).ravel()
    sw = C @ wc
    with np.errstate(divide="ignore", invalid="ignore"):
        measure = np.nan_to_num(sw / cnt) + cnt / cce.sum()
    tests = np.flatnonzero(pred)
    m = measure[bug.trace[tests]]
    keep = int(np.ceil(k * len(tests)))
    order = tests[np.argsort(-m, kind="stable")]
    out = np.zeros_like(pred)
    out[order[:keep]] = True
    return out


def otsu(x: np.ndarray) -> float:
    """Two-class Otsu threshold on 1-D values; predicts x > t."""
    v = np.sort(np.unique(x))
    if v.size < 2:
        return np.inf
    cuts = (v[:-1] + v[1:]) / 2
    xs = np.sort(x)
    n = xs.size
    cs = np.cumsum(xs)
    best, bt = -1.0, np.inf
    for c in cuts:
        i = np.searchsorted(xs, c, side="right")
        w0, w1 = i / n, 1 - i / n
        if w0 == 0 or w1 == 0:
            continue
        m0, m1 = cs[i - 1] / i, (cs[-1] - cs[i - 1]) / (n - i)
        b = w0 * w1 * (m0 - m1) ** 2
        if b > best:
            best, bt = b, c
    return bt


def cov_sim(bug: Bug) -> np.ndarray:
    """Max Jaccard similarity to a failing test over lines executed by >= 1 failing test; Otsu."""
    C = bug.cov_line
    ft = np.unique(bug.trace[bug.failing])
    fl = np.asarray(C[ft].sum(axis=0)).ravel() > 0
    fl[0] = False
    D = C[:, fl].tocsr()
    inter = (D @ D[ft].T).toarray()                       # traces x failing traces
    sz = np.asarray(D.sum(axis=1)).ravel()
    union = sz[:, None] + sz[ft][None, :] - inter
    with np.errstate(divide="ignore", invalid="ignore"):
        jac = np.nan_to_num(inter / union)
    s = jac.max(axis=1)
    sp_ = s[bug.trace[bug.passing]]
    t = otsu(sp_)
    return (s[bug.trace] > t) & bug.passing


BASELINES = {"all_pass": all_pass, "core_all": core_all, "tech1": tech1, "tech2": tech2, "cov_sim": cov_sim}
