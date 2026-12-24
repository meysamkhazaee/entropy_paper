"""Descriptive, post hoc: V3-new by number of CC tests, the two parts of LFP-R, counts for the data table. Reads the committed per-bug results only."""
import pickle
import numpy as np, pandas as pd
from scipy.stats import wilcoxon
from lfpx_data import OUT
F, R = pd.read_csv("results/lfpx_v3new/perbug_cc.csv"), pd.read_csv("results/lfpx_v3new/perbug_rank.csv")
W, n = F.pivot(index="bug", columns="method", values="f1"), F.groupby("bug").n_cc.first()
g = pd.cut(n, [-1, 0, 10, 100, 1e9], labels=["0", "1-10", "11-100", ">100"])
print(W.groupby(g, observed=True)[["LFP-R", "LFP-R-noname", "LFP-1, retrained", "TriCoCo", "direct", "FPCC"]].mean().round(3).assign(bugs=g.value_counts()).to_markdown())
def c(a, b, i=W.index):
    u = (W[a] - W[b])[i]; print(f"F1 {a} vs {b}: n {len(u)} {u.mean():+.3f} {(u>1e-12).sum()}/{(u<-1e-12).sum()} p {wilcoxon(u).pvalue:.2g}")
for b in ("location posterior, F1 decision", "reach posterior, threshold", "LFP-1, 16 Dec", "LFP-R-noname", "TriCoCo, tuned"): c("LFP-R", b)
c("LFP-R-noname", "direct-noname")
print("only bugs with CC tests"); w = n.index[n > 0]
for a, b in (("LFP-R", "TriCoCo"), ("LFP-R", "FPCC"), ("LFP-R", "direct"), ("LFP-R", "LFP-1, retrained"), ("LFP-R-noname", "TriCoCo")): c(a, b, w)
z = n.index[n == 0]; P = F.assign(k=F.tp + F.fp > 0).pivot(index="bug", columns="method", values="k")
print("bugs without CC tests with an alarm:", P.loc[z, ["LFP-R", "LFP-1, retrained", "TriCoCo"]].sum().to_dict(), "of", len(z))
Q = R.pivot(index="bug", columns="method", values="rank"); pr = R.groupby("bug").project.first()
print(np.exp(np.log(Q[["LFP-R", "LFP-1, retrained", "Ochiai"]]).groupby(pr).mean()).round(1).to_markdown())
D = [pickle.load(open(f, "rb")) for f in sorted((OUT / "v3new").glob("*.pkl"))]
print("passing", int(sum(d["n"].sum() for d in D)), "failing", int(sum(d["nf"].sum() for d in D)), "CC", int(n.sum()))
