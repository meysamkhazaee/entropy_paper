"""How much does the evaluation protocol of a supervised CC detector matter? Dev bugs only, post hoc, no model is selected.

Same features and same random forest, 10 folds made either (a) over bugs or (b) over tests, so that labelled tests of the
evaluated bug are in the training data. (c) one forest per bug on its raw coverage, folds over its tests.
Labels of passing tests only. core: the same comparison with CORE's data set-up (ASE 2024, section 4.1): tests of all bugs pooled, non-CC tests sampled down to
the number of CC tests, also in the test folds.
usage: lfp_protocol.py ab | c | core   -> results/lfp_dev_protocol_<part>.txt"""
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import GroupKFold, KFold

import final as FN, harness as H

PART = sys.argv[1] if len(sys.argv) > 1 else "ab"
HP = dict(n_estimators=50, min_samples_leaf=2, random_state=0)


def one(p):
    b = H.load(p)
    if not b.cc_eligible or not b.passing.any():
        return None
    ok = b.passing & (b.cc >= 0)
    y = (b.cc[ok] == 1).astype(int)
    C = b.cov_pt[:, 1:].tocsr()
    tr = b.trace[ok]
    cf = np.asarray(C[b.trace[b.failing]].mean(0)).ravel()
    cp = np.asarray(C[b.trace[b.passing]].mean(0)).ravel()
    F, P = b.failing.sum(), b.passing.sum()
    och = cf * F / np.sqrt(F * np.maximum(cf * F + cp * P, 1e-9))
    n = np.maximum(np.asarray(C.sum(1)).ravel(), 1)
    sim = np.asarray((C @ C[np.unique(b.trace[b.failing])].T).max(1).todense()).ravel()
    D = C.multiply(och[None, :]).tocsr()
    mx = np.asarray(D.max(1).todense()).ravel()
    X = np.c_[np.log(n), n / C.shape[1], np.asarray(D.sum(1)).ravel() / n, mx, mx / och.max(), C @ cf / max(cf.sum(), 1e-9),
              sim / n, sim / max(cf.sum(), 1), C @ (cf >= 1).astype(float) / max((cf >= 1).sum(), 1)]
    X = np.c_[X, np.log(len(n)) * np.ones(len(X)), np.log(P) * np.ones(len(X))][tr]
    q = np.zeros(len(y), bool)                              # (c)
    if PART == "c" and len(y) >= 10 and 0 < y.sum():
        keep = np.diff(C[np.unique(tr)].tocsc().indptr) > 0
        U = C[:, keep]
        h = U[np.unique(tr)].T @ np.random.default_rng(0).random(len(np.unique(tr)))      # points with equal coverage
        U = U[:, np.unique(h, return_index=True)[1]].tocsr()[tr].astype(np.float32)
        for a, t in KFold(10, shuffle=True, random_state=0).split(y):
            q[t] = RandomForestClassifier(n_jobs=1, **HP).fit(U[a], y[a]).predict(U[t]) == 1
    return b.key, X.astype(np.float32), y, q


def summary(name, Y, Q):
    f, T = [], np.zeros(3)
    for y, q in zip(Y, Q):
        tp, fp, fn = (q & (y == 1)).sum(), (q & (y == 0)).sum(), (~q & (y == 1)).sum()
        T += tp, fp, fn
        f.append(2 * tp / (2 * tp + fp + fn) if tp + fp + fn else 1.0)
    return f"{name}: per-bug F1 {np.mean(f):.3f}, pooled F1 {2 * T[0] / (2 * T[0] + T[1] + T[2]):.3f}"


if __name__ == "__main__":
    t0 = time.time()
    with ProcessPoolExecutor(6) as ex:
        R = [r for r in ex.map(one, FN.paths("dev")) if r]
    g = np.repeat(np.arange(len(R)), [len(r[2]) for r in R])
    X, y = np.concatenate([r[1] for r in R]), np.concatenate([r[2] for r in R])
    Y = [r[2] for r in R]
    out = [f"{len(R)} dev bugs, {len(y)} passing tests, {y.sum()} CC"]
    if PART == "ab":
        for name, sp in (("(a) folds over bugs", GroupKFold(10).split(X, y, g)), ("(b) folds over tests", KFold(10, shuffle=True, random_state=0).split(X))):
            q = np.zeros(len(y), bool)
            for a, t in sp:
                q[t] = RandomForestClassifier(n_jobs=6, **HP).fit(X[a], y[a]).predict(X[t]) == 1
            out.append(summary(name + ", same 11 features", Y, [q[g == i] for i in range(len(R))]))
    elif PART == "core":
        P = np.array([r[0].split("-")[0] for r in R])[g]
        for s in range(5):                                  # repeated sampling
            rng = np.random.default_rng(s)
            k = np.sort(np.r_[np.flatnonzero(y == 1), rng.choice(np.flatnonzero(y == 0), y.sum(), replace=False)])
            Xk, yk, gk, pk = X[k], y[k], g[k], P[k]
            for name, sp in (("bugs", GroupKFold(10).split(Xk, yk, gk)), ("tests", KFold(10, shuffle=True, random_state=s).split(Xk))):
                q = np.zeros(len(yk), bool)
                for a, t in sp:
                    q[t] = RandomForestClassifier(n_jobs=6, **HP).fit(Xk[a], yk[a]).predict(Xk[t]) == 1
                f = lambda m, q: 2 * (q & (yk == 1))[m].sum() / (q[m].sum() + yk[m].sum())
                al = np.ones(len(yk), bool)
                out.append(f"seed {s}, balanced, folds over {name}: F1 {f(al, q):.3f}, mean of projects "
                           f"{np.mean([f(pk == u, q) for u in np.unique(pk)]):.3f}; every passing test: {f(al, al):.3f}, "
                           f"{np.mean([f(pk == u, al) for u in np.unique(pk)]):.3f}")
    else:
        out.append(summary("(c) folds over the tests of each bug, raw coverage", Y, [r[3] for r in R]))
    Path(f"results/lfp_dev_protocol_{PART}.txt").write_text("\n".join(out) + "\n")
    print("\n".join(out), f"\n{time.time() - t0:.0f} s")
