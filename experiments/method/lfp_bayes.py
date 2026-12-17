"""Generative fault posteriors as label-free baselines: is it worth learning the posterior? Dev only.

Model (our own implementation of the idea of JBI-FPPD, transferred from products to tests, and of BARINEL's intermittent faults):
element j is faulty with failure probability q_j; a test fails with probability 1 - (1 - eps) prod_{j executed} (1 - q_j), eps = 1 / (N + 1).
Elements are the points executed by a failing test; points with identical coverage form one class.
- single: exactly one faulty point, q ~ Beta(1/2, 1/2) integrated out in closed form; prior uniform over points, or over classes.
- multi:  any number of faulty classes, activation 1 - exp(-1.5 * share of points), q on a 9-point grid; annealed particles with Gibbs and
          relocation moves (the prior and constants of JBI-FPPD, without its product-line-specific grouping and allocation).
CC probability of a passing test: posterior probability that it executes a faulty element. Decision: >= 0.5 (JBI-FPPD's rule), or tau chosen
on the other projects exactly as for LFP. FL: posterior mass summed per line. Nothing else is tuned; all variants are reported.

usage: lfp_bayes.py check | lfp_bayes.py dev     -> results/lfp_dev_bayes.{txt,csv}
"""
from __future__ import annotations

import pickle
import sys
import time
import warnings
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from multiprocessing import get_context

import numpy as np
import pandas as pd
import scipy.sparse as sp
from scipy.special import betaln, logsumexp, softmax
from scipy.stats import wilcoxon

import lfp as L

warnings.filterwarnings("ignore")
Q = np.r_[0.0, np.sort((1 + np.cos((2 * np.arange(1, 10) - 1) * np.pi / 18)) / 2)]      # inactive, then 9 Chebyshev nodes
LOGS = np.log1p(-Q)
D = []


def classes(d):
    """points with identical coverage -> class id per point, and traces x classes"""
    C = d["C"].tocsc()
    rng = np.random.default_rng(0)
    h = C.T @ rng.random((C.shape[0], 2))
    _, first, g = np.unique(np.round(h, 6), axis=0, return_index=True, return_inverse=True)
    return np.ravel(g), C[:, first].tocsr()


def counts(d):
    U = d["C"].shape[0]
    f = np.bincount(d["trace"], weights=(~d["pas"]).astype(float), minlength=U)
    p = np.bincount(d["trace"], weights=d["pas"].astype(float), minlength=U)
    return f, p


def single(ef, ep, F, P, logprior):
    """log posterior of 'this element is the only fault'"""
    eps = 1 / (F + P + 1)
    s = (F - ef) * np.log(eps) + (P - ep) * np.log1p(-eps) + betaln(ef + .5, ep + .5) - betaln(.5, .5) + logprior
    return s - logsumexp(s)


