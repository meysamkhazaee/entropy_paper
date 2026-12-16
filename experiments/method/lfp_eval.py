"""Frozen evaluation of LFP against every compared method (paper/preregistration_fresh.md, addendum 3).

usage: lfp_eval.py feats {dev|fresh}      build the per-bug inputs (no method output is printed)
       lfp_eval.py run {dev|fresh} [--sota]   --sota: also TriCoCo / EVANS, on bugs where both are cached
"""
from __future__ import annotations

import json
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import wilcoxon

import baselines as B
import evaluate as E
import harness as H
import lfp as L
from sota_run import dst

HERE = Path(__file__).resolve().parent
FROZEN = json.loads((HERE / "lfp_frozen.json").read_text())
FZ, TH = FROZEN["models"], FROZEN["sota_tau"]
FRESH = H.EP / "work" / "method" / "features_fresh"
BASE = ["all_pass", "tech1", "tech2", "cov_sim"]


def posterior(d, m):
    X = d["X"][:, [d["names"].index(f) for f in m["features"]]]
    s = ((X - np.array(m["mean"])) / np.array(m["sd"])) @ np.array(m["w"])
    s = np.exp(s - s.max())
    return s / s.sum()


def main():
    cmd, which = sys.argv[1:3]
    if cmd == "feats":
        return L.build(which, sorted(FRESH.glob("defects4j/*/*.npz")) if which == "fresh" else None)
    D = pickle.load(open(L.CACHE / f"{which}.pkl", "rb"))
    sota = "--sota" in sys.argv
    rows = []
    for d in D:
        p = Path(d["path"])
        if sota and not dst(p).exists():
            continue
        pas, bug = d["pas"], H.load(p)
        pred, rank = {}, {}
        for n, m in FZ.items():
            pi = posterior(d, m)
            pred[n] = (L.cc_p(d, pi) >= m["tau"]) & pas
            rank[n] = L.first_rank(d, pi)
        pred["FPCC-F1"] = d["fpcc"]
        for n in BASE:
            q = B.BASELINES[n](bug)
            pred[n] = np.asarray(q[0] if isinstance(q, tuple) else q).astype(bool) & pas
        if sota:
            z = np.load(dst(p))
            for n in ("tricoco", "evans"):
                pred[n] = z[n + "_pred"].astype(bool) & pas
                pred[n + "-dev"] = (z[n + "_prob"] > TH[n]) & pas
        for fm in ("ochiai", "dstar2"):
            rank[fm] = d["fl0"][fm]["first"] if d["fl0"] else np.nan
        y = d["cc"][pas]
        for n, q in pred.items():
            tp, fp, fn = L.conf(d, q)
            rows.append(dict(bug=d["bug"], project=d["project"], method=n, kind="cc", n_cc=int(y.sum()), tp=tp, fp=fp, fn=fn,
                             f1=1.0 if tp + fp + fn == 0 else 2 * tp / (2 * tp + fp + fn)))
        rows += [dict(bug=d["bug"], project=d["project"], method=n, kind="fl", rank=r) for n, r in rank.items()]
    df = pd.DataFrame(rows)
    out = HERE / "results" / f"lfp_{which}{'_sota' if sota else ''}"
    out.mkdir(parents=True, exist_ok=True)
    df.to_csv(out / "perbug.csv.gz", index=False)
    cc, fl = df[df.kind == "cc"], df[(df.kind == "fl")].dropna(subset=["rank"])
    txt = [f"# LFP, frozen, on {which}{' (bugs with TriCoCo and EVANS results)' if sota else ''}", "", f"Bugs: {df.bug.nunique()}; with CC tests: {cc[cc.n_cc > 0].bug.nunique()}; "
           f"with a rankable fault: {fl.bug.nunique()}", "", "## CC detection", ""]
    g = cc.groupby("method", sort=False)[["tp", "fp", "fn"]].sum()
    t = pd.DataFrame(dict(P=g.tp / (g.tp + g.fp), R=g.tp / (g.tp + g.fn), F1_pooled=2 * g.tp / (2 * g.tp + g.fp + g.fn),
                          F1_perbug=cc.groupby("method").f1.mean(), F1_perbug_withCC=cc[cc.n_cc > 0].groupby("method").f1.mean()))
    txt += [t.round(3).to_markdown(), "", "Per-bug F1 by project", "",
            cc.pivot_table(index="method", columns="project", values="f1", sort=False).round(2).to_markdown(), "", "## Fault localization (rank of the first faulty line, tie-averaged)", ""]
    r = fl.groupby("method", sort=False)["rank"]
    txt += [pd.DataFrame({"MFR": r.mean(), "median": r.median(), **{f"Top{k}": r.apply(lambda s, k=k: int((s <= k).sum())) for k in (1, 3, 5, 10)}}).round(1).to_markdown(), "",
            fl.pivot_table(index="method", columns="project", values="rank", sort=False).round(1).to_markdown(), "", "## Tests (two-sided Wilcoxon over bugs)", ""]
    F, R = cc.pivot(index="bug", columns="method", values="f1"), fl.pivot(index="bug", columns="method", values="rank")
    T = []
    for mine in ("LFP", "LFP-noname"):
        for o in [m for m in F.columns if m not in (mine, "all_pass")]:
            a, b = F[mine], F[o]
            T.append(dict(method=mine, vs=o, metric="F1", mean=a.mean(), mean_vs=b.mean(), better=(a > b).sum(), worse=(a < b).sum(), p=wilcoxon(a, b).pvalue if (a != b).any() else 1.0))
        for o in [m for m in R.columns if m != mine]:
            a, b = R[mine], R[o]
            T.append(dict(method=mine, vs=o, metric="rank", mean=a.mean(), mean_vs=b.mean(), better=(a < b).sum(), worse=(a > b).sum(), p=wilcoxon(a, b).pvalue if (a != b).any() else 1.0))
    T = pd.DataFrame(T)
    prim = ((T.metric == "F1") & T.vs.isin(["FPCC-F1", "tricoco"])) | ((T.metric == "rank") & (T.vs == "ochiai"))
    T["primary"] = np.where(prim, "yes", "")
    T.loc[prim, "p_holm"] = E.holm(T.p[prim].tolist())
    txt += [T.round(4).to_markdown(index=False), ""]
    (out / "summary.md").write_text("\n".join(txt))
    print("\n".join(txt))


if __name__ == "__main__":
    main()
