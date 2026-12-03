"""Post-hoc check (no tuning): FL effect of the untrained rule 'CC = passing test that executes
every predicate executed by all failing tests' (core_all). -> results/cc_baselines/core_all_fl.csv"""
import _threads  # noqa: F401
import numpy as np
import pandas as pd

from common import EXCLUDED, FORMULAS, RESULTS, cliffs_delta, load_version, sbfl, version_dirs
from selective import TREATS, all_ranks, treat_weights, wilcoxon

rows, fault_in_core = [], 0
vers = [p for p in version_dirs() if p not in EXCLUDED]
for prog, ver in vers:
    v = load_version(prog, ver)
    cov, pas = v.cov > 0, ~v.failed
    core = cov[v.failed].all(0)
    pred = pas & cov[:, core].all(1)
    fault_in_core += bool((core & v.fault_mask).any())
    for f in FORMULAS:
        row = {"prog": prog, "ver": ver, "formula": f, "applied": pred.any()}
        for t in ("raw",) + TREATS:
            fw, pw = treat_weights(v.failed, pred, t)
            row[t] = all_ranks(sbfl(v.cov, fw, pw, f), v.fault_mask)[0]
        rows.append(row)
d = pd.DataFrame(rows)
out = []
for f, g in d.groupby("formula"):
    for t in TREATS:
        pl, p2 = wilcoxon(g[t].values, g.raw.values)
        out.append({"formula": f, "treatment": t, "n": len(g), "MFR_raw": g.raw.mean(), "MFR": g[t].mean(),
                    "Top1_raw": (g.raw <= 1).mean(), "Top1": (g[t] <= 1).mean(),
                    "Top5_raw": (g.raw <= 5).mean(), "Top5": (g[t] <= 5).mean(),
                    "better": (g[t] < g.raw).sum(), "worse": (g[t] > g.raw).sum(), "p_two": p2,
                    "p_two_bonf12": min(1, 12 * p2), "cliffs": cliffs_delta(g[t], g.raw), "coverage": g.applied.mean()})
out = pd.DataFrame(out)
out["versions_with_fault_in_core"] = fault_in_core
out.to_csv(RESULTS / "cc_baselines/core_all_fl.csv", index=False, float_format="%.4g")
pd.set_option("display.width", 250)
print(out.to_string())