def multi(A, nf, ep, n_pass, mass, particles=256, sweeps=2, extra=6, moves=50, seed=0):
    """A: failing patterns x classes, nf: their counts, ep: passing tests per class. -> activity samples, smoothed inclusion probability"""
    rng = np.random.default_rng(seed)
    G, M = A.shape[1], particles
    A = A.astype(float)
    eps = 1 / (nf.sum() + n_pass + 1)
    act = -np.expm1(-1.5 * mass)
    prior = np.column_stack([np.log1p(-act), np.repeat(np.log(act[:, None] / 9), 9, axis=1)])
    cols = [np.flatnonzero(A[:, j]) for j in range(G)]
    S = np.array([rng.choice(10, size=M, p=softmax(prior[j])) for j in range(G)]).T
    surv = np.log1p(-eps) + LOGS[S] @ A.T
    fail = lambda s: np.log(-np.expm1(np.minimum(s, -1e-300)))
    pas = LOGS[S] @ ep
    beta, steps, row = 0.0, 0, np.arange(M)

    def sweep(beta, acc=None):
        nonlocal surv, pas
        for j in rng.permutation(G):
            c = cols[j]
            base = surv[:, c] - LOGS[S[:, j], None]
            cond = LOGS[None] * ep[j] + np.einsum("mlk,k->ml", fail(base[:, None] + LOGS[None, :, None]), nf[c])
            pr = softmax(beta * cond + prior[j], axis=1)
            if acc is not None:
                acc[j] += 1 - pr[:, 0].mean()
            new = np.minimum((rng.random((M, 1)) > np.cumsum(pr, axis=1)).sum(1), 9)
            pas += (LOGS[new] - LOGS[S[:, j]]) * ep[j]
            S[:, j] = new
            surv[:, c] = base + LOGS[new, None]
        if G > 1:       # move an active fault to an inactive class; symmetric, since the number of active classes does not change
            for _ in range(moves):
                r = rng.random((M, G))
                on = S > 0
                j, k = np.argmax(np.where(on, r, -1), 1), np.argmax(np.where(on, -1, r), 1)
                ok = on.any(1) & ~on.all(1)
                sj = S[row, j]
                ns = surv + LOGS[sj, None] * (A[:, k] - A[:, j]).T
                np_ = pas + LOGS[sj] * (ep[k] - ep[j])
                a = beta * (np_ - pas + (fail(ns) - fail(surv)) @ nf) + prior[k, sj] + prior[j, 0] - prior[j, sj] - prior[k, 0]
                w = np.flatnonzero(ok & (np.log(rng.random(M)) < a))
                S[w, k[w]], S[w, j[w]] = sj[w], 0
                surv[w], pas[w] = ns[w], np_[w]
    while beta < 1:
        ll = pas + fail(surv) @ nf
        lo, hi = 0.0, 1 - beta
        ess = lambda t: 1 / (softmax(t * ll) ** 2).sum()
        if ess(hi) < .8 * M:
            for _ in range(30):
                mid = (lo + hi) / 2
                lo, hi = (lo, mid) if ess(mid) < .8 * M else (mid, hi)
            hi = max(lo, 1e-6)
        w = softmax(hi * ll)
        i = np.minimum(np.searchsorted(np.cumsum(w), (rng.random() + row) / M), M - 1)
        S, surv, pas = S[i].copy(), surv[i].copy(), pas[i].copy()
        beta, steps = min(1.0, beta + hi), steps + 1
        for _ in range(sweeps):
            sweep(beta)
    acc, keep = np.zeros(G), []
    for _ in range(extra):
        sweep(1.0, acc)
        keep.append(S > 0)
    return np.concatenate(keep), acc / extra, steps


def line_rank(d, logp):
    """tie-averaged rank of the first faulty line; lines scored by the summed posterior of their points, in log space"""
    if d["fault_lines"].size == 0:
        return np.nan
    ln, g = np.unique(d["line"], return_inverse=True)
    m = np.full(len(ln), -np.inf)
    np.maximum.at(m, g, logp)
    s = m + np.log(np.bincount(g, weights=np.exp(logp - m[g])))
    return L.first_rank({**d, "line": ln}, pd.Series(np.round(s, 9)).rank(method="dense").to_numpy())


def work(i):
    d, t0 = D[i], time.time()
    f, p = counts(d)
    g, K = classes(d)
    n = np.bincount(g)
    cf, cp = K.T @ f, K.T @ p
    F, P = f.sum(), p.sum()
    out = {}
    for nm, pr in (("single, uniform over points", np.log(n / n.sum())), ("single, uniform over classes", np.full(len(n), -np.log(len(n))))):
        lp = single(cf, cp, F, P, pr)
        out[nm] = (np.clip(K @ np.exp(lp), 0, 1)[d["trace"]] * d["pas"], line_rank(d, (lp - np.log(n))[g]))
    ft = np.flatnonzero(f)
    runs = [multi(K[ft].toarray(), f[ft], cp, P, n / n.sum(), seed=s) for s in (0, 1)]
    prob = [np.asarray((K @ sp.csc_matrix(a.T.astype(np.float32)) > 0).mean(1)).ravel() for a, _, _ in runs]
    used = np.unique(d["trace"][d["pas"]])
    inc = np.mean([r[1] for r in runs], 0)
    out["multi"] = (np.mean(prob, 0)[d["trace"]] * d["pas"], line_rank(d, (np.log(inc + 1e-300) - np.log(n))[g]))
    gap = float(np.abs(prob[0] - prob[1])[used].max()) if len(used) else 0.0
    print(d["bug"], len(n), "classes", [r[2] for r in runs], "steps", f"seed gap {gap:.2f} {time.time() - t0:.0f} s", flush=True)
    return out, gap


def check():
    """sampler against full enumeration on random small problems"""
    rng = np.random.default_rng(3)
    for t in range(6):
        G = 4
        X = rng.random((12, G)) < .5
        fails = np.zeros(12, bool)
        fails[:2] = True
        X[:2, 0] = True
        mass = rng.dirichlet(np.ones(G))
        eps = 1 / 13
        states = np.array(list(product(range(10), repeat=G)))
        act = -np.expm1(-1.5 * mass)
        pr = np.column_stack([np.log1p(-act), np.repeat(np.log(act[:, None] / 9), 9, axis=1)])
        sv = np.log1p(-eps) + LOGS[states] @ X.T
        w = softmax(sv[:, ~fails].sum(1) + np.log(-np.expm1(sv[:, fails])).sum(1) + pr[np.arange(G), states].sum(1))
        exact = w @ (states > 0)
        s, inc, _ = multi(X[fails], np.ones(2), X[~fails].sum(0).astype(float), 10, mass, particles=2000, seed=t)
        print("exact", exact.round(3), "sampled", s.mean(0).round(3), "smoothed", inc.round(3), "max gap", f"{np.abs(exact - inc).max():.3f}")


