"""Post hoc sensitivity: CC F1 only on bugs that have CC tests, so the convention for bugs without CC tests plays no role.
usage: lfp_withcc.py   -> results/lfp_withcc.txt"""
from pathlib import Path

import pandas as pd
from scipy.stats import wilcoxon

out = []
for name, files in (("V1-test", ["lfp_test_v12"]), ("V2-fresh", ["lfp_fresh_sota"])):
    d = pd.concat([pd.read_csv(f"results/{f}/perbug.csv.gz") for f in files])
    key = "bug" if "bug" in d else "key"
    d = d[d.tp.notna()]
    d = d[(d.tp + d.fn) > 0].copy()
    d["F"] = 2 * d.tp / (2 * d.tp + d.fp + d.fn)
    W = d.pivot_table(index=key, columns="method", values="F")
    W = W.rename(columns={"tricoco": "TriCoCo", "FPCC": "FPCC-F1"})
    out.append(f"{name}: " + ", ".join(f"{m} {W[m].mean():.3f}" for m in W))
    rows = []
    for a in ("LFP", "LFP-noname"):
        for b in ("TriCoCo", "FPCC-F1"):
            w = W[[a, b]].dropna()
            rows.append([a, b, len(w), (w[a] > w[b]).sum(), (w[a] < w[b]).sum(), (w[a] - w[b]).mean(), wilcoxon(w[a], w[b]).pvalue])
    run = 0
    for i, r in enumerate(sorted(rows, key=lambda r: r[-1])):
        run = max(run, min(1, r[-1] * (len(rows) - i)))
        out.append("  {} vs {}: {} bugs, better {} worse {}, mean difference {:.3f}, p {:.2g}".format(*r) + f", Holm over 4 {run:.2g}")
Path("results/lfp_withcc.txt").write_text("\n".join(out) + "\n")
print("\n".join(out))
