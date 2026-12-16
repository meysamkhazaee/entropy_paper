"""LFP: learned fault posterior (development, step 3). Developed on the Defects4J v1.2 dev split only.

FPCC sets pi(e) ~ rank_dstar(e)^-gamma. LFP learns pi from other bugs with a conditional logit:
  pi(e | bug) = softmax_e( w . x(e) ), maximising log sum_{e in fault} pi(e) over training bugs.
x(e) uses only coverage, outcomes and names of the target bug (never its fault or CC labels). Then
  CC:  p(t) = sum_e pi(e) cov(t, e), CC iff p(t) >= tau;     FL:  a line's score = sum of pi over its points.

Here: leave-one-project-out cross-validation on dev (weights AND tau come from the other projects).
usage: lfp.py feats | lfp.py cv
"""
from __future__ import annotations

import pickle
import re
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd
import scipy.sparse as sp
from scipy.stats import rankdata, wilcoxon

import final as FN
import harness as H
from lfp_order import NAMES, order_features

CACHE = H.EP / "work" / "method" / "lfp"
EPS = 1e-12


def _toks(s):
    return {t.lower() for t in re.findall(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+", s)} - {"test", "tests", "org", "com", "java"}


def _jac(a, b):
    return len(a & b) / len(a | b) if a and b else 0.0


def _h(p):
    p = np.clip(p, EPS, 1 - EPS)
    return -(p * np.log2(p) + (1 - p) * np.log2(1 - p))


def _lr(s):
    """- log tie-averaged rank (descending score)"""
    return -np.log(rankdata(-s, method="average"))


def _ig(ef, ep, F, P):
    """information gain of 'covered' about the outcome, signed by the direction of the association"""
    N, n1 = F + P, ef + ep
    n0 = N - n1
    cond = n1 / N * _h(ef / np.maximum(n1, EPS)) + n0 / N * _h((F - ef) / np.maximum(n0, EPS))
    return (_h(np.array(F / N)) - cond) * np.sign(ef / F - ep / max(P, 1))


def _group(C, g, nf, np_, F, P):
    """spectra of a coarser element: a group is covered when any of its points is"""
    G = sp.csr_matrix((np.ones(len(g)), (np.arange(len(g)), g)), shape=(len(g), g.max() + 1))
    M = (C @ G).tocsr()
    M.data[:] = 1.0
    return M.T @ nf, M.T @ np_


def features(bug: H.Bug):
    U = bug.uni.shape[0]
    nf = np.bincount(bug.trace, weights=bug.failing.astype(float), minlength=U)
    npa = np.bincount(bug.trace, weights=bug.passing.astype(float), minlength=U)
    F, P = nf.sum(), npa.sum()
    ef_all = bug.cov_pt.T @ nf
    ids = np.flatnonzero(ef_all > 0)
    ids = ids[ids > 0]
    C = bug.cov_pt[:, ids].tocsr()
    ef, ep = C.T @ nf, C.T @ npa
    fn = np.unique(bug.raw["pt_function"][ids], return_inverse=True)
    fi = np.unique(bug.raw["pt_file"][ids], return_inverse=True)
    x = {}
    d = H.scores("dstar2", ef, ep, F, P)
    ig = _ig(ef, ep, F, P)
    x["dstar"], x["ochiai"], x["ig"] = _lr(d), _lr(H.scores("ochiai", ef, ep, F, P)), _lr(ig)
    x["op2"] = _lr(H.scores("op2", ef, ep, F, P))
    x["ig_val"] = ig
    x["ef_rate"], x["core"] = ef / F, (ef >= F).astype(float)
    x["lep"], x["ep_rate"] = np.log1p(ep), ep / max(P, 1)
    for nm, g in (("m", fn[1]), ("f", fi[1])):
        gf, gp = _group(C, g, nf, npa, F, P)
        so = H.scores("ochiai", gf, gp, F, P)
        x[nm + "_och"], x[nm + "_ig"] = _lr(so)[g], _lr(_ig(gf, gp, F, P))[g]
        best = np.full(g.max() + 1, -np.inf)
        np.maximum.at(best, g, x["ochiai"])
        x[nm + "_best"] = _lr(best)[g]
        x[nm + "_size"] = np.log(np.bincount(g))[g]
    # execution counts: failing vs passing runs that reach the point
    L = bug.uni[:, ids].tocsr().copy()
    L.data = np.log1p(L.data)
    mf, mp = (L.T @ nf) / np.maximum(ef, 1), np.where(ep > 0, (L.T @ npa) / np.maximum(ep, 1), 0)
    x["cnt_diff"], x["cnt_fail"] = np.where(ep > 0, mf - mp, 0), mf
    # names of the failing tests vs class / method of the point
    tn = [str(t) for t in bug.raw["test_name"][bug.failing]]
    tcl = set().union(*[_toks(t.split("::")[0].split(".")[-1]) for t in tn])
    tme = set().union(*[_toks(t.split("::")[-1]) for t in tn])
    files = [_toks(str(f).split("/")[-1].rsplit(".", 1)[0]) for f in bug.raw["files"]]
    x["nm_class"] = np.array([_jac(tcl, f) for f in files])[bug.raw["pt_file"][ids]]
    me = [_toks(str(f).split("#")[-1].split("(")[0]) for f in fn[0]]
    x["nm_meth"] = np.array([len(tme & m) / len(m) if m else 0 for m in me])[fn[1]]
    x["init"] = np.array(["<init>" in str(f) or "<clinit>" in str(f) for f in fn[0]], float)[fn[1]]
    O = order_features(bug, ids)
    for i, nm in enumerate(NAMES):
        x["o_" + nm] = O[:, i]
    x["o_sur_rank"] = _lr(O[:, NAMES.index("sur_max")])
    return ids, np.column_stack(list(x.values())).astype(np.float32), list(x)


def one(p):
    bug = H.load(p)
    if not bug.cc_eligible:
        return None
    ids, X, names = features(bug)
    C = bug.cov_pt[:, ids].tocsr().astype(np.float32)
    cand = np.asarray(bug.cov_line.sum(axis=0)).ravel() > 0
    cand[0] = False
    flt = bug.fault_lines
    pf = FN.predictor(bug, cfg=FN.cfg_of("FPCC-F1"))
    return dict(bug=bug.key, project=bug.project, X=X, names=names, C=C, y=np.isin(ids, bug.fault_points),
                trace=bug.trace, pas=bug.passing, cc=bug.cc == 1, line=bug.pt_line[ids], n_lines=int(cand.sum()),
                fault_lines=flt[cand[flt]], fpcc=np.asarray(pf[0]).astype(bool), fpcc_p=np.asarray(pf[1]),
                fl0=H.fl(bug), path=str(p))


def build(which="dev", paths=None):
    CACHE.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(3) as ex:
        D = [r for r in ex.map(one, paths or FN.paths(which)) if r]
    pickle.dump(D, open(CACHE / f"{which}.pkl", "wb"), protocol=4)
    print(which, len(D), "bugs; fault covered by a failing test in", sum(d["y"].any() for d in D))


# ------------------------------------------------------------------ model

def fit(D, cols, l2=1e-2, hidden=0, steps=400, seed=0):
    import torch
    torch.set_num_threads(2)
    torch.manual_seed(seed)
    D = [d for d in D if d["y"].any()]
    X = np.concatenate([d["X"][:, cols] for d in D])
    # every bug weighs the same in the standardisation
    w = np.concatenate([np.full(len(d["X"]), 1 / len(d["X"])) for d in D]) / len(D)
    mu = w @ X
    sd = np.sqrt(w @ (X - mu) ** 2) + 1e-6
    Z = torch.tensor((X - mu) / sd, dtype=torch.float32)
    g = torch.tensor(np.repeat(np.arange(len(D)), [len(d["X"]) for d in D]))
    y = torch.tensor(np.concatenate([d["y"] for d in D]))
    k = len(cols)
    net = torch.nn.Linear(k, 1, bias=False) if not hidden else torch.nn.Sequential(
        torch.nn.Linear(k, hidden), torch.nn.Tanh(), torch.nn.Linear(hidden, 1, bias=False))
    if not hidden:
        torch.nn.init.zeros_(net.weight)
    opt = torch.optim.Adam(net.parameters(), lr=0.05 if not hidden else 0.01)

    def lse(s, gi):
        m = torch.full((len(D),), -1e30).scatter_reduce(0, gi, s, "amax")
        return m + torch.log(torch.zeros(len(D)).index_add(0, gi, torch.exp(s - m[gi])) + 1e-30)
    for _ in range(steps):
        s = net(Z).squeeze(1)
        loss = -(lse(s[y], g[y]) - lse(s, g)).mean() + l2 * sum((p ** 2).sum() for p in net.parameters())
        opt.zero_grad()
        loss.backward()
        opt.step()

    def pi(d):
        with torch.no_grad():
            s = net(torch.tensor((d["X"][:, cols] - mu) / sd, dtype=torch.float32)).squeeze(1).double().numpy()
        s = np.exp(s - s.max())
        return s / s.sum()
    pi.net, pi.mu, pi.sd = net, mu, sd
    return pi


def cc_p(d, pi):
    return np.clip(d["C"] @ pi, 0, 1)[d["trace"]] * d["pas"]


def conf(d, pred):
    q, y = pred[d["pas"]], d["cc"][d["pas"]]
    return int((q & y).sum()), int((q & ~y).sum()), int((~q & y).sum())


def f1s(T):
    T = np.array(T, float)
    tp, fp, fn = T.sum(0)
    per = np.where(T.sum(1) == 0, 1.0, 2 * T[:, 0] / np.maximum(2 * T[:, 0] + T[:, 1] + T[:, 2], 1))
    return 2 * tp / (2 * tp + fp + fn), per.mean(), per


def first_rank(d, pi):
    """tie-averaged rank of the first faulty line, lines scored by summed posterior; unscored lines tie at 0"""
    if d["fault_lines"].size == 0:
        return np.nan
    s = np.bincount(d["line"], weights=pi, minlength=max(d["line"].max(), d["fault_lines"].max()) + 1)
    pos = np.sort(s[s > 0])
    best = s[d["fault_lines"]].max()
    if best <= 0:
        return len(pos) + (d["n_lines"] - len(pos) + 1) / 2
    gt, ge = (pos > best * (1 + 1e-9)).sum(), (pos >= best * (1 - 1e-9)).sum()
    return gt + (ge - gt + 1) / 2


TAUS = np.round(np.arange(0.05, 0.96, 0.05), 2)


def pick_tau(D, P, key):
    best = [f1s([conf(d, (p >= t) & d["pas"]) for d, p in zip(D, P)]) for t in TAUS]
    v = [b[0] if key == "pooled" else b[1] if key == "perbug" else b[0] + b[1] for b in best]
    return TAUS[int(np.argmax(v))]


def cv(D, cols, key="both", **kw):
    """leave-one-project-out: the held-out project never influences its weights or tau"""
    out = {}
    for pr in sorted({d["project"] for d in D}):
        tr, te = [d for d in D if d["project"] != pr], [d for d in D if d["project"] == pr]
        pi = fit(tr, cols, **kw)
        tau = pick_tau(tr, [cc_p(d, pi(d)) for d in tr], key)
        for d in te:
            q = pi(d)
            out[d["bug"]] = dict(project=pr, tau=tau, conf=conf(d, (cc_p(d, q) >= tau) & d["pas"]), rank=first_rank(d, q),
                                 nll=-np.log(q[d["y"]].sum() + 1e-300) if d["y"].any() else np.nan)
    return out


def report(name, D, res):
    po, pb, per = f1s([res[d["bug"]]["conf"] for d in D])
    r = np.array([res[d["bug"]]["rank"] for d in D])
    ok = np.isfinite(r)
    r = r[ok]
    print(f"{name:26} F1 pooled {po:.3f}  per-bug {pb:.3f} | MFR {r.mean():7.1f} median {np.median(r):6.1f} "
          f"Top1/3/5/10 {(r <= 1).sum()}/{(r <= 3).sum()}/{(r <= 5).sum()}/{(r <= 10).sum()} (n={ok.sum()})"
          + (f" nll {np.nanmean([v.get('nll', np.nan) for v in res.values()]):.2f}" if "nll" in next(iter(res.values())) else ""), flush=True)
    return per, r


def main():
    if sys.argv[1] == "feats":
        return build(sys.argv[2] if len(sys.argv) > 2 else "dev")
    D = pickle.load(open(CACHE / "dev.pkl", "rb"))
    names = D[0]["names"]
    allc = list(range(len(names)))
    ix = lambda *n: [names.index(i) for i in n]
    base = {}
    for fm in ("ochiai", "dstar2"):
        base[fm] = report(f"FPCC-F1 (dev-tuned) / {fm}", D, {d["bug"]: dict(conf=conf(d, d["fpcc"]), rank=d["fl0"][fm]["first"] if d["fl0"] else np.nan) for d in D})
    sets = {"dstar+core": ix("dstar", "core"), "line spectra": ix("dstar", "ochiai", "ig", "op2", "ig_val", "ef_rate", "core", "lep", "ep_rate"),
            "all - names": [i for i in allc if not names[i].startswith("nm_")], "all": allc}
    for n, c in sets.items():
        for l2 in (1e-3, 1e-2, 1e-1):
            res = cv(D, c, l2=l2)
            per, r = report(f"LFP {n} l2={l2}", D, res)
        a, b = per, base["ochiai"][0]
        print(f"   CC vs FPCC: better {(a > b).sum()} worse {(a < b).sum()};  rank vs ochiai: better {(r < base['ochiai'][1]).sum()} worse {(r > base['ochiai'][1]).sum()} p={wilcoxon(r, base['ochiai'][1]).pvalue:.3g}")
    pi = fit(D, allc, l2=1e-2)
    w = pi.net.weight.detach().numpy().ravel()
    print("weights (all, standardised):", " ".join(f"{names[i]}={w[i]:+.2f}" for i in np.argsort(-abs(w))))


if __name__ == "__main__":
    main()