def dev():
    global D
    D = pickle.load(open(L.CACHE / "dev.pkl", "rb"))
    with ProcessPoolExecutor(4, mp_context=get_context("fork")) as ex:
        R = list(ex.map(work, range(len(D))))
    gap = np.array([r[1] for r in R])
    N, prj = D[0]["names"], np.array([d["project"] for d in D])
    conf, rank = {}, {}
    for m in R[0][0]:
        P = [r[0][m][0] for r in R]
        rank[m] = rank[m + ", tau 0.5"] = [r[0][m][1] for r in R]
        conf[m + ", tau 0.5"] = [L.conf(d, (p >= .5) & d["pas"]) for d, p in zip(D, P)]
        tau = {h: L.pick_tau([d for d in D if d["project"] != h], [p for d, p in zip(D, P) if d["project"] != h], "both") for h in set(prj)}
        conf[m] = [L.conf(d, (p >= tau[d["project"]]) & d["pas"]) for d, p in zip(D, P)]
    for m, c in {"LFP": [i for i, n in enumerate(N) if not n.startswith("o_")], "LFP-noname": [i for i, n in enumerate(N) if not n.startswith("nm_")],
                 "LFP spectra only": [i for i, n in enumerate(N) if not n.startswith(("o_", "nm_"))]}.items():
        r = L.cv(D, c, l2=.1)
        conf[m], rank[m] = [r[d["bug"]]["conf"] for d in D], [r[d["bug"]]["rank"] for d in D]
    conf["FPCC"] = [L.conf(d, d["fpcc"]) for d in D]
    rank["ochiai"] = [d["fl0"]["ochiai"]["first"] if d["fl0"] else np.nan for d in D]
    F = pd.DataFrame({m: L.f1s(c)[2] for m, c in conf.items()}, index=[d["bug"] for d in D])
    X = pd.DataFrame(rank, index=F.index)
    s = pd.read_csv("results/lfp_dev_sota/perbug.csv.gz")
    F["TriCoCo"] = s[(s.kind == "cc") & (s.method == "tricoco")].set_index("bug").f1
    t = []
    for m in dict.fromkeys([*F, *X]):
        r = dict(method=m)
        if m in F:
            r["CC F1 per bug"] = F[m].mean()
            if m in conf:
                r["CC F1 pooled"] = L.f1s(conf[m])[0]
            for o in ("LFP", "LFP-noname", "LFP spectra only"):
                if o != m:
                    x = F[[o, m]].dropna()
                    u = x[o] - x[m]
                    r[f"CC {o} +/- (p)"] = f"{(u > 0).sum()}/{(u < 0).sum()} ({wilcoxon(u).pvalue if (u != 0).any() else 1:.3g})"
        if m in X:
            r.update(MFR=X[m].mean(), median=X[m].median(), Top5=int((X[m] <= 5).sum()))
            for o in ("LFP", "LFP-noname", "LFP spectra only"):
                if o != m:
                    u = (np.log(X[m]) - np.log(X[o])).dropna()
                    r[f"FL {o} +/- (p)"] = f"{(u > 1e-12).sum()}/{(u < -1e-12).sum()} ({wilcoxon(u).pvalue if (u != 0).any() else 1:.3g})"
        t.append(r)
    txt = (f"Generative fault posteriors vs LFP on {len(D)} dev bugs (LFP and all tau: leave-one-project-out). +/-: bugs where the LFP variant is better / worse; Wilcoxon, "
           f"uncorrected, FL on log rank.\nmulti: largest difference of a test's CC probability between two seeds, median over bugs {np.median(gap):.3f}, above 0.1 in {(gap > .1).sum()} bugs\n\n"
           + pd.DataFrame(t).round(3).to_markdown(index=False))
    open("results/lfp_dev_bayes.txt", "w").write(txt + "\n")
    F.add_prefix("f1 ").join(X.add_prefix("rank ")).assign(seed_gap=gap).to_csv("results/lfp_dev_bayes.csv", index_label="bug")
    print(txt)


if __name__ == "__main__":
    check() if sys.argv[1] == "check" else dev()
