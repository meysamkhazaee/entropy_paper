"""Post hoc for RQ3 on the fresh set: is the equivalence of route B only due to bugs whose rank the CC step does not change? All settings, uncorrected."""
import numpy as np, pandas as pd
from scipy.stats import wilcoxon
from lfp_rq3_fresh import boot
T = pd.read_csv("results/lfp_fresh_rq3_frozen/perbug.csv.gz", index_col="bug").drop(columns="project")
rows = []
for m in T:
    if "learned" not in m and "oracle-" not in m:
        continue
    z = np.log(T[[m.split(" >")[0] + " direct", m]].dropna())
    u = z.iloc[:, 0] - z.iloc[:, 1]
    c = u[u.abs() > 1e-12]
    f = lambda x: "{:.3f} [{:.3f}, {:.3f}]".format(*boot(x))
    rows.append({"two steps": m, "bugs": len(u), "rank changed": len(c), "ratio, all": f(u), "ratio, changed only": f(c), "p": wilcoxon(u).pvalue})
print("ratio: rank(direct) / rank(two steps), geometric mean, below 1 = direct better\n\n" + pd.DataFrame(rows).round(4).to_markdown(index=False))
