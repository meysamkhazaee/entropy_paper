"""Post hoc: the secondary comparisons of addendum 4 without Closure, the only fresh project that is also in the training data."""
import numpy as np, pandas as pd
from scipy.stats import wilcoxon
from lfp_learned_fresh import boot
d = pd.read_csv("results/lfp_fresh_learned_frozen/perbug.csv.gz")
o = pd.read_csv("results/lfp_fresh_sota/perbug.csv.gz")
o = o[(o.kind == "cc") & o.method.isin(["tricoco"])]
f0 = pd.read_csv("results/lfp_fresh/perbug.csv.gz")
f0 = f0[(f0.kind == "cc") & (f0.method == "FPCC-F1")]
F = pd.concat([d[d.f1.notna()], o, f0]).pivot(index="bug", columns="method", values="f1")
R = np.log(d.pivot(index="bug", columns="method", values="rank"))
C = d.drop_duplicates("bug").set_index("bug").project == "Closure"
for part, keep in (("without Closure", ~C), ("Closure only", C)):
    print(part, int(keep.sum()), "bugs; uncorrected p")
    for a, b in [("LFP", "F+names logit .01"), ("LFP", "F+names logit .1"), ("LFP", "F+names RankSVM"), ("LFP", "F+names MLP"), ("LFP-noname", "F logit .01"), ("LFP-noname", "F logit .1"), ("spectra logit", "F logit .01"), ("LFP-noname", "F+names logit .1")]:
        x = (R.loc[keep[keep].index, a] - R.loc[keep[keep].index, b]).dropna()
        print(f"  FL {a} vs {b}: n={len(x)} better {(x < -1e-12).sum()} worse {(x > 1e-12).sum()} p={wilcoxon(x).pvalue:.3g} ratio {boot(x)}")
    for a, b in [("F+names logit .1", "tricoco"), ("F+names logit .1", "FPCC-F1"), ("F logit .1", "tricoco"), ("F logit .1", "FPCC-F1"), ("LFP", "F+names logit .1"), ("LFP-noname", "F logit .1")]:
        x = F.loc[keep[keep].index, [a, b]].dropna()
        u = x[a] - x[b]
        print(f"  CC {a} vs {b}: n={len(x)} {x[a].mean():.3f} vs {x[b].mean():.3f} better {(u > 0).sum()} worse {(u < 0).sum()} p={wilcoxon(u).pvalue:.3g}")
