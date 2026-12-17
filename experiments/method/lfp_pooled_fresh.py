"""Post hoc description of the recorded fresh results: how uncertain and how concentrated is pooled CC F1? Nothing is tuned here."""
import numpy as np, pandas as pd
d = pd.read_csv("results/lfp_fresh/perbug.csv.gz")
d = d[d.kind == "cc"]
T = {m: g.set_index("bug")[["tp", "fp", "fn"]].astype(float) for m, g in d.groupby("method", sort=False)}
idx = T["LFP"].index
T = {m: t.loc[idx].to_numpy() for m, t in T.items()}
B = np.random.default_rng(0).integers(0, len(idx), (10000, len(idx)))
f = lambda t, b: 2 * t[b, 0].sum(-1) / (2 * t[b, 0] + t[b, 1] + t[b, 2]).sum(-1)
a = np.arange(len(idx))
print(len(idx), "bugs; pooled F1 with 95% bootstrap interval over bugs")
for m, t in T.items():
    print(f"  {m:12} {f(t, a):.3f} [{np.quantile(f(t, B), .025):.3f}, {np.quantile(f(t, B), .975):.3f}]")
for m in ("LFP", "LFP-noname"):
    for o in ("all_pass", "cov_sim", "tech2", "FPCC-F1"):
        x = f(T[m], B) - f(T[o], B)
        print(f"  {m} - {o}: {f(T[m], a) - f(T[o], a):+.3f} [{np.quantile(x, .025):+.3f}, {np.quantile(x, .975):+.3f}]")
ncc = T["LFP"][:, 0] + T["LFP"][:, 2]
o = np.argsort(-ncc)
print("share of all CC tests in the 5 / 10 / 20 bugs with most CC tests:", *(f"{ncc[o[:k]].sum() / ncc.sum():.0%}" for k in (5, 10, 20)))
t = T["LFP"]
e = np.argsort(-(t[:, 1] + t[:, 2]))[:10]
print("LFP, bugs with most errors (tp fp fn):", "; ".join(f"{idx[i]} {t[i].astype(int).tolist()}" for i in e))
for k in (5, 10, 20):
    print(f"without the {k} bugs with most CC tests:", {m: round(float(f(x, o[k:])), 3) for m, x in T.items()})
