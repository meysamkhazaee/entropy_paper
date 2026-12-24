"""Development summary: LFP-R leave-one-project-out on the four known sets against stored competitor results (not a held-out test).
usage: lfpx_lopo.py   -> results/lfpx_lopo.txt"""
import pickle

import numpy as np
import pandas as pd
from scipy.stats import wilcoxon

import lfpx as M

D = M.load()
FILES = {"dev": "lfp_dev_sota", "test": "lfp_test_v12", "fresh": "lfp_fresh_sota", "bugsinpy": "lfp_bugsinpy_sota"}
REN = {"tricoco": "TriCoCo", "FPCC-F1": "FPCC", "LFP": "LFP-1, 16 Dec", "LFP-noname": "LFP-1-noname, 16 Dec", "cov_sim": "cov_sim"}
old = pd.concat([pd.read_csv(f"results/{f}/perbug.csv.gz").assign(set=s) for s, f in FILES.items()])
old = old[old.tp.notna()].assign(method=lambda x: x.method.replace(REN))
W = old[old.method.isin(["TriCoCo", "FPCC", "cov_sim", "LFP-1, 16 Dec", "LFP-1-noname, 16 Dec"])].pivot(index=["bug", "set"], columns="method", values="f1")
rank = pd.DataFrame(index=pd.MultiIndex.from_tuples([(d["bug"], d["set"]) for d in D], names=["bug", "set"]))
rank["Ochiai"] = [d["och"] for d in D]
S = {k: pickle.load(open(M.OUT / f"oof_{v}.pkl", "rb")) for k, v in
     {"LFP-R": "full@.03k1", "LFP-R-noname": "non@.03k1", "loc": "full@.03", "loc-noname": "non@.03", "LFP-1, retrained": "logit-LFP"}.items()}
W = W.reindex(rank.index)
for k in ("LFP-R", "LFP-R-noname"):
    W[k] = [M.f1(M.conf(d, M.bayes_set(d, M.mass(d, M.softmax(S[k][d["bug"], d["set"]])))[0])) for d in D]
W["LFP-1, retrained"] = [M.f1(c) for c in M.decide(D, S["LFP-1, retrained"], "tau")[0]]
W["location + F1 decision"] = [M.f1(M.conf(d, M.bayes_set(d, M.mass(d, M.softmax(S["loc"][d["bug"], d["set"]])))[0])) for d in D]
W["reach + threshold"] = [M.f1(c) for c in M.decide(D, S["LFP-R"], "tau")[0]]
for k, f in (("direct", "gbm"), ("direct-noname", "gbm-noname"), ("direct, forest", "rf")):
    try:
        W[k] = pickle.load(open(M.OUT / f"direct_{f}.pkl", "rb"))[1].set_index(["bug", "set"]).f1
    except FileNotFoundError:
        pass
for k, v in (("LFP-R", "loc"), ("LFP-R-noname", "loc-noname"), ("LFP-1, retrained", "LFP-1, retrained")):
    rank[k] = [M.L.first_rank(d, M.softmax(S[v][d["bug"], d["set"]])) for d in D]
out = [f"{len(D)} bugs, leave-one-project-out (development, not held out). Methods dated 16 Dec were trained on dev.", "", "Per-bug F1", "",
       W.groupby("set").mean().T.assign(all=W.mean(), bugs=W.notna().sum()).round(3).to_markdown(), "", "Rank", ""]
q = rank.dropna()
out += [pd.DataFrame(dict(mean=q.mean(), median=q.median(), geomean=np.exp(np.log(q).mean()), **{f"Top{k}": (q <= k).sum() for k in (1, 3, 5, 10)})).round(1).to_markdown(), ""]
for s in (None, *FILES):
    w = W if s is None else W.xs(s, level="set")
    r = q if s is None else q.xs(s, level="set")
    for a, bs in (("LFP-R", ["TriCoCo", "FPCC", "direct", "direct, forest", "LFP-1, retrained", "location + F1 decision"]), ("LFP-R-noname", ["TriCoCo", "FPCC", "direct-noname"])):
        for b in bs:
            if b in w:
                u = (w[a] - w[b]).dropna()
                out.append(f"{s or 'all':9} F1   {a:13} vs {b:24} n {len(u)} {u.mean():+.3f} {(u > 1e-12).sum()}/{(u < -1e-12).sum()} p {wilcoxon(u).pvalue:.2g}")
        for b in ("Ochiai", "LFP-1, retrained"):
            u = np.log(r[a] / r[b])
            out.append(f"{s or 'all':9} rank {a:13} vs {b:24} n {len(u)} x{np.exp(u.mean()):.2f} {(u < -1e-12).sum()}/{(u > 1e-12).sum()} p {wilcoxon(u).pvalue:.2g}")
open("results/lfpx_lopo.txt", "w").write("\n".join(out) + "\n")
print("\n".join(out))
