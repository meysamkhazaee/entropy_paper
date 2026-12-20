"""LFP-C, development: replace the single threshold of LFP by a learned decision on top of the same posterior.

One threshold for all bugs fails on bugs without CC tests and on huge bugs (WORKLOG 3.10, 3.14). Here a second, small model turns the posterior's
CC probability p(t) into a decision that also sees the context of the bug: how p(t) compares with the other passing tests, the expected CC share,
the posterior mass no passing test reaches, the number of tests, similarity to the failing runs. It uses CC labels of past bugs only.
The fault posterior, and so the ranking of lines, is untouched.
Development data: v1.2 dev + fresh, nested leave-one-project-out: the posterior of a training bug never saw its project nor the held-out one, and
the threshold comes from predictions of a calibrator that did not see the bug's project.
usage: lfp_cal.py post    -> work/method/lfp/cal_<variant>.pkl (features, resumable)
       lfp_cal.py cv      -> results/lfp_cal_cv.{txt,csv}
"""
from __future__ import annotations

import pickle
import sys
import warnings
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context

import numpy as np
import pandas as pd
from scipy.stats import rankdata, wilcoxon

import lfp as L

warnings.filterwarnings("ignore")
FEAT = ["logit_p", "p_rel", "p_pct", "p_mean", "mass_free", "pi_max_run", "conc", "log_pass", "log_fail", "p_fail", "jac_max", "jac_mean", "share_run", "log_cand"]
D: list = []


def static(d):
    """per unique passing trace: number of passing tests, CC label, similarity to failing runs; independent of the posterior"""
    C = d["C"].tocsr()
    u, n = np.unique(d["trace"][d["pas"]], return_counts=True)
    lab = np.zeros(C.shape[0], bool)
    lab[d["trace"][d["pas"] & d["cc"]]] = True
    f = np.unique(d["trace"][~d["pas"]])
    size = np.asarray(C.sum(1)).ravel()
    I = (C[u] @ C[f].T).toarray()
    J = I / np.maximum(size[u][:, None] + size[f][None] - I, 1)
    ep = C[u].T @ n
    return dict(u=u, n=n, y=lab[u], f=f, jac_max=J.max(1), jac_mean=J.mean(1), share=size[u] / C.shape[1], free=ep == 0)


def trace_features(d, s, pi):
    C = d["C"]
    p = np.clip(C @ pi, 0, 1)
    q, n = p[s["u"]], s["n"]
    k = len(q)
    o = np.ones(k)
    mx = C[s["u"]].multiply(pi[None]).max(axis=1).toarray().ravel()
    lo = np.clip(q, 1e-6, 1 - 1e-6)
    return np.column_stack([np.log(lo / (1 - lo)), q / max(q.max(), 1e-12), rankdata(q) / k, o * (q @ n / n.sum()), o * pi[s["free"]].sum(), mx, o * (pi ** 2).sum(),
                            o * np.log(n.sum()), o * np.log((~d["pas"]).sum()), o * p[s["f"]].mean(), s["jac_max"], s["jac_mean"], s["share"],
                            o * np.log(len(pi))]).astype(np.float32)


def pair(job):
    """posterior without projects h and q -> features of the bugs of q for held-out h, and the reverse"""
    v, h, q = job
    f = L.CACHE / "cal_folds" / f"{v}_{h}_{q}.pkl"
    if f.exists():
        return
    pi = L.fit([d for d in D if d["project"] not in (h, q)], SETS[v], l2=.1)
    out = {}
    for d, s in zip(D, S):
        if d["project"] in (h, q) and len(s["u"]):
            x = pi(d)
            out[d["bug"]] = (trace_features(d, s, x), L.first_rank(d, x))
    f.parent.mkdir(exist_ok=True)
    pickle.dump(out, open(f, "wb"))
    print(v, h, q, flush=True)


def post():
    global D, S, SETS
    D = pickle.load(open(L.CACHE / "dev.pkl", "rb")) + pickle.load(open(L.CACHE / "fresh.pkl", "rb"))
    N = D[0]["names"]
    SETS = {"LFP": [i for i, n in enumerate(N) if not n.startswith("o_")], "LFP-noname": [i for i, n in enumerate(N) if not n.startswith("nm_")]}
    S = [static(d) for d in D]
    prs = sorted({d["project"] for d in D})
    jobs = [(v, h, q) for v in SETS for i, h in enumerate(prs) for q in prs[i:]]
    with ProcessPoolExecutor(3, mp_context=get_context("fork")) as ex:
        list(ex.map(pair, jobs))
    meta = {d["bug"]: dict(project=d["project"], n=s["n"], y=s["y"]) for d, s in zip(D, S)}
    pickle.dump(meta, open(L.CACHE / "cal_meta.pkl", "wb"))


def f1(y, n, hit):
    tp, fp, fn = n[y & hit].sum(), n[~y & hit].sum(), n[y & ~hit].sum()
    return (tp, fp, fn), 1.0 if tp + fp + fn == 0 else 2 * tp / (2 * tp + fp + fn)


