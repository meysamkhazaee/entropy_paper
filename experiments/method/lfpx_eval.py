"""Frozen evaluation of LFP-R on the fourth held-out set, V3-new (paper/preregistration_v3new.md, part B). Run once.

usage: lfpx_eval.py build            extract features of the finished traces and build the inputs (prints counts only)
       lfpx_eval.py run              every method of part B, hypotheses, tables -> results/lfpx_v3new/
"""
from __future__ import annotations

import csv
import json
import pickle
import sys
import warnings
from multiprocessing import get_context
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import wilcoxon

import baselines as BL
import evaluate as E
import harness as H
import lfp as L
import lfpx as M
import lfpx_base as B
from lfp_build_test import safe
from lfpx_data import OUT, compact
from sota_run import dst

warnings.filterwarnings("ignore")
FEAT = H.EP / "work" / "method" / "features_v3new"
TRACES = H.EP / "work" / "d4j_v3" / "results" / "defects4j"
RES = Path("results/lfpx_v3new")


def one(ds):
    import extract
    k = f"{ds.parent.parent.name}-{ds.parent.name[1:]}"
    f, s = OUT / "v3new" / f"{k}.pkl", OUT / "v3new" / f"{k}.skip"
    if f.exists() or s.exists():
        return
    d = safe(extract.extract(ds, FEAT, ()))
    if d is None or isinstance(d, tuple):
        m = json.loads((ds / "manifest.json").read_text())
        s.write_text("failing tests cover no candidate point" if d else f"no fault label or no failing test ({m['labels']['status']})")
        return
    c = compact(d)
    c["spectra"] = {n: L.conf(d, np.asarray(q[0] if isinstance(q, tuple) else q).astype(bool) & d["pas"])
                    for n in ("all_pass", "tech1", "tech2", "cov_sim") for q in [BL.BASELINES[n](H.load(Path(d["path"])))]}
    c["dstar_rank"] = d["fl0"]["dstar2"]["first"] if d["fl0"] else np.nan
    pickle.dump(c, open(f.with_suffix(".tmp"), "wb"), protocol=4)
    f.with_suffix(".tmp").rename(f)


def build():
    (OUT / "v3new").mkdir(parents=True, exist_ok=True)
    ds = sorted((p.parent for p in TRACES.glob("*/v*/relevant/manifest.json")), key=lambda p: (p / "traces.bin.zst").stat().st_size)
    with get_context("spawn").Pool(int(sys.argv[2]) if len(sys.argv) > 2 else 3, maxtasksperchild=4) as pool:
        for _ in pool.imap_unordered(one, ds):
            pass
    pop = json.loads((H.EP / "paper/v3new_population.json").read_text())["bugs"]
    rows = []
    for b in pop:
        if not (OUT / "v3new" / f"{b}.pkl").exists():
            s = OUT / "v3new" / f"{b}.skip"
            rows.append((b, s.read_text() if s.exists() else "not traced"))
    csv.writer(open("results/v3new_excluded.csv", "w", newline="")).writerows([("bug", "reason")] + rows)
    print(len(ds), "traced;", len(pop) - len(rows), "eligible;", len(rows), "excluded")


def score(d, m):
    N = d["names"]
    return ((d["X"][:, [N.index(f) for f in m["features"]]] - np.array(m["mean"])) / np.array(m["sd"])) @ np.array(m["w"])


def evaluate(d, Z, OLD, DIR):
    """{method: per-bug confusion}, {method: rank of the first faulty line}"""
    pi = {k: M.softmax(score(d, m)) for k, m in Z["models"].items()}
    old = {k: M.softmax(score(d, m)) for k, m in OLD["models"].items() if k != "names-only"}
    p = lambda q: M.probs(d, M.mass(d, q))
    C = {"LFP-R": M.conf(d, M.bayes_set(d, M.mass(d, pi["reach"]))[0]), "LFP-R-noname": M.conf(d, M.bayes_set(d, M.mass(d, pi["reach-noname"]))[0]),
         "location posterior, F1 decision": M.conf(d, M.bayes_set(d, M.mass(d, pi["location"]))[0]),
         "reach posterior, threshold": M.conf(d, p(pi["reach"]) >= Z["tau"]["reach"]),
         "LFP-1, retrained": M.conf(d, p(pi["lfp1"]) >= Z["tau"]["lfp1"])}
    for k, q in old.items():
        C[f"{k.replace('LFP', 'LFP-1', 1)}, 16 Dec"] = M.conf(d, p(q) >= OLD["models"][k]["tau"])
    for k in ("direct", "direct-noname"):
        x = B.test_features(d, k.endswith("noname"))
        C[k] = M.conf(d, (DIR[k].predict_proba(x)[:, 1] if len(x) else np.zeros(0)) >= Z["tau"][k])
    C["FPCC"] = d["fpcc"]
    C.update(d["spectra"])
    r = lambda q: L.first_rank(d, q)
    K = {"LFP-R": r(pi["location"]), "LFP-R-noname": r(pi["location-noname"]), "reach posterior": r(pi["reach"]), "LFP-1, retrained": r(pi["lfp1"]),
         "LFP-1, 16 Dec": r(old["LFP"]), "LFP-1-noname, 16 Dec": r(old["LFP-noname"]), "Ochiai": d["och"], "DStar": d["dstar_rank"]}
    f = dst(Path(d["path"]))
    if f.exists():
        z, bug = np.load(f), H.load(Path(d["path"]))
        g = dict(pas=bug.passing, cc=bug.cc == 1)
        C["TriCoCo"] = L.conf(g, z["tricoco_pred"].astype(bool) & g["pas"])
        C["TriCoCo, tuned"] = L.conf(g, (z["tricoco_prob"] > OLD["sota_tau"]["tricoco"]) & g["pas"])
    return C, K


