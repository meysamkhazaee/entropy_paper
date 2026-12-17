"""Secondary, post hoc: fresh-set results of the frozen LFP, split by whether the project is in the training data.

Closure is the only fresh project that also occurs in the v1.2 dev split. Reads results/lfp_fresh/perbug.csv.gz.
"""
import pandas as pd
from scipy.stats import wilcoxon

d = pd.read_csv("results/lfp_fresh/perbug.csv.gz")
with open("results/lfp_fresh/seen_unseen.txt", "w") as out:
    for lab, x in (("seen project (Closure)", d[d.project == "Closure"]), ("unseen projects", d[d.project != "Closure"])):
        f = x[x.kind == "cc"].pivot(index="bug", columns="method", values="f1")
        r = x[x.kind != "cc"].pivot(index="bug", columns="method", values="rank").dropna()
        print(f"{lab}: {len(f)} bugs for CC, {len(r)} for FL", file=out)
        print("  per-bug F1:", f.mean().round(3).to_dict(), file=out)
        print("  mean rank :", r.mean().round(1).to_dict(), file=out)
        for m in ("LFP", "LFP-noname"):
            for t, b, up in ((f, "FPCC-F1", 1), (f, "cov_sim", 1), (r, "ochiai", -1)):
                g = up * (t[m] - t[b])
                print(f"  {m} vs {b}: better {(g > 0).sum()} worse {(g < 0).sum()} p={wilcoxon(t[m], t[b]).pvalue:.4f} (uncorrected)", file=out)
