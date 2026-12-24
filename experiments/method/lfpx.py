"""LFP-X, development on all bugs whose results are already known (Dev, V1-test, V2-fresh, BugsInPy): leave-one-project-out.

Posterior: pi = softmax(f(x)) over the candidate points of a bug, trained on -log pi(faulty points); f linear (LFP) or gradient-boosted trees.
Decision: fixed threshold on p(t), or the Bayes decision for F1: if e is the fault, the CC tests are exactly the passing tests T_e that run e, so
E[F1(S)] = sum_e pi(e) 2|S & T_e| / (|S| + |T_e|), with 1 for S = T_e = {}; take the prefix S of the tests ordered by p(t) that maximises it.
"""
from __future__ import annotations

import pickle
import warnings

import numpy as np
import pandas as pd
from scipy.stats import wilcoxon

import lfp as L
from lfpx_data import OUT

warnings.filterwarnings("ignore")
SETS = ("dev", "test", "fresh", "bugsinpy")
GAMMAS = (.4, .5, .6, .7, .85, 1., 1.25, 1.5)
OLD = None


def reach_features(d):
    """which passing tests run the point: how close are they to the failing runs, how many share the failing test's class (label-free)"""
    K, n, J, c = d["K"], d["n"], d["J"], d["cls"]
    T = K.T @ n if len(n) else np.zeros(K.shape[1])
    P = max(n.sum(), 1)
    m = lambda v: (K.T @ (n * v) / np.maximum(T, 1e-9) if len(n) else T)
    a = np.average(J, weights=n) if len(n) else 0.
    s, q = T / P, m(J)
    s0 = np.average(d["same"], weights=n) if len(n) else 0.
    tc = m(d["same"])
    x = dict(r_sim=q, r_simx=q - a, r_tc=tc, r_tcx=tc - s0, r_logit=np.log((T + .5) / (P - T + .5)), r_sq=(s - .5) ** 2, r_all=(s > .95).astype(float),
             r_few=(T <= 2).astype(float), r_tcf1=2 * T * tc / np.maximum(T + (n * d["same"]).sum(), 1e-9) if len(n) else T,
             r_simcov=T * q / max((n * J).sum(), 1e-9) if len(n) else T)
    return {k: v[c] for k, v in x.items()}


def load(sets=SETS):
    D = []
    for s in sets:
        for f in sorted((OUT / s).glob("*.pkl")):
            d = pickle.load(open(f, "rb"))
            d["set"] = s
            x = reach_features(d)
            d["names"] = d["names"] + list(x)
            d["X"] = np.column_stack([d["X"], *x.values()]).astype(np.float32)
            D.append(d)
    return D


# ---------------------------------------------------------------- reading a posterior

def softmax(s):
    s = np.exp(s - s.max())
    return s / s.sum()


def mass(d, pi):
    return np.bincount(d["cls"], weights=pi, minlength=d["K"].shape[1])


def probs(d, m):
    return np.clip(d["K"] @ m, 0, 1)


def conf(d, sel):
    n, y = d["n"], d["lab"]
    return n[sel & y].sum(), n[sel & ~y].sum(), n[~sel & y].sum()


def f1(c):
    return 1.0 if sum(c) == 0 else 2 * c[0] / (2 * c[0] + c[1] + c[2])


def bayes_set(d, m, p=None):
    """prefix of the tests ordered by p with the highest expected F1 under the class masses m"""
    n = d["n"]
    if not len(n):
        return np.zeros(0, bool), 1.0
    p = probs(d, m) if p is None else p
    o = np.argsort(-p, kind="stable")
    q = np.round(p[o], 9)
    end = np.flatnonzero(np.r_[q[1:] != q[:-1], True])
    keep = np.argsort(-m)
    keep = keep[:np.searchsorted(np.cumsum(m[keep]), .9995) + 1]
    if len(end) > 400:
        end = end[np.unique(np.linspace(0, len(end) - 1, 400).astype(int))]
    B = d["K"][o][:, keep].toarray() * n[o][:, None]
    tp = np.cumsum(B, 0)
    T = tp[-1]
    tp = tp[end]
    S = np.cumsum(n[o])[end]
    v = m[keep]
    e = np.r_[v[T == 0].sum(), (2 * tp / (S[:, None] + T)) @ v]
    k = int(np.argmax(e))
    sel = np.zeros(len(n), bool)
    if k:
        sel[o[:end[k - 1] + 1]] = True
    return sel, e[k]


# ---------------------------------------------------------------- learners

