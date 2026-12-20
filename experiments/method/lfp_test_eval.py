"""Frozen LFP models once on the Defects4J v1.2 test bugs, next to the stored results of the competitors (paper/preregistration_fresh.md, addendum 7).

Competitors (FPCC, TriCoCo, EVANS, label-free baselines; Ochiai, DStar) come from results/sota_{which}/perbug.csv.gz, computed by sota_eval.py.
usage: lfp_test_eval.py {dev|test}     dev: in-sample check of the code only -> results/lfp_{which}_v12/{perbug.csv.gz, summary.md}
"""
from __future__ import annotations

import json
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import wilcoxon

import evaluate as E
import lfp as L
from lfp_eval import FZ, posterior
from lfp_learned_fresh import boot

HERE = Path(__file__).resolve().parent
LFP2 = HERE / "lfp2_frozen.json"


def models():
    m = {k: FZ[k] for k in ("LFP", "LFP-noname")}
    if LFP2.exists():
        m.update(json.loads(LFP2.read_text())["models"])
    return m


def bugs(which):
    """one pickle at a time, so that the large Closure bugs never sit in memory together"""
    for f in sorted(L.CACHE.glob("test_*.pkl")) if which == "test" else [L.CACHE / "dev.pkl"]:
        yield from pickle.load(open(f, "rb"))


def f1(tp, fp, fn):
    return np.where(tp + fp + fn == 0, 1.0, 2 * tp / np.maximum(2 * tp + fp + fn, 1))


def compare(F, R, C, H):
    q = []
    for metric, a, b in H:
        if a not in F or b not in (R if metric == "rank" else F):
            continue
        x = (R if metric == "rank" else F)[[a, b]].dropna()
        u = np.log(x[b]) - np.log(x[a]) if metric == "rank" else x[a] - x[b]
        q.append(dict(metric=metric, a=a, b=b, n=len(x), mean_a=x[a].mean(), mean_b=x[b].mean(), better=(u > 1e-12).sum(), worse=(u < -1e-12).sum(),
                      p=wilcoxon(u).pvalue, rank_ratio=boot(-u) if metric == "rank" else ""))
    q = pd.DataFrame(q)
    q["p_holm"] = E.holm(q.p.tolist())
    return q.round(4).to_markdown(index=False)


def main(which):
    M, rows = models(), []
    for d in bugs(which):
        for n, m in M.items():
            pi = posterior(d, m)
            tp, fp, fn = L.conf(d, (L.cc_p(d, pi) >= m["tau"]) & d["pas"])
            rows.append(dict(bug=d["bug"], project=d["project"], method=n, tp=tp, fp=fp, fn=fn, rank=L.first_rank(d, pi)))
    mine = pd.DataFrame(rows)
    s = pd.read_csv(HERE / "results" / f"sota_{which}" / "perbug.csv.gz")
    o = s[s.method == "__original__"].set_index("bug")
    got = mine[mine.method == "LFP"].set_index("bug")
    both = got.index.intersection(o.index)
    assert ((got.tp + got.fn)[both] == o.n_cc[both]).all(), "CC labels differ from the competitors' run"
    print(len(got), "bugs with LFP inputs,", len(o), "with competitor results,", len(both), "in both", flush=True)
    c = s[s.method != "__original__"][["bug", "project", "method", "tp", "fp", "fn"]]
    A = pd.concat([mine, c])
    A = A[A.bug.isin(both)]
    A["f1"] = f1(A.tp, A.fp, A.fn)
    out = HERE / "results" / f"lfp_{which}_v12"
    out.mkdir(parents=True, exist_ok=True)
    A.to_csv(out / "perbug.csv.gz", index=False)
    F = A.pivot(index="bug", columns="method", values="f1")
    R = mine[mine.bug.isin(both)].pivot(index="bug", columns="method", values="rank")
    R["ochiai"], R["dstar2"] = o.original_ochiai_first[both], o.original_dstar2_first[both]
    R = R.dropna()
    t = []
    for n in [*M, *[m for m in F if m not in M], "ochiai", "dstar2"]:
        r = dict(method=n)
        if n in F:
            g = A[A.method == n]
            r.update({"CC F1 per bug": F[n].mean(), "CC F1 pooled": 2 * g.tp.sum() / (2 * g.tp + g.fp + g.fn).sum(), "P pooled": g.tp.sum() / max((g.tp + g.fp).sum(), 1),
                      "R pooled": g.tp.sum() / max((g.tp + g.fn).sum(), 1)})
        if n in R:
            r.update(MFR=R[n].mean(), median=R[n].median(), **{f"Top{k}": int((R[n] <= k).sum()) for k in (1, 3, 5, 10)})
        t.append(r)
    prim = [(k, a, b) for a in ("LFP", "LFP-noname") for k, b in (("F1", "FPCC-F1"), ("F1", "TriCoCo"), ("rank", "ochiai"))]
    new = [(k, a, b) for a in M if a.startswith("LFP2") for k, b in (("F1", a.replace("LFP2", "LFP")), ("rank", a.replace("LFP2", "LFP")), ("F1", "TriCoCo"), ("F1", "FPCC-F1"), ("rank", "ochiai"))]
    txt = [f"# LFP on Defects4J v1.2 {which}{' (in-sample)' if which == 'dev' else ''}", "", f"{len(F)} bugs, {len(R)} with a rankable fault.", "",
           pd.DataFrame(t).round(3).to_markdown(index=False), "", "Per-bug CC F1 by project", "",
           A.pivot_table(index="method", columns="project", values="f1", sort=False).loc[[*M, "FPCC-F1", "TriCoCo", "EVANS", "all_pass"]].round(3).to_markdown(), "",
           "## Frozen hypotheses: LFP (Wilcoxon over bugs, log rank, Holm over the six)", "", compare(F, R, A, prim), ""]
    if new:
        txt += ["## Frozen hypotheses: LFP-2 (Holm)", "", compare(F, R, A, new), ""]
    (out / "summary.md").write_text("\n".join(txt))
    print("\n".join(txt))


if __name__ == "__main__":
    main(sys.argv[1])
