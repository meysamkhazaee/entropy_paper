"""RQ2, development: LFP against learned combinations of SBFL formulas (MULTRIC / FLUCCS / CombineFL style).

Baseline inputs: the suspiciousness of every line under 30 published formulas, as min-max scaled scores (the usual choice in that
line of work) or as -log rank (LFP's scaling). Learners: pairwise linear ranker with hinge loss (RankSVM, the learner of CombineFL),
the conditional logit of LFP, and a small MLP. "+names" adds LFP's two name features, "LFP features, RankSVM" swaps only the learner.
Not the original tools: FLUCCS also uses code age, churn and complexity, which our data do not have.
Leave-one-project-out on the Defects4J v1.2 dev bugs as in lfp.py. Every setting is reported, none is selected.
usage: lfp_learned.py    -> results/lfp_dev_learned.{txt,csv}
"""
from __future__ import annotations

import pickle
import time
import warnings
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import wilcoxon

import harness as H
import lfp as L

warnings.filterwarnings("ignore")
HERE = Path(__file__).resolve().parent


def formulas(a, b, F, P):
    """a, b: failing / passing tests that cover the line; c, d: those that do not"""
    c, d = F - a, P - b
    q = lambda x, y: np.divide(x, y, out=np.zeros(np.broadcast(x, y).shape), where=np.asarray(y) != 0)
    n = F + P
    w3 = np.where(b <= 2, b, np.where(b <= 10, 2 + .1 * (b - 2), 2.8 + .001 * (b - 10)))
    s = {
        "ochiai": q(a, np.sqrt(F * (a + b))), "dstar2": q(a ** 2, b + c), "op1": np.where(a < F, -1.0, d), "op2": a - b / (P + 1),
        "tarantula": q(a / F, a / F + b / max(P, 1)), "barinel": q(a, a + b), "jaccard": q(a, F + b), "dice": q(2 * a, F + b),
        "sorensen": q(2 * a, 2 * a + c + b), "anderberg": q(a, a + 2 * (c + b)), "kulczynski1": q(a, c + b), "kulczynski2": .5 * (a / F + q(a, a + b)),
        "russell_rao": a / n, "hamann": (a + d - c - b) / n, "simple_matching": (a + d) / n, "sokal": 2 * (a + d) / (2 * (a + d) + c + b),
        "m1": q(a + d, c + b), "m2": q(a, a + d + 2 * (c + b)), "rogers_tanimoto": (a + d) / (a + d + 2 * (c + b)),
        "goodman": q(2 * a - c - b, 2 * a + c + b), "hamming": a + d, "euclid": np.sqrt(a + d), "ochiai2": q(a * d, np.sqrt((a + b) * (c + d) * F * max(P, 1))),
        "wong1": a, "wong2": a - b, "wong3": a - w3, "ample": np.abs(a / F - b / max(P, 1)), "zoltar": q(a, F + b + q(1e4 * c * b, a)),
        "overlap": q(a, np.minimum(np.minimum(a, b), c)), "rogot1": .5 * (q(a, 2 * a + c + b) + q(d, 2 * d + c + b)),
    }
    return s


def lines_of(args):
    path, pl, nm = args
    bug = H.load(Path(path))
    U = bug.uni.shape[0]
    C = bug.cov_line.tocsr()
    nf, np_ = (np.bincount(bug.trace, weights=w.astype(float), minlength=U) for w in (bug.failing, bug.passing))
    ef, ep = C.T @ nf, C.T @ np_
    ef[0] = 0
    ids = np.flatnonzero(ef > 0)
    S = np.column_stack(list(formulas(ef[ids], ep[ids], nf.sum(), np_.sum()).values()))
    assert np.isfinite(S).all(), path
    lo, hi = S.min(0), S.max(0)
    names = np.zeros((C.shape[1], nm.shape[1]), np.float32)
    np.maximum.at(names, pl, nm)
    return dict(ids=ids, mm=((S - lo) / np.where(hi > lo, hi - lo, 1)).astype(np.float32), lr=np.column_stack([L._lr(x) for x in S.T]).astype(np.float32),
                nm=names[ids], C=C[:, ids].astype(np.float32))


