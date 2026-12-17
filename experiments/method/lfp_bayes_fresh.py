"""Generative (Bayesian) fault posteriors, frozen on dev, run once on the fresh set (preregistration_fresh.md, addendum 5).

The models have no trained weights; only the CC threshold tau is taken from the 76 dev bugs.
usage: lfp_bayes_fresh.py freeze           -> lfp_bayes_frozen.json
       lfp_bayes_fresh.py run {dev|fresh}  -> results/lfp_{which}_bayes_frozen/   (dev is in-sample: a check of the code only)
"""
from __future__ import annotations

import json
import pickle
import sys
import warnings
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import wilcoxon

import evaluate as E
import lfp as L
import lfp_bayes as B
from lfp_learned_fresh import boot

warnings.filterwarnings("ignore")
HERE = Path(__file__).resolve().parent
FILE = HERE / "lfp_bayes_frozen.json"
SHORT = {"single, uniform over points": "single", "single, uniform over classes": "single classes", "multi": "multi"}
LEARNED = {"LFP": "LFP", "LFP-noname": "LFP-noname", "spectra logit": "LFP spectra only"}


def posteriors(which):
    B.D = D = pickle.load(open(L.CACHE / f"{which}.pkl", "rb"))
    with ProcessPoolExecutor(2, mp_context=get_context("fork")) as ex:
        R = list(ex.map(B.work, range(len(D))))
    return D, [{SHORT[k]: v for k, v in r[0].items()} for r in R], np.array([r[1] for r in R])


def freeze():
    D, R, _ = posteriors("dev")
    tau = {m: float(L.pick_tau(D, [r[m][0] for r in R], "both")) for m in R[0]}
    FILE.write_text(json.dumps({"tau_chosen_on": f"Defects4J v1.2 dev, {len(D)} bugs", "tau": tau}) + "\n")
    print(tau)


def run(which):
    tau = json.loads(FILE.read_text())["tau"]
    D, R, gap = posteriors(which)
    rows = []
    for d, r, g in zip(D, R, gap):
        for m, (p, rank) in r.items():
            for n, t in ((m, tau[m]), (m + " tau 0.5", .5)):
                c = L.conf(d, (p >= t) & d["pas"])
                rows.append(dict(bug=d["bug"], project=d["project"], method=n, rank=rank, tp=c[0], fp=c[1], fn=c[2], f1=float(L.f1s([c])[2][0]), seed_gap=g))
    df = pd.DataFrame(rows)
    out = HERE / "results" / f"lfp_{which}_bayes_frozen"
    out.mkdir(parents=True, exist_ok=True)
    df.to_csv(out / "perbug.csv.gz", index=False)
    # the learned models and baselines are read from their own frozen runs, not computed again
    a = pd.read_csv(HERE / "results" / f"lfp_{which}_learned_frozen" / "perbug.csv.gz")
    a = a[a.method.isin(LEARNED)].assign(method=lambda x: x.method.map(LEARNED))
    assert set(a.bug) == set(df.bug)
    A = pd.concat([a, df])
    F, K = A.pivot(index="bug", columns="method", values="f1"), A.pivot(index="bug", columns="method", values="rank")
    s = pd.read_csv(HERE / "results" / f"lfp_{which}_sota" / "perbug.csv.gz")
    F["TriCoCo"] = s[(s.kind == "cc") & (s.method == "tricoco")].set_index("bug").f1
    old = HERE / "results" / f"lfp_{which}" / "perbug.csv.gz"
    if old.exists():
        o = pd.read_csv(old)
        F["FPCC"] = o[(o.kind == "cc") & (o.method == "FPCC-F1")].set_index("bug").f1
        K["Ochiai"] = o[(o.kind == "fl") & (o.method == "ochiai")].set_index("bug")["rank"]
    ok = K.dropna()
    t = []
    for n in dict.fromkeys([*LEARNED.values(), *df.method, *F, *K]):
        r, g = dict(method=n), A[A.method == n]
        if n in F:
            r["CC F1 per bug"] = F[n].mean()
            if len(g):
                r["CC F1 pooled"] = 2 * g.tp.sum() / (2 * g.tp + g.fp + g.fn).sum()
        if n in K:
            r.update(MFR=ok[n].mean(), median=ok[n].median(), **{f"Top{k}": int((ok[n] <= k).sum()) for k in (1, 3, 5, 10)})
        t.append(r)
    H = [("CC", "LFP", "multi"), ("CC", "LFP", "multi tau 0.5"), ("CC", "LFP", "single"), ("CC", "LFP-noname", "multi"),
         ("CC", "LFP spectra only", "multi"), ("CC", "LFP spectra only", "single"), ("CC", "multi", "TriCoCo"),
         ("FL", "LFP", "single"), ("FL", "LFP-noname", "single"), ("FL", "LFP spectra only", "single"), ("FL", "LFP spectra only", "multi")]
    q = []
    for k, x, y in H:
        M = K if k == "FL" else F
        z = M[[x, y]].dropna()
        u = np.log(z[y]) - np.log(z[x]) if k == "FL" else z[x] - z[y]
        q.append(dict(metric="rank" if k == "FL" else "per-bug F1", a=x, b=y, n=len(z), mean_a=z[x].mean(), mean_b=z[y].mean(),
                      better=(u > 1e-12).sum(), worse=(u < -1e-12).sum(), p=wilcoxon(u).pvalue, ratio=boot(-u) if k == "FL" else ""))
    q = pd.DataFrame(q)
    q["p_holm"] = E.holm(q.p.tolist())
    txt = "\n".join([f"# Generative fault posteriors, frozen on dev, on {which}{' (in-sample)' if which == 'dev' else ''}", "",
                     f"{len(F)} bugs, {len(ok)} with a rankable fault. tau chosen on dev: {tau}. Largest difference of a test's CC probability between two seeds: "
                     f"median over bugs {np.median(gap):.3f}, above 0.1 in {(gap > .1).sum()} bugs.", "", pd.DataFrame(t).round(3).to_markdown(index=False), "",
                     "## Secondary hypotheses (addendum 5; Wilcoxon, log rank for FL, Holm over the eleven)", "", q.round(4).to_markdown(index=False), ""])
    (out / "summary.md").write_text(txt)
    print(txt)


if __name__ == "__main__":
    freeze() if sys.argv[1] == "freeze" else run(sys.argv[2])