def thin(T, cap, seed=0):
    """at most cap fault-free points per bug, sampled; off = log weight that keeps the softmax unbiased"""
    r, out = np.random.default_rng(seed), []
    for d in T:
        if not d["y"].any():
            continue
        neg = np.flatnonzero(~d["y"])
        o = np.zeros(len(d["y"]))
        if len(neg) > cap:
            o[neg] = np.log(len(neg) / cap)
            neg = r.choice(neg, cap, replace=False)
        k = np.sort(np.r_[np.flatnonzero(d["y"]), neg])
        out.append(dict(X=d["X"][k], y=d["y"][k], off=o[k]))
    return out


def reach_labels(d, kappa):
    """soft label of a point e: F1(T_e, CC tests)^kappa, where T_e = passing tests that run e. 1 = e has exactly the reach of the fault"""
    n, lab, K = d["n"], d["lab"], d["K"]
    if not len(n):
        return np.ones(len(d["X"]))
    T, I = K.T @ n, K.T @ (n * lab)
    f = np.where(T + (n * lab).sum() == 0, 1., 2 * I / np.maximum(T + (n * lab).sum(), 1e-9))
    return (f ** kappa)[d["cls"]]


def thin_soft(T, cap, kappa, seed=0):
    r, out = np.random.default_rng(seed), []
    for d in T:
        y = reach_labels(d, kappa)
        if y.max() < 1e-3:
            continue
        o, k = np.zeros(len(y)), []
        top = y >= .5 * y.max()                             # sample well and badly matching points separately
        for g in (np.flatnonzero(top), np.flatnonzero(~top)):
            if len(g) > cap:
                o[g] = np.log(len(g) / cap)
                g = r.choice(g, cap, replace=False)
            k.append(g)
        k = np.sort(np.concatenate(k))
        out.append(dict(X=d["X"][k], y=y[k], off=o[k]))
    return out


def fit_logit(T, cols, l2=.1, cap=600, kappa=0, **_):
    """LFP's conditional logit and penalty, solved with L-BFGS; kappa > 0: trained on the reach of the points instead of their fault label"""
    from scipy.optimize import minimize
    T = thin_soft(T, cap, kappa) if kappa else thin(T, cap)
    X = np.concatenate([d["X"][:, cols] for d in T]).astype(float)
    off, y = np.concatenate([d["off"] for d in T]), np.concatenate([d["y"] for d in T])
    y = y.astype(float)
    size = np.array([len(d["X"]) for d in T])
    st, b = np.r_[0, np.cumsum(size)[:-1]], np.repeat(np.arange(len(T)), size)
    v = np.exp(off)
    v /= np.add.reduceat(v, st)[b] * len(T)
    mu = v @ X
    sd = np.sqrt(v @ (X - mu) ** 2) + 1e-6
    Z = (X - mu) / sd

    def loss(w):
        s = Z @ w + off
        s -= np.maximum.reduceat(s, st)[b]
        e = np.exp(s)
        z, zy = np.add.reduceat(e, st), np.maximum(np.add.reduceat(y * e, st), 1e-300)
        g = e / z[b] - y * e / zy[b]
        return (np.log(z) - np.log(zy)).mean() + l2 * w @ w, Z.T @ g / len(T) + 2 * l2 * w
    w = minimize(loss, np.zeros(len(cols)), jac=True, method="L-BFGS-B", options=dict(maxiter=300)).x
    f = lambda d: ((d["X"][:, cols] - mu) / sd) @ w
    f.w, f.mu, f.sd = w, mu, sd
    return f


def fit_gbm(T, cols, rounds=300, lr=.05, leaves=15, min_leaf=20, l2=5., ff=.5, bag=.7, seed=0, seeds=1, hfloor=.0, threads=2, cap=600, kappa=0, **_):
    """gradient-boosted trees with the conditional-logit loss; every bug weighs the same"""
    import lightgbm as lgb
    T = thin_soft(T, cap, kappa) if kappa else thin(T, cap)
    X = np.concatenate([d["X"][:, cols] for d in T])
    off = np.concatenate([d["off"] for d in T])
    y = np.concatenate([d["y"] for d in T])
    size = np.array([len(d["X"]) for d in T])
    st = np.r_[0, np.cumsum(size)[:-1]]
    b = np.repeat(np.arange(len(T)), size)

    def obj(s, _):
        s = s + off
        s = s - np.maximum.reduceat(s, st)[b]
        e = np.exp(s)
        p = e / np.add.reduceat(e, st)[b]
        py = y * e
        r = py / np.maximum(np.add.reduceat(py, st)[b], 1e-30)
        return (p - r), np.maximum(p * (1 - p), hfloor) + 1e-6
    ms = []
    for k in range(seeds):
        ms.append(lgb.train(dict(objective=obj, learning_rate=lr, num_leaves=leaves, min_data_in_leaf=min_leaf, min_sum_hessian_in_leaf=1e-3, lambda_l2=l2,
                                 feature_fraction=ff, bagging_fraction=bag, bagging_freq=1, max_bin=63, verbose=-1, num_threads=threads, seed=seed + k,
                                 deterministic=True, force_row_wise=True), lgb.Dataset(X, y.astype(float), free_raw_data=False), rounds))

    def f(d):
        return np.mean([m.predict(d["X"][:, cols], num_threads=threads) for m in ms], 0)
    f.models = ms
    return f