def ranksvm(D, reg, steps=400, cap=2000):
    """linear pairwise ranker: hinge loss over (faulty, non-faulty) pairs of a bug, every bug weighs the same"""
    import torch
    torch.set_num_threads(2)
    rng = np.random.default_rng(0)
    D = [d for d in D if d["y"].any() and not d["y"].all()]
    w = np.concatenate([np.full(len(d["X"]), 1 / len(d["X"])) for d in D]) / len(D)
    X = np.concatenate([d["X"] for d in D])
    mu = w @ X
    sd = np.sqrt(w @ (X - mu) ** 2) + 1e-6
    diff, wt = [], []
    for d in D:
        Z, y = (d["X"] - mu) / sd, d["y"]
        neg, pos = np.flatnonzero(~y), np.flatnonzero(y)
        # hard negatives matter at the top: half the sample from the best lines by the mean feature, half at random
        top = neg[np.argsort(-d["X"][neg].mean(1))[:cap // 2]]
        neg = np.union1d(top, rng.choice(neg, min(len(neg), cap // 2), replace=False))
        pos = rng.choice(pos, min(len(pos), 20), replace=False)
        q = (Z[pos][:, None] - Z[neg][None]).reshape(-1, Z.shape[1])
        diff.append(q.astype(np.float32))
        wt.append(np.full(len(q), 1 / len(q) / len(D), np.float32))
    Q, W = torch.tensor(np.concatenate(diff)), torch.tensor(np.concatenate(wt))
    v = torch.zeros(Q.shape[1], requires_grad=True)
    opt = torch.optim.Adam([v], lr=.05)
    for _ in range(steps):
        loss = (W * torch.relu(1 - Q @ v)).sum() + reg * (v ** 2).sum()
        opt.zero_grad()
        loss.backward()
        opt.step()
    v = v.detach().numpy()
    f = lambda d: ((d["X"] - mu) / sd) @ v
    f.mu, f.sd, f.v = mu, sd, v
    return f


def rank_scores(d, s):
    """lines scored by their best point; converted to positive dense ranks so that first_rank treats ties the same way"""
    r = np.zeros(d["line"].max() + 1)
    np.maximum.at(r, d["line"], pd.Series(np.round(s, 9)).rank(method="dense").to_numpy())
    keep = np.unique(d["line"])
    return L.first_rank({**d, "line": keep}, r[keep])


def main():
    t0 = time.time()
    D = pickle.load(open(L.CACHE / "dev.pkl", "rb"))
    N = D[0]["names"]
    inm = [N.index("nm_class"), N.index("nm_meth")]
    with ProcessPoolExecutor(2) as ex:
        B = list(ex.map(lines_of, [(d["path"], d["line"], d["X"][:, inm]) for d in D]))
    print("line features", round(time.time() - t0), "s", flush=True)
    prs = sorted({d["project"] for d in D})

    def lv(key, names):
        out = []
        for d, b in zip(D, B):
            X = np.column_stack([b[key], b["nm"]]) if names else b[key]
            out.append({**d, "X": X, "C": b["C"], "line": b["ids"], "y": np.isin(b["ids"], d["fault_lines"])})
        return out

    def pt(cond):
        c = [i for i, n in enumerate(N) if cond(n)]
        return [{**d, "X": d["X"][:, c]} for d in D]
    data = {"formulas": lv("mm", False), "formulas+names": lv("mm", True), "formulas (log rank)": lv("lr", False), "formulas (log rank)+names": lv("lr", True),
            "LFP features": pt(lambda n: not n.startswith("o_")), "LFP-noname features": pt(lambda n: not n.startswith("nm_")),
            "spectra features": pt(lambda n: not n.startswith(("nm_", "o_")))}
    rows, cc = {d["bug"]: {} for d in D}, {}
    for fm in ("ochiai", "dstar2"):
        for d in D:
            rows[d["bug"]][fm] = d["fl0"][fm]["first"] if d["fl0"] else np.nan
    runs = [(k, "RankSVM", r) for k in data for r in (.001, .01, .1)] + [(k, "logit", l2) for k in data if "formulas" in k for l2 in (.01, .1)] \
        + [(k, "logit", .1) for k in data if "formulas" not in k] + [(k, "MLP", .1) for k in data if "formulas" in k]
    for k, m, reg in runs:
        lab, T, conf = f"{k}, {m} {reg:g}", data[k], []
        cols = list(range(T[0]["X"].shape[1]))
        for h in prs:
            tr, te = [d for d in T if d["project"] != h], [d for d in T if d["project"] == h]
            if m == "RankSVM":
                f = ranksvm(tr, reg)
                for d in te:
                    rows[d["bug"]][lab] = rank_scores(d, f(d))
                continue
            pi = L.fit(tr, cols, l2=reg, hidden=16 if m == "MLP" else 0)
            tau = L.pick_tau(tr, [L.cc_p(d, pi(d)) for d in tr], "both")
            for d in te:
                q = pi(d)
                rows[d["bug"]][lab] = L.first_rank(d, q)
                conf.append(L.conf(d, (L.cc_p(d, q) >= tau) & d["pas"]))
        if conf:
            cc[lab] = L.f1s(conf)[:2]
        x = np.array([rows[d["bug"]][lab] for d in D])
        print(f"{lab:45} MFR {np.nanmean(x):6.1f} median {np.nanmedian(x):5.1f} {time.time() - t0:.0f} s", flush=True)
    R = pd.DataFrame(rows).T
    R.to_csv(HERE / "results" / "lfp_dev_learned.csv", index_label="bug")
    ref = {"LFP": "LFP features, logit 0.1", "noname": "LFP-noname features, logit 0.1", "spectra": "spectra features, logit 0.1"}
    out = []
    for m in R.columns:
        x = R[m]
        r = dict(method=m, n=x.notna().sum(), MFR=x.mean(), median=x.median(), gmean=np.exp(np.log(x).mean()), **{f"Top{k}": int((x <= k).sum()) for k in (1, 3, 5, 10)})
        for s, c in ref.items():
            a = R[c]
            r[f"{s} +/-"] = f"{(a < x).sum()}/{(a > x).sum()}"
            r[f"p {s}"] = wilcoxon(np.log(a), np.log(x)).pvalue if (a != x).any() else 1.0
        r["CC F1 pooled"], r["CC F1 per bug"] = cc.get(m, (np.nan, np.nan))
        out.append(r)
    txt = pd.DataFrame(out).round(4).to_markdown(index=False)
    (HERE / "results" / "lfp_dev_learned.txt").write_text("RQ2 on dev, leave-one-project-out. +/-: bugs where LFP (or its variant) ranks the fault better / worse than the row. "
                                                          "p: Wilcoxon on log rank, uncorrected.\n\n" + txt + "\n")
    print(txt)


if __name__ == "__main__":
    main()
