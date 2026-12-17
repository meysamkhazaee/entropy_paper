"""Post hoc: the secondary comparisons of addendum 5 without Closure, the only fresh project that is also in the training data."""
import numpy as np, pandas as pd
from scipy.stats import wilcoxon
from lfp_learned_fresh import boot
b = pd.read_csv("results/lfp_fresh_bayes_frozen/perbug.csv.gz")
a = pd.read_csv("results/lfp_fresh_learned_frozen/perbug.csv.gz")
a = a[a.method.isin(["LFP", "LFP-noname", "spectra logit"])]
o = pd.read_csv("results/lfp_fresh_sota/perbug.csv.gz")
A = pd.concat([a, b])
F = pd.concat([A, o[(o.kind == "cc") & (o.method == "tricoco")]]).pivot(index="bug", columns="method", values="f1")
R = np.log(A.pivot(index="bug", columns="method", values="rank"))
C = b.drop_duplicates("bug").set_index("bug").project == "Closure"
for part, keep in (("without Closure", ~C), ("Closure only", C)):
    i = keep[keep].index
    print(part, len(i), "bugs; uncorrected p")
    for x, y in [("LFP", "multi"), ("LFP", "multi tau 0.5"), ("LFP", "single"), ("LFP-noname", "multi"), ("spectra logit", "multi"), ("spectra logit", "single"), ("multi", "tricoco")]:
        z = F.loc[i, [x, y]].dropna()
        u = z[x] - z[y]
        print(f"  CC {x} vs {y}: n={len(z)} {z[x].mean():.3f} vs {z[y].mean():.3f} better {(u > 0).sum()} worse {(u < 0).sum()} p={wilcoxon(u).pvalue:.3g}")
    for x, y in [("LFP", "single"), ("LFP-noname", "single"), ("spectra logit", "single"), ("spectra logit", "multi")]:
        u = (R.loc[i, x] - R.loc[i, y]).dropna()
        print(f"  FL {x} vs {y}: n={len(u)} better {(u < -1e-12).sum()} worse {(u > 1e-12).sum()} p={wilcoxon(u).pvalue:.3g} ratio {boot(u)}")
