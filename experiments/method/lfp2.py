"""LFP-2, development: one fault posterior trained to explain both the fault AND the CC labels of past bugs.

LFP fits pi(e | bug) = softmax(w . x(e)) to the fault only, so the CC probability p(t) = sum_e pi(e) cov(t, e) is not calibrated:
too high on bugs without CC tests, too low on huge bugs where nearly every passing test is CC (WORKLOG 3.14). LFP-2 adds
    lam * mean over bugs of the weighted binary cross-entropy of the CC labels of passing tests under p(t)
to the training loss. The model, the features and the decision rule (p(t) >= tau; FL by summed posterior) are unchanged; lam = 0 is LFP.
Development data: Defects4J v1.2 dev + the fresh set (its results are known, so it is development data from now on), leave-one-project-out.
usage: lfp2.py cv VARIANT[,VARIANT] [LAMS]   -> results/lfp2_cv_<variants>.{txt,csv}
"""
from __future__ import annotations

import pickle
import sys
import warnings
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context

import numpy as np
import pandas as pd
import scipy.sparse as sp
from scipy.stats import wilcoxon

import lfp as L

warnings.filterwarnings("ignore")
LAMS = tuple(float(x) for x in (sys.argv[3].split(",") if len(sys.argv) > 3 else ("0", "0.3", "1", "3")))
D: list = []


def passing_traces(d, cap, rng):
    """unique traces run by passing tests: rows of C, number of passing tests, CC label; at most cap rows (sampled, weights kept)"""
    u, n = np.unique(d["trace"][d["pas"]], return_counts=True)
    lab = np.zeros(d["C"].shape[0], bool)
    lab[d["trace"][d["pas"] & d["cc"]]] = True
    if len(u) > cap:
        k = rng.choice(len(u), cap, replace=False, p=n / n.sum())     # sampled by size, then equal weights: unbiased for the bug's mean
        u, n = u[k], np.ones(cap)
    return d["C"][u], n / n.sum(), lab[u]


def fit2(T, cols, l2=.1, lam=1.0, steps=400, cap=150, seed=0):
    import torch
    torch.set_num_threads(2)
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    T = [d for d in T if d["y"].any()]
    X = np.concatenate([d["X"][:, cols] for d in T])
    w = np.concatenate([np.full(len(d["X"]), 1 / len(d["X"])) for d in T]) / len(T)
    mu = w @ X
    sd = np.sqrt(w @ (X - mu) ** 2) + 1e-6
    Z = torch.tensor((X - mu) / sd, dtype=torch.float32)
    sizes = [len(d["X"]) for d in T]
    g = torch.tensor(np.repeat(np.arange(len(T)), sizes))
    y = torch.tensor(np.concatenate([d["y"] for d in T]))
    net = torch.nn.Linear(len(cols), 1, bias=False)
    torch.nn.init.zeros_(net.weight)
    if lam:
        rows = [passing_traces(d, cap, rng) for d in T]
        keep = [i for i, r in enumerate(rows) if r[0].shape[0]]
        off = np.r_[0, np.cumsum(sizes)]
        B = sp.block_diag([rows[i][0] for i in keep], format="coo")
        B = sp.coo_matrix((B.data, (B.row, B.col + 0)), shape=(B.shape[0], B.shape[1]))
        # block_diag only spans the kept bugs: shift the columns to the global point index
        colmap = np.concatenate([np.arange(off[i], off[i + 1]) for i in keep])
        M = torch.sparse_coo_tensor(np.vstack([B.row, colmap[B.col]]), torch.tensor(B.data, dtype=torch.float32), (B.shape[0], off[-1])).coalesce()
        wt = torch.tensor(np.concatenate([rows[i][1] for i in keep]) / len(keep), dtype=torch.float32)
        lb = torch.tensor(np.concatenate([rows[i][2] for i in keep]), dtype=torch.float32)
    opt = torch.optim.Adam(net.parameters(), lr=.05)

    def lse(s, gi):
        m = torch.full((len(T),), -1e30).scatter_reduce(0, gi, s, "amax")
        return m + torch.log(torch.zeros(len(T)).index_add(0, gi, torch.exp(s - m[gi])) + 1e-30)
    for _ in range(steps):
        s = net(Z).squeeze(1)
        z = lse(s, g)
        loss = -(lse(s[y], g[y]) - z).mean() + l2 * (net.weight ** 2).sum()
        if lam:
            pi = torch.exp(s - z[g])
            p = torch.sparse.mm(M, pi[:, None]).squeeze(1).clamp(1e-6, 1 - 1e-6)
            loss = loss - lam * (wt * (lb * torch.log(p) + (1 - lb) * torch.log1p(-p))).sum()
        opt.zero_grad()
        loss.backward()
        opt.step()

    def post(d):
        with torch.no_grad():
            v = net(torch.tensor((d["X"][:, cols] - mu) / sd, dtype=torch.float32)).squeeze(1).double().numpy()
        v = np.exp(v - v.max())
        return v / v.sum()
    post.net, post.mu, post.sd = net, mu, sd
    return post


