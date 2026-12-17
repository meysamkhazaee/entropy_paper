"""Per-bug decision rule for CC detection: the set of tests with the highest expected F1 under the fault posterior. Dev only.

If point e is the fault, the CC tests are exactly the passing tests T_e that execute e. Hence, for a candidate set S,
  E[F1(S)] = sum_e pi(e) * 2 |S & T_e| / (|S| + |T_e|)      (1 if both are empty).
Candidates are the top tests by p(t), so the rule is a threshold that adapts to each bug. pi^g, renormalised, with g = 1 (no parameter)
or g chosen on the other projects; the reference is the fixed tau of LFP. Leave-one-project-out; every variant is reported.
usage: lfp_ef1.py    -> results/lfp_dev_ef1.{txt,csv}
"""
import pickle
import warnings
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context

import numpy as np
import pandas as pd
import scipy.sparse as sp
from scipy.stats import wilcoxon

import lfp as L

warnings.filterwarnings("ignore")
GAMMAS = (.5, .75, 1.0, 1.5, 2.0)


def expected_f1_set(d, pi, cuts=300):
    """boolean prediction per test; uses coverage, outcomes and pi only"""
    U = d["C"].shape[0]
    w = np.bincount(d["trace"], weights=d["pas"].astype(float), minlength=U)
    p = np.clip(d["C"] @ pi, 0, 1)
    tr = np.flatnonzero(w > 0)
    tr = tr[np.argsort(-p[tr], kind="stable")]
    if not len(tr):
        return np.zeros(len(d["trace"]), bool)
    q = np.round(p[tr], 9)
    ends = np.flatnonzero(np.r_[q[1:] != q[:-1], True])     # traces with equal p stay together
    if len(ends) > cuts:
        ends = ends[np.unique(np.linspace(0, len(ends) - 1, cuts).astype(int))]
    grp = np.searchsorted(ends, np.arange(len(tr)))
    keep = np.argsort(-pi)
    keep = np.sort(keep[:np.searchsorted(np.cumsum(pi[keep]), .9999) + 1])
    A = sp.csr_matrix((w[tr], (grp, tr)), shape=(len(ends), U))
    tp = np.cumsum((A @ d["C"][:, keep]).toarray(), axis=0)      # cut x point: |S & T_e|
    size, n, v = np.cumsum(np.asarray(A.sum(1)).ravel()), tp[-1], pi[keep]
    ef = np.r_[v[n == 0].sum(), (2 * tp / (size[:, None] + n)) @ v]
    k = int(np.argmax(ef))
    if k == 0:
        return np.zeros(len(d["trace"]), bool)
    sel = np.zeros(U, bool)
    sel[tr[:ends[k - 1] + 1]] = True
    return sel[d["trace"]] & d["pas"]


def work(a):
    i, pi = a
    d, r = D[i], {}
    for g in GAMMAS:
        z = pi ** g
        r[g] = L.conf(d, expected_f1_set(d, z / z.sum()))
    return r


def pool_f1(T):
    tp, fp, fn = np.array(T, float).sum(0)
    return 2 * tp / (2 * tp + fp + fn), tp / max(tp + fp, 1), tp / max(tp + fn, 1)


def main():
    out, rows = [], []
    N = D[0]["names"]
    sets = {"LFP": [i for i, n in enumerate(N) if not n.startswith("o_")], "LFP-noname": [i for i, n in enumerate(N) if not n.startswith("nm_")]}

    def say(s):
        out.append(s)
        print(s, flush=True)
    say(f"{len(D)} dev bugs, leave-one-project-out; p: Wilcoxon on per-bug F1 vs the fixed threshold; interval: bootstrap over bugs of the pooled F1 difference")
    with ProcessPoolExecutor(3, mp_context=get_context("fork")) as ex:
        for name, cols in sets.items():
            R = {}
            for h in sorted({d["project"] for d in D}):
                tr = [i for i, d in enumerate(D) if d["project"] != h]
                pi = L.fit([D[i] for i in tr], cols, l2=.1)
                P = [pi(d) for d in D]
                tau = L.pick_tau([D[i] for i in tr], [L.cc_p(D[i], P[i]) for i in tr], "both")
                C = list(ex.map(work, list(enumerate(P)), chunksize=2))
                crit = {g: sum(L.f1s([C[i][g] for i in tr])[:2]) for g in GAMMAS}
                best = max(crit, key=crit.get)
                for i, d in enumerate(D):
                    if d["project"] == h:
                        R[d["bug"]] = {"fixed threshold": L.conf(d, (L.cc_p(d, P[i]) >= tau) & d["pas"]), "expected F1, g chosen": C[i][best],
                                       **{f"expected F1, g={g:g}": C[i][g] for g in GAMMAS}}
                print(name, h, "tau", tau, "g", best, flush=True)
            ref = np.array([R[d["bug"]]["fixed threshold"] for d in D], float)
            f0, t = L.f1s(ref)[2], []
            rng = np.random.default_rng(0)
            B = rng.integers(0, len(D), (5000, len(D)))
            pf = lambda T: 2 * T[B, 0].sum(1) / (2 * T[B, 0] + T[B, 1] + T[B, 2]).sum(1)
            for m in R[D[0]["bug"]]:
                T = np.array([R[d["bug"]][m] for d in D], float)
                f = L.f1s(T)[2]
                po, pr, re = pool_f1(T)
                lo, hi = np.quantile(pf(T) - pf(ref), [.025, .975])
                t.append(dict(rule=m, pooled=po, P=pr, R=re, per_bug=f.mean(), better=(f > f0).sum(), worse=(f < f0).sum(), p=wilcoxon(f, f0).pvalue if (f != f0).any() else 1.0,
                              pooled_diff=f"[{lo:+.3f}, {hi:+.3f}]"))
                rows.extend(dict(method=name, rule=m, bug=d["bug"], tp=int(a[0]), fp=int(a[1]), fn=int(a[2]), f1=x) for d, a, x in zip(D, T, f))
            say(f"\n## {name}\n\n" + pd.DataFrame(t).round(3).to_markdown(index=False))
    pd.DataFrame(rows).to_csv("results/lfp_dev_ef1.csv", index=False)
    open("results/lfp_dev_ef1.txt", "w").write("\n".join(out) + "\n")


if __name__ == "__main__":
    D = pickle.load(open(L.CACHE / "dev.pkl", "rb"))
    main()
