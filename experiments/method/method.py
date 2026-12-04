"""CC detection by a per-bug fault posterior (development version; frozen copy goes to efl).

Model (per bug, no CC labels). Hypothesis f = "element e is the fault". Elements are points grouped
into blocks of identical coverage over unique traces (indistinguishable for every decision here).
  * failing test: covers f with prob ~1 (a failing test not covering f has likelihood eps),
  * passing test covering f: passes with probability 1 - rho, rho ~ Beta(a, b) (marginalised),
  * passing test not covering f: passes with probability 1 - eps.
log L(e) = log B(ef + a, ep + b) - log B(a, b) + nf log eps + (P - ep) log(1 - eps)
log prior(e) = sigma log |block| + lam log(ep + 1)        (+ optional n-gram evidence)
pi = softmax(log L + log prior).  CC probability of passing test t: p(t) = sum_e pi(e) cov(t, e)
(under the TriCoCo definition a passing test is CC iff it covers the fault).

Decisions on p: fixed threshold tau, Otsu, or the nested set maximising the posterior-expected
F_beta (exact under the model: E[F_beta(S)] = sum_e pi(e) F_beta(S, C_e)).
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict

import numpy as np
import scipy.sparse as sp
from scipy.special import betaln, logsumexp

from harness import Bug


@dataclass(frozen=True)
class Cfg:
    a: float = 1.0
    b: float = 1.0
    eps: float = 1e-3
    lam: float = 0.0
    sigma: float = 1.0
    decision: str = "ef1"       # "tau", "otsu", "ef1" (expected F_beta), "none"
    tau: float = 0.5
    beta: float = 1.0
    iters: int = 0              # EM-style refinement steps (soft relabel of passing tests)
    eta: float = 1.0
    ngram: int = 0              # 0: off; 2/3: add fail-enrichment evidence of n-grams through the element
    ng_w: float = 0.0
    level: str = "pt"           # "pt" | "line"
    cap: float = 0.0            # >0: keep at most ceil(cap * #failing) predicted tests (highest p first)
    temp: str = "1"             # likelihood temperature: "1", "F" (divide log L by #failing), "sqrtF"
    mode: str = "bayes"         # "bayes" (Beta-binomial likelihood) | "rank" (pi ~ SBFL rank^-gamma)
    formula: str = "dstar2"     # SBFL formula for mode="rank"
    gamma: float = 1.0
    core: float = 0.0           # mode="rank": only elements with ef >= core * F (0: ef > 0)
    score_level: str = "pt"     # mode="rank": "pt" | "ng2" | "ng3" (max n-gram score through the element)
                                #   | "pt+ng2" | "pt+ng3" (point score, n-gram score breaks ties)

    def name(self) -> str:
        d = asdict(self)
        return ",".join(f"{k}={v}" for k, v in d.items())


def blocks(bug: Bug, level: str = "pt"):
    """Group elements with identical coverage over unique traces. Returns (Cb csr U x B, size B, members list)."""
    C = (bug.cov_pt if level == "pt" else bug.cov_line).tocsc()
    C = C[:, 1:]
    used = np.flatnonzero(np.diff(C.indptr) > 0)
    C = C[:, used]
    U = C.shape[0]
    rng = np.random.default_rng(12345)
    r = rng.random((U, 2))
    h = (C.T @ r)
    cnt = np.diff(C.indptr)
    key = np.round(h, 9)
    _, first, inv = np.unique(np.column_stack([key, cnt]), axis=0, return_index=True, return_inverse=True)
    inv = inv.ravel()
    Cb = C[:, first].tocsr()
    size = np.bincount(inv, minlength=len(first)).astype(float)
    elem_ids = used + 1  # element id (point id or line id) of each used column
    return Cb, size, inv, elem_ids


def _counts(bug: Bug, wfail=None, wpass=None):
    U = bug.uni.shape[0]
    nf = np.bincount(bug.trace, weights=bug.failing.astype(float) if wfail is None else wfail, minlength=U)
    np_ = np.bincount(bug.trace, weights=bug.passing.astype(float) if wpass is None else wpass, minlength=U)
    return nf, np_


def ngram_evidence(bug: Bug, n: int, nf_t, np_t, level_ids, inv, B):
    """Per block: max over n-grams through the block's points of log((ef_g+1)/F+1) - log((ep_g+1)/(P+1)),
    i.e. how much more the most fail-specific transition through the element occurs in failing runs."""
    G = bug.ngrams(n).tocsr()
    G.data[:] = 1.0
    efg = G.T @ nf_t
    epg = G.T @ np_t
    F, P = nf_t.sum(), np_t.sum()
    sc = np.log((efg + 0.5) / (F + 1)) - np.log((epg + 0.5) / (P + 1))
    vocab = bug.raw[f"ng{n}_vocab"]
    base = int(bug.raw["n_points"]) + 1
    # points in each n-gram
    pts = []
    v = vocab.copy()
    for _ in range(n):
        pts.append(v % base)
        v //= base
    pt2blk = np.full(base, -1)
    if level_ids is not None:
        pt2blk[level_ids] = inv
    out = np.full(B, -np.inf)
    for p in pts:
        bk = pt2blk[p]
        ok = bk >= 0
        np.maximum.at(out, bk[ok], sc[ok])
    out[~np.isfinite(out)] = 0.0
    return out


def ngram_block_score(bug: Bug, n: int, formula: str, nf_t, np_t, elem_ids, inv, B):
    """Per block: max SBFL score of an n-gram (transition) through one of its points."""
    from harness import scores
    G = bug.ngrams(n).tocsr().copy()
    G.data[:] = 1.0
    efg = G.T @ nf_t
    epg = G.T @ np_t
    sc = scores(formula, efg, epg, nf_t.sum(), np_t.sum())
    sc = np.where(np.isfinite(sc), sc, np.finfo(float).max / 4)
    vocab = bug.raw[f"ng{n}_vocab"]
    base = int(bug.raw["n_points"]) + 1
    pt2blk = np.full(base, -1)
    pt2blk[elem_ids] = inv
    out = np.full(B, -np.inf)
    v = vocab.copy()
    for _ in range(n):
        bk = pt2blk[v % base]
        v = v // base
        ok = bk >= 0
        np.maximum.at(out, bk[ok], sc[ok])
    out[~np.isfinite(out)] = -1e300
    return out


def posterior(bug: Bug, cfg: Cfg, nf_t=None, np_t=None, cache=None):
    if cache is None:
        cache = {}
    if "blocks" not in cache:
        cache["blocks"] = blocks(bug, cfg.level)
    Cb, size, inv, elem_ids = cache["blocks"]
    if nf_t is None:
        nf_t, np_t = _counts(bug)
    ef = Cb.T @ nf_t
    ep = Cb.T @ np_t
    F, P = nf_t.sum(), np_t.sum()
    nf = F - ef
    ll = betaln(ef + cfg.a, ep + cfg.b) - betaln(cfg.a, cfg.b) + nf * np.log(cfg.eps) + (P - ep) * np.log1p(-cfg.eps)
    lp = cfg.sigma * np.log(size) + cfg.lam * np.log(ep + 1.0)
    if cfg.ngram and cfg.ng_w and cfg.level == "pt":
        key = ("ng", cfg.ngram)
        if key not in cache:
            cache[key] = ngram_evidence(bug, cfg.ngram, nf_t, np_t, elem_ids, inv, Cb.shape[1])
        lp = lp + cfg.ng_w * cache[key]
    T = {"1": 1.0, "F": max(F, 1.0), "sqrtF": np.sqrt(max(F, 1.0))}[cfg.temp]
    z = ll / T + lp
    if cfg.mode == "rank":
        from harness import scores
        sc = scores(cfg.formula, ef, ep, F, P)
        if cfg.score_level != "pt":
            n = int(cfg.score_level[-1])
            key = ("ngsc", n, cfg.formula, float(F), float(P), cfg.iters)
            if key not in cache:
                cache[key] = ngram_block_score(bug, n, cfg.formula, nf_t, np_t, elem_ids, inv, Cb.shape[1])
            ns = cache[key]
            if cfg.score_level.startswith("pt+"):
                # lexicographic: rank by point score, ties broken by n-gram score
                fin = np.isfinite(sc)
                big = np.where(fin, sc, np.nanmax(np.where(fin, sc, -np.inf)) + 1.0 if fin.any() else 1.0)
                _, r1 = np.unique(big, return_inverse=True)
                _, r2 = np.unique(ns, return_inverse=True)
                sc = r1.astype(float) * (r2.max() + 1) + r2
            else:
                sc = ns
        ok = (ef > 0) & (ef >= cfg.core * F - 1e-9)
        if not ok.any():
            ok = ef > 0
        # tie-averaged rank over points (block sizes as multiplicities)
        o = np.argsort(-sc, kind="stable")
        s_sorted = sc[o]
        w_sorted = np.where(ok[o], size[o], 0.0)
        cw = np.cumsum(w_sorted)
        # group equal scores
        _, start = np.unique(-s_sorted, return_index=True)
        grp = np.repeat(np.arange(start.size), np.diff(np.r_[start, s_sorted.size]))
        gsum = np.bincount(grp, weights=w_sorted)
        gend = np.cumsum(gsum)
        rank_sorted = (gend - gsum)[grp] + (gsum[grp] + 1) / 2.0
        rank = np.empty_like(rank_sorted)
        rank[o] = rank_sorted
        z = np.where(ok, np.log(size) - cfg.gamma * np.log(rank), -np.inf)
        z = z + cfg.lam * np.log(ep + 1.0)
    pi = np.exp(z - logsumexp(z))
    return pi, Cb, ep


def expected_fbeta_set(p_trace, np_t, Cb, pi, ep, beta=1.0, mass=0.999, max_blocks=400):
    """Choose k: top-k traces by p (passing weight np_t) maximising sum_e pi_e F_beta(S_k, C_e)."""
    order = np.argsort(-p_trace, kind="stable")
    order = order[np_t[order] > 0]
    if order.size == 0:
        return np.zeros_like(p_trace, bool)
    top = np.argsort(-pi)
    cm = np.cumsum(pi[top])
    keep = top[: min(max_blocks, int(np.searchsorted(cm, mass)) + 1)]
    w = pi[keep] / pi[keep].sum()
    M = Cb[order][:, keep].toarray() * np_t[order][:, None]       # traces(sorted) x kept blocks
    inter = np.cumsum(M, axis=0)                                     # |S_k ∩ C_e|
    ssize = np.cumsum(np_t[order])[:, None]
    ce = ep[keep][None, :]
    b2 = beta * beta
    with np.errstate(divide="ignore", invalid="ignore"):
        f = (1 + b2) * inter / (b2 * ce + ssize)
    f = np.nan_to_num(f)
    ef = f @ w
    # tie groups: only cut between different p values
    ps = p_trace[order]
    cut_ok = np.r_[ps[:-1] > ps[1:] + 1e-15, True]
    ef = np.where(cut_ok, ef, -np.inf)
    k = int(np.argmax(ef))
    sel = np.zeros_like(p_trace, bool)
    if ef[k] > 0:
        sel[order[: k + 1]] = True
    return sel


def predict(bug: Bug, cfg: Cfg, cache=None):
    """-> (pred bool per test, p per test)"""
    nf_t, np_t = _counts(bug)
    cache = {} if cache is None else cache
    pi, Cb, ep = posterior(bug, cfg, nf_t, np_t, cache)
    p_tr = Cb @ pi
    for _ in range(cfg.iters):
        q = np.clip(p_tr, 0, 1) * cfg.eta
        pi, Cb, ep = posterior(bug, cfg, nf_t + np_t * q, np_t * (1 - q), cache)
        p_tr = Cb @ pi
    p_tr = np.clip(p_tr, 0.0, 1.0)
    passing_tr = np_t > 0
    if cfg.decision == "tau":
        sel = p_tr >= cfg.tau
    elif cfg.decision == "otsu":
        from baselines import otsu
        x = p_tr[bug.trace[bug.passing]]
        sel = p_tr > otsu(x)
    elif cfg.decision == "ef1":
        sel = expected_fbeta_set(p_tr, np_t, Cb, pi, Cb.T @ np_t, cfg.beta)
    elif cfg.decision == "none":
        sel = np.zeros_like(p_tr, bool)
    else:
        raise ValueError(cfg.decision)
    sel &= passing_tr
    p = p_tr[bug.trace] * bug.passing
    pred = sel[bug.trace] & bug.passing
    if cfg.cap > 0:
        k = int(np.ceil(cfg.cap * bug.failing.sum()))
        idx = np.flatnonzero(pred)
        if idx.size > k:
            keep = idx[np.argsort(-p[idx], kind="stable")[:k]]
            pred = np.zeros_like(pred)
            pred[keep] = True
    return pred, p


def llr_scores(bug: Bug, n: int = 2, k: float = 0.5, restrict: str = "fail"):
    """Per unique trace: mean log-likelihood ratio of its n-grams under the failing-trace model vs the
    passing-trace model (add-k smoothed n-gram frequency models; n=1 = point unigrams).
    restrict="fail": only n-grams that occur in some failing trace (the suspicious ones)."""
    G = bug.ngrams(n).tocsr()
    nf_t, np_t = _counts(bug)
    cf = G.T @ nf_t
    cp = G.T @ np_t
    V = G.shape[1]
    lr = np.log((cf + k) / (cf.sum() + k * V)) - np.log((cp + k) / (cp.sum() + k * V))
    if restrict == "fail":
        lr = np.where(cf > 0, lr, 0.0)
    tot = np.asarray(G.sum(axis=1)).ravel()
    with np.errstate(divide="ignore", invalid="ignore"):
        s = np.nan_to_num((G @ lr) / tot)
    return s


def predict_llr(bug: Bug, n: int = 2, k: float = 0.5, restrict: str = "fail", decision: str = "otsu"):
    from baselines import otsu
    s = llr_scores(bug, n, k, restrict)
    x = s[bug.trace[bug.passing]]
    t = otsu(x) if decision == "otsu" else 0.0
    return (s[bug.trace] > t) & bug.passing
