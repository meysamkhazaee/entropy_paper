"""RQ5, post hoc and descriptive: on which bugs do LFP and its competitors work or fail? Frozen models only, nothing is tuned.

Bug traits come from the inputs (tests, outcomes, coverage, fault labels); method results from the frozen runs already on disk.
usage: lfp_rq5.py {dev|fresh}   -> results/lfp_{which}_rq5/{traits.csv, summary.md}     (dev: in-sample for LFP)
"""
from __future__ import annotations

import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr, wilcoxon

import lfp as L
from lfp_eval import FZ, posterior

HERE = Path(__file__).resolve().parent


def traits(D):
    rows = []
    for d in D:
        pi = posterior(d, FZ["LFP"])
        p = L.cc_p(d, pi)
        pas, cc = d["pas"], d["cc"] & d["pas"]
        pred = (p >= FZ["LFP"]["tau"]) & pas
        rows.append(dict(bug=d["bug"], project=d["project"], tests=len(pas), failing=int((~pas).sum()), passing=int(pas.sum()), cc=int(cc.sum()),
                         cc_share=cc.sum() / max(pas.sum(), 1), candidates=len(pi), fault_lines=len(d["fault_lines"]), fault_candidate=bool(d["y"].any()),
                         fault_mass=float(pi[d["y"]].sum()), top_mass=float(pi.max()), predicted=int(pred.sum())))
    return pd.DataFrame(rows).set_index("bug")


def results(which):
    a = pd.read_csv(HERE / "results" / f"lfp_{which}_learned_frozen" / "perbug.csv.gz")
    a = a[a.method.isin(["LFP", "LFP-noname", "spectra logit"])].replace({"spectra logit": "LFP spectra only"})
    b = pd.read_csv(HERE / "results" / f"lfp_{which}_bayes_frozen" / "perbug.csv.gz")
    b = b[b.method == "multi"].replace({"multi": "Bayes multi"})
    F = pd.concat([a, b]).pivot(index="bug", columns="method", values="f1")
    R = pd.concat([a, b]).pivot(index="bug", columns="method", values="rank")
    o = pd.read_csv(HERE / "results" / f"lfp_{which}" / "perbug.csv.gz")
    F["FPCC"] = o[(o.kind == "cc") & (o.method == "FPCC-F1")].set_index("bug").f1
    F["all passing"] = o[(o.kind == "cc") & (o.method == "all_pass")].set_index("bug").f1
    R["Ochiai"] = o[(o.kind == "fl") & (o.method == "ochiai")].set_index("bug")["rank"]
    s = pd.read_csv(HERE / "results" / f"lfp_{which}_sota" / "perbug.csv.gz")
    F["TriCoCo"] = s[(s.kind == "cc") & (s.method == "tricoco")].set_index("bug").f1
    C = pd.concat([a, b])
    C = C[C.method == "LFP"].set_index("bug")[["tp", "fp", "fn"]]
    return F, R, C


def bins(T, F, R, col, edges, labels):
    g = pd.cut(T[col], edges, labels=labels, right=True)
    rows = []
    for k in labels:
        i = g.index[g == k]
        if not len(i):
            continue
        r = {col: k, "bugs": len(i)}
        for m in ("LFP", "LFP-noname", "LFP spectra only", "Bayes multi", "FPCC", "TriCoCo", "all passing"):
            r["F1 " + m] = F.loc[i, m].mean()
        u = (F.loc[i, "LFP"] - F.loc[i, "TriCoCo"]).dropna()
        r["LFP vs TriCoCo +/-"] = f"{(u > 0).sum()}/{(u < 0).sum()}"
        x = R.loc[i, ["LFP", "Ochiai"]].dropna()
        r["median rank LFP / Ochiai"] = f"{x.LFP.median():.1f} / {x.Ochiai.median():.1f}"
        r["LFP Top-10"] = f"{(x.LFP <= 10).mean():.2f}"
        rows.append(r)
    return pd.DataFrame(rows).round(3).to_markdown(index=False)


