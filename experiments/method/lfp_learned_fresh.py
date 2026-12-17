"""RQ2, confirmation: learned combinations of SBFL formulas, frozen on dev, run once on the fresh set (preregistration_fresh.md, addendum 4).

usage: lfp_learned_fresh.py freeze         train on all dev bugs -> lfp_learned_frozen.json
       lfp_learned_fresh.py run {dev|fresh}    -> results/lfp_{which}_learned_frozen/   (dev is in-sample: a check of the code only)
"""
from __future__ import annotations

import json
import pickle
import sys
import warnings
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import wilcoxon

import evaluate as E
import lfp as L
import lfp_learned as LL
from lfp_eval import FZ, posterior

warnings.filterwarnings("ignore")
HERE = Path(__file__).resolve().parent
FILE = HERE / "lfp_learned_frozen.json"
NM = ["nm_class", "nm_meth"]
# name: (input, learner, regularisation). Regularisation: the best dev MFR of its family; for log-rank logits both values, because
# 0.01 is better in fault localization and 0.1 in CC detection.
MODELS = {
    "F+names logit .01": ("lr", True, "logit", .01), "F+names logit .1": ("lr", True, "logit", .1),
    "F+names RankSVM": ("lr", True, "RankSVM", .01), "F+names MLP": ("lr", True, "MLP", .1),
    "F logit .01": ("lr", False, "logit", .01), "F logit .1": ("lr", False, "logit", .1),
    "F RankSVM": ("lr", False, "RankSVM", .01), "F MLP": ("lr", False, "MLP", .1),
    "Fmm+names logit": ("mm", True, "logit", .1), "Fmm logit": ("mm", False, "logit", .1),
    "Fmm+names RankSVM": ("mm", True, "RankSVM", .1), "Fmm RankSVM": ("mm", False, "RankSVM", .1),
    "spectra logit": ("pt", False, "logit", .1),
}


def view(d, b, key, names):
    if key == "pt":
        return {**d, "X": d["X"][:, [i for i, n in enumerate(d["names"]) if not n.startswith(("nm_", "o_"))]]}
    return {**d, "X": np.column_stack([b[key], b["nm"]]) if names else b[key], "C": b["C"], "line": b["ids"], "y": np.isin(b["ids"], d["fault_lines"])}


def lines(d):
    return LL.lines_of((d["path"], d["line"], d["X"][:, [d["names"].index(n) for n in NM]]))


def score(m, X):
    z = (X - np.array(m["mean"])) / np.array(m["sd"])
    if m["learner"] == "MLP":
        z = np.tanh(z @ np.array(m["W1"]).T + np.array(m["b1"]))
    return z @ np.array(m["w"])


def freeze():
    D = pickle.load(open(L.CACHE / "dev.pkl", "rb"))
    with ProcessPoolExecutor(2) as ex:
        B = list(ex.map(lines, D))
    out = {}
    for n, (key, names, learner, reg) in MODELS.items():
        T = [view(d, b, key, names) for d, b in zip(D, B)]
        m = dict(input=key, names=names, learner=learner, reg=reg)
        if learner == "RankSVM":
            f = LL.ranksvm(T, reg)
            m.update(mean=f.mu.tolist(), sd=f.sd.tolist(), w=f.v.tolist())
        else:
            pi = L.fit(T, list(range(T[0]["X"].shape[1])), l2=reg, hidden=16 if learner == "MLP" else 0)
            p = [q.detach().numpy() for q in pi.net.parameters()]
            m.update(mean=pi.mu.tolist(), sd=pi.sd.tolist(), w=p[-1].ravel().tolist())
            if learner == "MLP":
                m.update(W1=p[0].tolist(), b1=p[1].tolist())
            m["tau"] = float(L.pick_tau(T, [L.cc_p(d, pi(d)) for d in T], "both"))
            # the stored numbers must give the trained model back
            s = score(m, T[0]["X"])
            s = np.exp(s - s.max())
            assert np.abs(s / s.sum() - pi(T[0])).max() < 1e-4, n
        out[n] = m
        print(n, m.get("tau"), flush=True)
    FILE.write_text(json.dumps({"trained_on": f"Defects4J v1.2 dev, {len(D)} bugs", "models": out}) + "\n")


def bug_rows(d):
    b, out = lines(d), []

    def add(n, v, pi, tau):
        c = L.conf(d, (L.cc_p(v, pi) >= tau) & d["pas"])
        out.append(dict(bug=d["bug"], project=d["project"], method=n, rank=L.first_rank(v, pi), tp=c[0], fp=c[1], fn=c[2], f1=float(L.f1s([c])[2][0])))
    for n in ("LFP", "LFP-noname"):
        add(n, d, posterior(d, FZ[n]), FZ[n]["tau"])
    for n, m in json.loads(FILE.read_text())["models"].items():
        v = view(d, b, m["input"], m["names"])
        s = score(m, v["X"])
        if m["learner"] == "RankSVM":
            out.append(dict(bug=d["bug"], project=d["project"], method=n, rank=LL.rank_scores(v, s)))
        else:
            s = np.exp(s - s.max())
            add(n, v, s / s.sum(), m["tau"])
    return out


