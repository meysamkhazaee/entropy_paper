"""BugsInPy: the six primary hypotheses with Holm and bootstrap intervals, and descriptive breakdowns.
usage: lfp_bugsinpy_stats.py   (after lfp_eval.py run bugsinpy and lfp_eval.py run bugsinpy --sota) -> results/lfp_bugsinpy_stats.txt"""
import numpy as np
import pandas as pd
from scipy.stats import wilcoxon

import evaluate as E

out = []
say = lambda *a: out.append(" ".join(map(str, a)))


def ci(x, f=np.mean):
    r = np.random.default_rng(0)
    b = [f(x[r.integers(len(x), size=len(x))]) for _ in range(10000)]
    return "[%.3f, %.3f]" % tuple(np.percentile(b, [2.5, 97.5]))


a, s = (pd.read_csv(f"results/lfp_bugsinpy{x}/perbug.csv.gz") for x in ("", "_sota"))
A, S = (d[d.kind == "cc"].pivot(index="bug", columns="method", values="f1") for d in (a, s))
R = a[a.kind == "fl"].pivot(index="bug", columns="method", values="rank").dropna()
say(len(A), "bugs;", len(S), "with TriCoCo; missing", sorted(set(A.index) - set(S.index)), "; rankable", len(R))
say("rerun identical:", (A.loc[S.index, ["LFP", "LFP-noname", "FPCC-F1"]] - S[["LFP", "LFP-noname", "FPCC-F1"]]).abs().max().max() == 0)
H = []
for m in ("LFP", "LFP-noname"):
    H += [(m, "FPCC F1", A[m], A["FPCC-F1"]), (m, "TriCoCo F1", S[m], S["tricoco"]), (m, "Ochiai rank", R[m], R["ochiai"])]
p = [wilcoxon(x, y).pvalue for _, _, x, y in H]
say("\nPrimary hypotheses (two-sided Wilcoxon, Holm over six)")
for (m, o, x, y), pp, ph in zip(H, p, E.holm(p)):
    u = (x - y).to_numpy()
    if "rank" in o:
        l = np.log(x / y).to_numpy()
        e = "rank ratio %.3f %s, p on log ranks %.2g" % (np.exp(l.mean()), ci(l, lambda v: np.exp(v.mean())), wilcoxon(l).pvalue)
        u = -u
    else:
        e = "difference %.3f %s" % (u.mean(), ci(u))
    say(f"{m} vs {o}: n {len(x)}, {x.mean():.3f} vs {y.mean():.3f}, better {(u > 0).sum()} worse {(u < 0).sum()}, {e}, p {pp:.2g}, Holm {ph:.2g}")

say("\nBugs with CC tests only")
n = a[a.kind == "cc"].groupby("bug").n_cc.first()
W = S[n[S.index] > 0]
for m in ("LFP", "LFP-noname"):
    for o in ("tricoco", "FPCC-F1"):
        say(f"{m} {W[m].mean():.3f} vs {o} {W[o].mean():.3f}: n {len(W)}, better {(W[m] > W[o]).sum()} worse {(W[m] < W[o]).sum()}, p {wilcoxon(W[m], W[o]).pvalue:.2g}")

say("\nPer-bug F1 by number of CC tests")
g = pd.cut(n[S.index], [-1, 0, 10, 100, 1e9], labels=["0", "1-10", "11-100", ">100"])
say(S.groupby(g, observed=True)[["LFP", "LFP-noname", "FPCC-F1", "tricoco", "all_pass"]].mean().round(2).assign(bugs=g.value_counts()).to_string())
say("\nMean over projects: F1", (A.groupby(A.index.str.rsplit("-", n=1).str[0]).mean()[["LFP", "LFP-noname", "names-only", "FPCC-F1"]]).mean().round(3).to_dict())
c = a[(a.kind == "cc")].pivot(index="bug", columns="method", values="n_cc")["LFP"].sort_values(ascending=False)
say("CC tests", int(n.sum()), "; share of the five largest bugs", round(c.head(5).sum() / c.sum(), 3))
open("results/lfp_bugsinpy_stats.txt", "w").write("\n".join(out) + "\n")
print("\n".join(out))