PRIMARY = [("LFP-R", "TriCoCo", "f1"), ("LFP-R", "FPCC", "f1"), ("LFP-R", "direct", "f1"), ("LFP-R", "LFP-1, retrained", "f1"),
           ("LFP-R", "Ochiai", "rank"), ("LFP-R", "LFP-1, retrained", "rank"),
           ("LFP-R-noname", "TriCoCo", "f1"), ("LFP-R-noname", "FPCC", "f1"), ("LFP-R-noname", "Ochiai", "rank")]


def ci(x):
    r = np.random.default_rng(0)
    return np.percentile(x[r.integers(len(x), size=(10000, len(x)))].mean(1), [2.5, 97.5])


def tables(F, R, prim=PRIMARY):
    """F: long table bug, project, method, tp, fp, fn, f1, n_cc; R: bug, method, rank"""
    out = []
    g = F.groupby("method", sort=False)[["tp", "fp", "fn"]].sum()
    W = F.pivot(index="bug", columns="method", values="f1")
    n = F.groupby("bug").n_cc.first()
    t = pd.DataFrame(dict(bugs=W.notna().sum(), F1_perbug=W.mean(), withCC=W[n > 0].mean(), noCC=W[n == 0].mean(), F1_pooled=2 * g.tp / (2 * g.tp + g.fp + g.fn),
                          P=g.tp / (g.tp + g.fp), R=g.tp / (g.tp + g.fn))).loc[g.index]
    out += [f"Bugs {len(W)}, with CC tests {(n > 0).sum()}, CC tests {int(n.sum())}", "", t.round(3).to_markdown(), ""]
    Q = R.pivot(index="bug", columns="method", values="rank").dropna()
    t = pd.DataFrame(dict(mean=Q.mean(), median=Q.median(), geomean=np.exp(np.log(Q).mean()), **{f"Top{k}": (Q <= k).sum() for k in (1, 3, 5, 10)}))
    out += [f"Rank of the first faulty line, {len(Q)} bugs", "", t.loc[[m for m in R.method.unique()]].round(1).to_markdown(), ""]
    rows = []
    for a, b, k in prim:
        if k == "f1":
            u = W[[a, b]].dropna()
            u = (u[a] - u[b]).to_numpy()
            lo, hi = ci(u)
            rows.append([a, b, k, len(u), (u > 1e-12).sum(), (u < -1e-12).sum(), f"{u.mean():+.3f} [{lo:+.3f}, {hi:+.3f}]", wilcoxon(u).pvalue, u.mean() > 0])
        else:
            u = np.log(Q[a] / Q[b]).to_numpy()
            lo, hi = np.exp(ci(u))
            rows.append([a, b, k, len(u), (u < -1e-12).sum(), (u > 1e-12).sum(), f"x{np.exp(u.mean()):.2f} [{lo:.2f}, {hi:.2f}]", wilcoxon(u).pvalue, u.mean() < 0])
    T = pd.DataFrame(rows, columns=["method", "vs", "measure", "bugs", "better", "worse", "effect [95 %]", "p", "right direction"])
    T["p_holm"] = E.holm(T.p.tolist())
    T["holds"] = np.where((T.p_holm < .05) & T.pop("right direction"), "yes", "no")
    out += ["Primary hypotheses, two-sided Wilcoxon, Holm", "", T.to_markdown(index=False, floatfmt=".2g"), ""]
    out += ["Per-bug F1 by project", "", F.pivot_table(index="method", columns="project", values="f1", sort=False).round(2).to_markdown(), ""]
    return out


def run():
    Z, OLD = json.load(open("lfpx_frozen.json")), json.load(open("lfp_frozen.json"))
    DIR = pickle.load(open(OUT / "direct_frozen.pkl", "rb"))
    F, R = [], []
    for f in sorted((OUT / "v3new").glob("*.pkl")):
        d = pickle.load(open(f, "rb"))
        C, K = evaluate(d, Z, OLD, DIR)
        F += [dict(bug=d["bug"], project=d["project"], method=m, tp=c[0], fp=c[1], fn=c[2], f1=M.f1(c), n_cc=int(d["n"][d["lab"]].sum())) for m, c in C.items()]
        R += [dict(bug=d["bug"], project=d["project"], method=m, rank=r) for m, r in K.items()]
    F, R = pd.DataFrame(F), pd.DataFrame(R)
    RES.mkdir(parents=True, exist_ok=True)
    F.to_csv(RES / "perbug_cc.csv", index=False), R.to_csv(RES / "perbug_rank.csv", index=False)
    txt = "\n".join(["# LFP-R, frozen, on V3-new", ""] + tables(F, R))
    (RES / "summary.md").write_text(txt)
    print(txt)


if __name__ == "__main__":
    {"build": build, "run": run}[sys.argv[1]]()
