"""Post hoc, descriptive: omission bugs by number of CC tests, and V3-new with V3-omission taken together (225 bugs of four unseen projects).
Uses only the stored per-bug results. usage: om_posthoc.py   -> results/omission/posthoc.txt"""
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import wilcoxon

from lfpx_eval import ci

F, R = (pd.read_csv(f"results/omission/perbug_{k}.csv") for k in ("cc", "rank"))
F3, R3 = (pd.read_csv(f"results/lfpx_v3new/perbug_{k}.csv") for k in ("cc", "rank"))
out = []
for s in ("v3new", "fresh"):
    f = F[F.set == s]
    g = pd.cut(f.n_cc, [-1, 0, 10, 100, 1e9], labels=["0", "1-10", "11-100", ">100"])
    t = f.assign(n=g).pivot_table(index="n", columns="method", values="f1", observed=True)[["LFP-R", "LFP-R-noname", "LFP-1, retrained", "direct", "FPCC", "TriCoCo"]]
    t["bugs"] = f[f.method == "LFP-R"].groupby(g[f.method == "LFP-R"], observed=True).size()
    out += [f"excluded bugs of {s}: per-bug F1 by number of CC tests", t.round(2).to_markdown(), ""]
A = pd.concat([F3, F[F.set == "v3new"]]).pivot(index="bug", columns="method", values="f1")
Q = pd.concat([R3, R[R.set == "v3new"]]).pivot(index="bug", columns="method", values="rank").dropna()
out += [f"V3-new and V3-omission together, {len(A)} bugs, uncorrected"]
for a, b in (("LFP-R", "TriCoCo"), ("LFP-R", "FPCC"), ("LFP-R", "direct"), ("LFP-R", "LFP-1, retrained"), ("LFP-R-noname", "TriCoCo"), ("LFP-R-noname", "FPCC")):
    u = (A[a] - A[b]).to_numpy()
    lo, hi = ci(u)
    out += [f"F1 {a} vs {b}: {A[a].mean():.3f} {A[b].mean():.3f} {u.mean():+.3f} [{lo:+.3f}, {hi:+.3f}] {(u > 1e-12).sum()}/{(u < -1e-12).sum()} p {wilcoxon(u).pvalue:.2g}"]
for a, b in (("LFP-R", "LFP-1, retrained"), ("LFP-R", "Ochiai"), ("LFP-R-noname", "Ochiai")):
    u = np.log(Q[a] / Q[b]).to_numpy()
    lo, hi = np.exp(ci(u))
    out += [f"rank {a} vs {b}: x{np.exp(u.mean()):.2f} [{lo:.2f}, {hi:.2f}] {(u < -1e-12).sum()}/{(u > 1e-12).sum()} p {wilcoxon(u).pvalue:.2g}"]
Path("results/omission/posthoc.txt").write_text("\n".join(out) + "\n")
print("\n".join(out))
