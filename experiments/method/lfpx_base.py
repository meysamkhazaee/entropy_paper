"""Fair control for LFP-X: classify the tests directly, with the same past bugs (their CC labels) and the same evidence.

Per unique passing trace: coverage similarity to the failing runs, share of failing-only / core points, aggregates of Ochiai over the executed points, the
values of LFP-X's point features at the best executed points (names included), test class shared with a failing test, sizes. Learners: gradient-boosted trees,
random forest, logistic regression; every bug weighs the same; the threshold comes from out-of-fold predictions on the other projects.
usage: lfpx_base.py gbm|rf|logit [noname]"""
import pickle
import sys
import warnings

import numpy as np
import pandas as pd

import lfp as L
import lfpx as M

warnings.filterwarnings("ignore")
AGG = ["ochiai", "dstar", "m_och", "mm_och", "sim8_och", "st_meth", "st_file", "o_rec", "nm_class", "nm_meth", "nx_pkg", "nx_all", "nx_idf_rk", "nx_cls_rel"]


def test_features(d, noname=False):
    K, n, J = d["K"], d["n"], d["J"]
    if not len(n):
        return np.zeros((0, 1), np.float32)
    N, X = d["names"], d["X"]
    cs = np.bincount(d["cls"]).astype(float)
    size = np.maximum(d["size"], 1)
    inter = K @ cs
    core = np.bincount(d["cls"], weights=X[:, N.index("core")])
    ep = K.T @ n / n.sum()
    P, F = n.sum(), d["nf"].sum()
    rare = 1 - ep
    f = [inter / size, inter / cs.sum(), J, J / J.max(), pd.Series(J).rank(pct=True).to_numpy(), K @ core / max(core.sum(), 1), K @ (cs * rare) / max((cs * rare).sum(), 1e-9),
         np.log(size), np.full(len(n), np.log1p(P)), np.full(len(n), np.log(F)), np.full(len(n), np.log(cs.sum())), np.full(len(n), J.max()), np.full(len(n), np.average(J, weights=n))]
    if not noname:
        f.append(d["same"])
    for a in AGG:
        if noname and a.startswith(("nm_", "nx_")):
            continue
        v = X[:, N.index(a)]
        c = np.full(K.shape[1], -np.inf)
        np.maximum.at(c, d["cls"], v)
        lo = c.min()
        g = K.multiply((c - lo + 1e-3)[None]).tocsr()
        mx = g.max(1).toarray().ravel()
        f += [mx - (c.max() - lo + 1e-3), g.sum(1).A1 / np.maximum(K.sum(1).A1, 1) if hasattr(g.sum(1), "A1") else np.asarray(g.sum(1)).ravel() / np.maximum(np.asarray(K.sum(1)).ravel(), 1)]
        top = c >= np.sort(c)[-min(len(c), 10)]
        f.append(np.asarray(K[:, top].mean(1)).ravel())
    return np.nan_to_num(np.column_stack(f)).astype(np.float32)


def model(kind):
    if kind == "gbm":
        import lightgbm as lgb
        return lgb.LGBMClassifier(n_estimators=300, learning_rate=.05, num_leaves=15, min_child_samples=100, reg_lambda=10, colsample_bytree=.5, subsample=.7, subsample_freq=1,
                                  max_bin=63, n_jobs=2, verbose=-1, random_state=0)
    if kind == "rf":
        from sklearn.ensemble import RandomForestClassifier
        return RandomForestClassifier(n_estimators=200, min_samples_leaf=5, max_samples=.3, n_jobs=2, random_state=0)
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    return make_pipeline(StandardScaler(), LogisticRegression(C=.1, max_iter=1000))


def fit_model(T, X, kind, cap=300, seed=0):
    r = np.random.default_rng(seed)
    A, y, w = [], [], []
    for d in T:
        k, m = d["key"], len(d["n"])
        if not m:
            continue
        i = r.choice(m, cap, replace=True, p=d["n"] / d["n"].sum()) if m > cap else np.arange(m)
        v = np.ones(cap) if m > cap else d["n"]
        A.append(X[k][i]), y.append(d["lab"][i]), w.append(v / v.sum())
    y, w = np.concatenate(y), np.concatenate(w)
    m = model(kind)
    kw = {"logisticregression__sample_weight": w / w.mean()} if kind == "logit" else {"sample_weight": w / w.mean()}
    m.fit(np.concatenate(A), y, **kw)
    return m


def fit(T, X, kind):
    m = fit_model(T, X, kind)
    return lambda k: m.predict_proba(X[k])[:, 1] if len(X[k]) else np.zeros(0)


def decide(D, P):
    A = np.array([[M.conf(d, P[d["key"]] >= t) for t in L.TAUS] for d in D], float)
    f = np.where(A.sum(2) == 0, 1., 2 * A[..., 0] / np.maximum(2 * A[..., 0] + A[..., 1] + A[..., 2], 1))
    pr = np.array([d["project"] for d in D])
    out, par = np.zeros((len(D), 3)), {}
    for h in np.unique(pr):
        t = A[pr != h].sum(0)
        j = int(np.argmax(2 * t[:, 0] / (2 * t[:, 0] + t[:, 1] + t[:, 2]) + f[pr != h].mean(0)))
        out[pr == h], par[h] = A[pr == h, j], L.TAUS[j]
    return out, par


def main():
    kind, _, nn = sys.argv[1].partition("-")
    D = M.load()
    for d in D:
        d["key"] = (d["bug"], d["set"])
    X = {d["key"]: test_features(d, nn == "noname") for d in D}
    P = {}
    for h in sorted({d["project"] for d in D}):
        f = fit([d for d in D if d["project"] != h], X, kind)
        P.update({d["key"]: f(d["key"]) for d in D if d["project"] == h})
    C, par = decide(D, P)
    R = pd.DataFrame(dict(bug=[d["bug"] for d in D], set=[d["set"] for d in D], project=[d["project"] for d in D], rule="direct", tp=C[:, 0], fp=C[:, 1], fn=C[:, 2],
                          f1=[M.f1(c) for c in C], n_cc=[d["n"][d["lab"]].sum() for d in D], rank=np.nan, nll=np.nan))
    pickle.dump((P, R), open(M.OUT / f"direct_{sys.argv[1]}.pkl", "wb"))
    g = R[["tp", "fp", "fn"]].sum()
    print(f"direct {sys.argv[1]:14} F1 {R.f1.mean():.3f} [" + " ".join(f"{s}:{R.f1[R.set == s].mean():.3f}" for s in M.SETS) + f"] pooled {2 * g.tp / (2 * g.tp + g.fp + g.fn):.3f} "
          f"noCC {R.f1[R.n_cc == 0].mean():.2f}")


if __name__ == "__main__":
    main()