def fold(job):
    v, lam, h = job
    f = L.CACHE / "lfp2_folds" / f"{v}_{lam}_{h}.pkl"      # resumable after an interruption
    if f.exists():
        return pickle.load(open(f, "rb"))
    out = _fold(v, lam, h)
    f.parent.mkdir(exist_ok=True)
    pickle.dump(out, open(f, "wb"))
    return out


def _fold(v, lam, h):
    cols = SETS[v]
    tr, te = [d for d in D if d["project"] != h], [d for d in D if d["project"] == h]
    pi = fit2(tr, cols, lam=lam)
    tau = L.pick_tau(tr, [L.cc_p(d, pi(d)) for d in tr], "both")
    out = []
    for d in te:
        q = pi(d)
        out.append(dict(variant=v, lam=lam, bug=d["bug"], project=h, tau=tau, rank=L.first_rank(d, q), conf=L.conf(d, (L.cc_p(d, q) >= tau) & d["pas"]),
                        n_cc=int((d["cc"] & d["pas"]).sum())))
    print(v, lam, h, "tau", tau, flush=True)
    return out


def cv():
    global D, SETS
    D = pickle.load(open(L.CACHE / "dev.pkl", "rb")) + pickle.load(open(L.CACHE / "fresh.pkl", "rb"))
    N = D[0]["names"]
    SETS = {"LFP": [i for i, n in enumerate(N) if not n.startswith("o_")], "LFP-noname": [i for i, n in enumerate(N) if not n.startswith("nm_")]}
    prs = sorted({d["project"] for d in D})
    jobs = [(v, lam, h) for v in sys.argv[2].split(",") for lam in LAMS for h in prs]
    R = pd.DataFrame([r for j in jobs for r in fold(j)])
    R[["tp", "fp", "fn"]] = pd.DataFrame(R.pop("conf").tolist(), index=R.index)
    R["f1"] = np.where(R.tp + R.fp + R.fn == 0, 1.0, 2 * R.tp / np.maximum(2 * R.tp + R.fp + R.fn, 1))
    tag = sys.argv[2].replace(",", "_")
    R.to_csv(f"results/lfp2_cv_{tag}.csv", index=False)
    rows = []
    for (v, lam), g in R.groupby(["variant", "lam"]):
        base = R[(R.variant == v) & (R.lam == 0)].set_index("bug")
        g = g.set_index("bug")
        r = dict(variant=v, lam=lam, bugs=len(g), F1_perbug=g.f1.mean(), F1_pooled=2 * g.tp.sum() / (2 * g.tp + g.fp + g.fn).sum(),
                 F1_noCC=g.f1[g.n_cc == 0].mean(), F1_big=g.f1[g.n_cc > 100].mean(), MFR=g["rank"].mean(), median=g["rank"].median(),
                 Top5=int((g["rank"] <= 5).sum()), Top10=int((g["rank"] <= 10).sum()))
        if lam:
            u = g.f1 - base.f1
            r["F1 vs lam 0 +/- (p)"] = f"{(u > 0).sum()}/{(u < 0).sum()} ({wilcoxon(u).pvalue:.3g})"
            x = (np.log(g["rank"]) - np.log(base["rank"])).dropna()
            r["rank vs lam 0 +/- (p)"] = f"{(x < 0).sum()}/{(x > 0).sum()} ({wilcoxon(x).pvalue:.3g})"
        rows.append(r)
    txt = (f"LFP-2 development: {len(D)} bugs (v1.2 dev + fresh), leave-one-project-out over {len(prs)} projects; tau from the training projects. "
           "F1_noCC: bugs without CC tests; F1_big: bugs with > 100 CC tests. p: Wilcoxon, uncorrected.\n\n" + pd.DataFrame(rows).round(3).to_markdown(index=False))
    open(f"results/lfp2_cv_{tag}.txt", "w").write(txt + "\n")
    print(txt)


if __name__ == "__main__":
    cv()