def main(which):
    D = pickle.load(open(L.CACHE / f"{which}.pkl", "rb"))
    T = traits(D)
    del D
    F, R, C = results(which)
    out = HERE / "results" / f"lfp_{which}_rq5"
    out.mkdir(parents=True, exist_ok=True)
    T.join(F.add_prefix("f1 ")).join(R.add_prefix("rank ")).to_csv(out / "traits.csv", index_label="bug")
    txt = [f"# RQ5 on {which}{' (in-sample for LFP)' if which == 'dev' else ''}: where LFP works and fails (post hoc, descriptive, uncorrected)", "",
           f"{len(T)} bugs. Per-bug CC F1 (a bug without CC tests counts 1 if nothing is predicted, else 0) and rank of the first faulty line.", ""]
    for col, e, lab in [("failing", [0, 1, 3, 10, 1e9], ["1", "2-3", "4-10", ">10"]),
                        ("cc", [-1, 0, 10, 100, 1e9], ["0", "1-10", "11-100", ">100"]),
                        ("cc_share", [-1, 0, .25, .75, 1], ["0", "(0, 0.25]", "(0.25, 0.75]", "(0.75, 1]"]),
                        ("passing", [0, 30, 300, 1e9], ["<=30", "31-300", ">300"]),
                        ("fault_lines", [0, 1, 5, 1e9], ["1", "2-5", ">5"])]:
        txt += [f"## By {col}", "", bins(T, F, R, col, e, lab), ""]
    txt += ["## By project", "", pd.concat([F[["LFP", "LFP-noname", "TriCoCo", "FPCC"]], T.project], axis=1).groupby("project").mean().round(3)
            .join(T.groupby("project").size().rename("bugs")).to_markdown(), ""]
    # what goes with LFP's per-bug F1 among bugs with CC tests
    w = T[T.cc > 0].join(F.LFP.rename("f1"))
    rows = [dict(trait=c, rho=spearmanr(w[c], w.f1, nan_policy="omit")[0], p=spearmanr(w[c], w.f1, nan_policy="omit")[1])
            for c in ("failing", "passing", "cc", "cc_share", "candidates", "fault_lines", "fault_mass", "top_mass")]
    txt += ["## Spearman correlation with LFP's per-bug F1 (bugs with CC tests)", "", pd.DataFrame(rows).round(3).to_markdown(index=False), ""]
    # CC detection depends on locating the fault
    x = T.join(F.LFP.rename("f1")).join(R.LFP.rename("rank"))
    x = x[x.cc > 0]
    x["fault in LFP top 10"] = x["rank"] <= 10
    txt += ["## CC F1 when the fault is or is not among LFP's top 10 lines (bugs with CC tests)", "",
            x.groupby("fault in LFP top 10").agg(bugs=("f1", "size"), mean_F1=("f1", "mean"), median_fault_mass=("fault_mass", "median")).round(3).to_markdown(), ""]
    # bugs without CC tests: false alarms
    z = T[T.cc == 0].join(F)
    txt += [f"## Bugs without CC tests ({len(z)}): share where nothing is predicted (F1 = 1)", "",
            pd.DataFrame({m: [(z[m] == 1).mean()] for m in ("LFP", "LFP-noname", "Bayes multi", "FPCC", "TriCoCo")}).round(3).to_markdown(index=False), ""]
    # who drives pooled F1
    c = C.join(T[["project", "cc", "passing", "predicted"]])
    c["errors"] = c.fp + c.fn
    top = c.sort_values("errors", ascending=False)
    k = top.errors.cumsum() / top.errors.sum()
    txt += [f"## LFP errors (FP + FN) behind pooled F1: the 10 largest bugs hold {k.iloc[9]:.0%} of all errors; {(k < .5).sum() + 1} bugs hold half", "",
            top.head(10).to_markdown(), ""]
    # weak bugs
    weak = x[(x.f1 < .2)]
    txt += [f"## Bugs with CC tests where LFP's F1 < 0.2: {len(weak)} of {len(x)}", "",
            f"fault not a candidate point (omission or uncovered): {(~weak.fault_candidate).sum()}; fault outside top 10: {(~weak['fault in LFP top 10']).sum()}; "
            f"nothing predicted: {(weak.predicted == 0).sum()}; median CC share {weak.cc_share.median():.2f} vs {x.cc_share.median():.2f} over all bugs with CC tests; "
            f"median passing tests {weak.passing.median():.0f} vs {x.passing.median():.0f}; projects: {weak.project.value_counts().to_dict()}", ""]
    (out / "summary.md").write_text("\n".join(txt))
    print("\n".join(txt))


if __name__ == "__main__":
    main(sys.argv[1])
