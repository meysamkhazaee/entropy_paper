"""Freeze LFP on all Defects4J v1.2 dev bugs -> lfp_frozen.json (weights, standardisation, tau). l2 = 0.1."""
import json
import pickle
import warnings

import numpy as np

import lfp as L
from sota_run import dst

warnings.filterwarnings("ignore")
D = pickle.load(open(L.CACHE / "dev.pkl", "rb"))
N = D[0]["names"]
drop = lambda *p: [i for i in range(len(N)) if not any(N[i].startswith(q) for q in p)]
V = {"LFP": drop("o_"), "LFP-noname": drop("nm_"), "names-only": [i for i in range(len(N)) if N[i].startswith("nm_")]}
out = {"trained_on": f"Defects4J v1.2 dev, {len(D)} bugs", "l2": 0.1, "models": {}}
for n, c in V.items():
    pi = L.fit(D, c, l2=0.1)
    tau = L.pick_tau(D, [L.cc_p(d, pi(d)) for d in D], "both")
    out["models"][n] = dict(features=[N[i] for i in c], mean=pi.mu.tolist(), sd=pi.sd.tolist(),
                            w=pi.net.weight.detach().numpy().ravel().tolist(), tau=float(tau))
    print(n, len(c), "features, tau", tau)
# TriCoCo / EVANS: threshold by the same criterion (pooled + per-bug F1), on the grid of sota_eval plus the LFP grid
GRID = sorted({0.0, 1e-4, 1e-3, 3e-3, 0.01, 0.03, 0.05, 0.99, *map(float, L.TAUS)})
S = [d for d in D if dst(L.H.Path(d["path"])).exists()]
out["sota_tau"] = {"dev_bugs": len(S)}
for n in ("tricoco", "evans"):
    q = [np.load(dst(L.H.Path(d["path"])))[n + "_prob"] for d in S]
    v = [sum(L.f1s([L.conf(d, (x > t) & d["pas"]) for d, x in zip(S, q)])[:2]) for t in GRID]
    out["sota_tau"][n] = GRID[int(np.argmax(v))]
print(out["sota_tau"])
(L.H.Path(__file__).resolve().parent / "lfp_frozen.json").write_text(json.dumps(out, indent=1) + "\n")