TAUS = np.round(np.arange(.05, .96, .05), 2)


def pick(P, M, bugs):
    """threshold with the best pooled + per-bug F1, LFP's own criterion"""
    best = []
    for t in TAUS:
        r = [f1(M[b]["y"], M[b]["n"], P[b] >= t) for b in bugs]
        c = np.array([x[0] for x in r], float).sum(0)
        best.append(2 * c[0] / max(2 * c[0] + c[1] + c[2], 1) + np.mean([x[1] for x in r]))
    return TAUS[int(np.argmax(best))]


def learner(kind):
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    if kind == "logit":
        return make_pipeline(StandardScaler(), LogisticRegression(C=.1, max_iter=2000)), "logisticregression__sample_weight"
    return HistGradientBoostingClassifier(max_iter=100, learning_rate=.05, max_leaf_nodes=8, min_samples_leaf=200, l2_regularization=10, random_state=0), "sample_weight"


def train(kind, X, M, bugs):
    m, sw = learner(kind)
    w = np.concatenate([M[b]["n"] / M[b]["n"].sum() for b in bugs])       # every bug weighs the same
    return m.fit(np.concatenate([X[b] for b in bugs]), np.concatenate([M[b]["y"] for b in bugs]), **{sw: w * len(w) / w.sum()})


def held_out(job):
    v, kind, h, prs = job
    M = pickle.load(open(L.CACHE / "cal_meta.pkl", "rb"))
    X, rank = {}, {}
    for q in prs:
        a, b = sorted((h, q))
        for k, (x, r) in pickle.load(open(L.CACHE / "cal_folds" / f"{v}_{a}_{b}.pkl", "rb")).items():
            if M[k]["project"] == q:
                X[k], rank[k] = x, r
    tr, te = [b for b in X if M[b]["project"] != h], [b for b in X if M[b]["project"] == h]
    if kind == "threshold":
        P = {b: 1 / (1 + np.exp(-X[b][:, 0])) for b in X}
        tau = pick(P, M, tr)
    else:
        P = {}
        for q in prs:
            if q != h:
                m = train(kind, X, M, [b for b in tr if M[b]["project"] != q])
                P.update({b: m.predict_proba(X[b])[:, 1] for b in tr if M[b]["project"] == q})
        tau = pick(P, M, tr)
        m = train(kind, X, M, tr)
        P.update({b: m.predict_proba(X[b])[:, 1] for b in te})
    print("fold", v, kind, h, flush=True)
    out = []
    for b in te:
        c, f = f1(M[b]["y"], M[b]["n"], P[b] >= tau)
        out.append(dict(variant=v, decision=kind, bug=b, project=h, tau=tau, tp=c[0], fp=c[1], fn=c[2], f1=f, n_cc=int(M[b]["n"][M[b]["y"]].sum()), rank=rank[b]))
    return out


def cv():
    M = pickle.load(open(L.CACHE / "cal_meta.pkl", "rb"))
    prs = sorted({m["project"] for m in M.values()})
    with ProcessPoolExecutor(5) as ex:
        R = pd.DataFrame([r for q in ex.map(held_out, [(v, k, h, prs) for v in ("LFP", "LFP-noname") for k in ("threshold", "logit", "gbm") for h in prs]) for r in q])
    R.to_csv("results/lfp_cal_cv.csv", index=False)
    rows = []
    for (v, k), g in R.groupby(["variant", "decision"], sort=False):
        base, g = R[(R.variant == v) & (R.decision == "threshold")].set_index("bug"), g.set_index("bug")
        r = dict(variant=v, decision=k, bugs=len(g), F1_perbug=g.f1.mean(), F1_pooled=2 * g.tp.sum() / (2 * g.tp + g.fp + g.fn).sum(),
                 F1_noCC=g.f1[g.n_cc == 0].mean(), F1_1_100=g.f1[(g.n_cc > 0) & (g.n_cc <= 100)].mean(), F1_big=g.f1[g.n_cc > 100].mean(),
                 F1_dev=g.f1[g.project.isin(["Chart", "Closure", "Lang", "Math", "Mockito", "Time"])].mean())
        u = g.f1 - base.f1[g.index]
        if (u != 0).any():
            r["vs threshold +/- (p)"] = f"{(u > 0).sum()}/{(u < 0).sum()} ({wilcoxon(u).pvalue:.3g})"
        rows.append(r)
    txt = (f"LFP-C development, {R.bug.nunique()} bugs (v1.2 dev + fresh), nested leave-one-project-out. F1_noCC: bugs without CC tests; F1_big: > 100 CC tests. "
           "p: Wilcoxon, uncorrected.\n\n" + pd.DataFrame(rows).round(3).to_markdown(index=False))
    open("results/lfp_cal_cv.txt", "w").write(txt + "\n")
    print(txt)


if __name__ == "__main__":
    {"post": post, "cv": cv}[sys.argv[1]]()