LEARN = {"logit": fit_logit, "gbm": fit_gbm}


def oof(D, learner, cols, **kw):
    """leave-one-project-out scores of all points"""
    S = {}
    for h in sorted({d["project"] for d in D}):
        f = LEARN[learner]([d for d in D if d["project"] != h], cols, **kw)
        for d in D:
            if d["project"] == h:
                S[d["bug"], d["set"]] = f(d)
    return S


# ---------------------------------------------------------------- evaluation

def decide(D, S, rule):
    """per-bug confusion; the one parameter of a rule is chosen on the other projects (pooled + per-bug F1, LFP's criterion)"""
    grid = L.TAUS if rule == "tau" else GAMMAS if rule == "bayes" else (1.,)
    A = np.zeros((len(D), len(grid), 3))
    for i, d in enumerate(D):
        s = S[d["bug"], d["set"]]
        if rule == "tau":
            p = probs(d, mass(d, softmax(s)))
        for j, g in enumerate(grid):
            A[i, j] = conf(d, p >= g) if rule == "tau" else conf(d, bayes_set(d, mass(d, softmax(g * s)))[0])
    f = np.where(A.sum(2) == 0, 1., 2 * A[..., 0] / np.maximum(2 * A[..., 0] + A[..., 1] + A[..., 2], 1))
    pr = np.array([d["project"] for d in D])
    out, pick = np.zeros((len(D), 3)), {}
    for h in np.unique(pr):
        t = A[pr != h].sum(0)
        j = int(np.argmax(2 * t[:, 0] / (2 * t[:, 0] + t[:, 1] + t[:, 2]) + f[pr != h].mean(0)))
        out[pr == h], pick[h] = A[pr == h, j], grid[j]
    return out, pick


def table(D, S, rules=("tau", "bayes1", "bayes")):
    rows = []
    rk = np.array([L.first_rank(d, softmax(S[d["bug"], d["set"]])) for d in D])
    nll = np.array([-np.log(max(softmax(S[d["bug"], d["set"]])[d["y"]].sum(), 1e-300)) if d["y"].any() else np.nan for d in D])
    for r in rules:
        C, pick = decide(D, S, r)
        rows.append(pd.DataFrame(dict(bug=[d["bug"] for d in D], set=[d["set"] for d in D], project=[d["project"] for d in D], rule=r, tp=C[:, 0], fp=C[:, 1],
                                      fn=C[:, 2], f1=[f1(c) for c in C], n_cc=[d["n"][d["lab"]].sum() for d in D], rank=rk, nll=nll, par=[pick[d["project"]] for d in D])))
    return pd.concat(rows)


def show(name, R, base=None):
    for r, g in R.groupby("rule", sort=False):
        pb = " ".join(f"{s}:{g.f1[g.set == s].mean():.3f}" for s in SETS)
        c = g[["tp", "fp", "fn"]].sum()
        k = g.drop_duplicates(["bug", "set"])["rank"].dropna()
        t = f"{name:28} {r:7} F1 {g.f1.mean():.3f} [{pb}] pooled {2 * c.tp / (2 * c.tp + c.fp + c.fn):.3f} noCC {g.f1[g.n_cc == 0].mean():.2f}"
        t += f" | nll {g.nll.mean():.3f} GMR {np.exp(np.log(k).mean()):.2f} med {k.median():.1f} top1/5/10 {(k <= 1).sum()}/{(k <= 5).sum()}/{(k <= 10).sum()}"
        if base is not None:
            u = g.f1.to_numpy() - base.f1.to_numpy()
            v = (np.log(g["rank"]).to_numpy() - np.log(base["rank"]).to_numpy())
            v = v[np.isfinite(v)]
            if (u != 0).any():
                t += f" | dF1 {u.mean():+.3f} p {wilcoxon(u).pvalue:.1g}"
            if (v != 0).any():
                t += f" rank x{np.exp(v.mean()):.2f} p {wilcoxon(v).pvalue:.1g}"
        print(t, flush=True)