def boot(x, seed=0):
    """95% bootstrap interval of the geometric mean of the rank ratio"""
    x = np.asarray(x)
    r = np.random.default_rng(seed)
    q = np.exp(np.quantile(x[r.integers(0, len(x), (10000, len(x)))].mean(1), [.025, .975]))
    return f"{np.exp(x.mean()):.3f} [{q[0]:.3f}, {q[1]:.3f}]"


def run(which):
    D = pickle.load(open(L.CACHE / f"{which}.pkl", "rb"))
    with ProcessPoolExecutor(2) as ex:
        df = pd.DataFrame([r for q in ex.map(bug_rows, D) for r in q])
    out = HERE / "results" / f"lfp_{which}_learned_frozen"
    out.mkdir(parents=True, exist_ok=True)
    df.to_csv(out / "perbug.csv.gz", index=False)
    F, R = df.pivot(index="bug", columns="method", values="f1"), df.pivot(index="bug", columns="method", values="rank")
    old = HERE / "results" / f"lfp_{which}" / "perbug.csv.gz"
    ref = None
    if old.exists():
        a = pd.read_csv(old)
        A, S = a[a.kind == "cc"].pivot(index="bug", columns="method", values="f1"), a[a.kind == "fl"].pivot(index="bug", columns="method", values="rank")
        for n in ("LFP", "LFP-noname"):
            print("reproduces the first run:", n, np.nanmax(np.abs(A[n] - F[n])), np.nanmax(np.abs(S[n] - R[n])))
        F["FPCC-F1"], R["ochiai"], R["dstar2"] = A["FPCC-F1"], S["ochiai"], S["dstar2"]
        s = pd.read_csv(HERE / "results" / f"lfp_{which}_sota" / "perbug.csv.gz")
        F["tricoco"] = s[(s.kind == "cc") & (s.method == "tricoco")].set_index("bug").f1
        ref = True
    ok = R.dropna()
    t = []
    for n in dict.fromkeys([*df.method, *[c for c in (*R, *F) if c not in set(df.method)]]):
        g = df[(df.method == n) & df.tp.notna()]
        r = dict(method=n)
        if n in R:
            x = ok[n]
            r.update(MFR=x.mean(), median=x.median(), **{f"Top{k}": int((x <= k).sum()) for k in (1, 3, 5, 10)})
            if n != "LFP":
                r.update({"LFP better/worse": f"{(ok.LFP < x).sum()}/{(ok.LFP > x).sum()}", "rank ratio LFP/row": boot(np.log(ok.LFP) - np.log(x))})
        if n in F:
            r["CC F1 per bug"] = F[n].mean()
            if len(g):
                r["CC F1 pooled"] = 2 * g.tp.sum() / (2 * g.tp + g.fp + g.fn).sum()
        t.append(r)
    txt = [f"# Learned combinations of SBFL formulas, frozen on dev, on {which}{' (in-sample)' if which == 'dev' else ''}", "",
           f"{len(F)} bugs, {len(ok)} with a rankable fault. F: 30 formulas as -log rank; Fmm: min-max scaled; +names: with LFP's two name features.", "",
           pd.DataFrame(t).round(3).to_markdown(index=False), ""]
    if ref:
        H = [("FL", "LFP", "F+names logit .01"), ("FL", "LFP", "F+names RankSVM"), ("FL", "LFP", "F+names MLP"), ("FL", "LFP-noname", "F logit .01"), ("FL", "spectra logit", "F logit .01"),
             ("CC", "F+names logit .1", "tricoco"), ("CC", "F+names logit .1", "FPCC-F1"), ("CC", "F logit .1", "tricoco"), ("CC", "F logit .1", "FPCC-F1"),
             ("CC", "LFP", "F+names logit .1"), ("CC", "LFP-noname", "F logit .1")]
        q = []
        for k, a, b in H:
            x = (np.log(R[[a, b]]) * -1 if k == "FL" else F[[a, b]]).dropna()
            u = x[a] - x[b]
            q.append(dict(metric="rank" if k == "FL" else "per-bug F1", a=a, b=b, n=len(x), mean_a=(R if k == "FL" else F).loc[x.index, a].mean(), mean_b=(R if k == "FL" else F).loc[x.index, b].mean(),
                          better=(u > 1e-12).sum(), worse=(u < -1e-12).sum(), p=wilcoxon(u).pvalue, ratio=boot(-u) if k == "FL" else ""))
        q = pd.DataFrame(q)
        q["p_holm"] = E.holm(q.p.tolist())
        txt += ["## Secondary hypotheses (addendum 4; Wilcoxon, log rank for FL, Holm over the eleven)", "", q.round(4).to_markdown(index=False), ""]
    (out / "summary.md").write_text("\n".join(txt))
    print("\n".join(txt))


if __name__ == "__main__":
    freeze() if sys.argv[1] == "freeze" else run(sys.argv[2])
