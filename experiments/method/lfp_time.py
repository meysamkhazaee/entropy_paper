"""Run time of LFP per bug on one core (v1.2 test bugs, random sample; no accuracy is computed).
usage: lfp_time.py [N]   -> results/lfp_runtime.txt. Excludes running the instrumented tests and parsing the traces into .npz (shared by all methods)."""
import os
os.environ.update(OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")
import json, sys, time
from pathlib import Path
import numpy as np
import final as FN, harness as H, lfp as L
from lfp_eval import FZ

real = L.order_features
spent = [0.0]
def timed(bug, ids):
    t = time.perf_counter(); r = real(bug, ids); spent[0] += time.perf_counter() - t
    return r
L.order_features = timed
P = FN.paths("test"); P = [P[i] for i in np.random.default_rng(0).permutation(len(P))]
N = int(sys.argv[1]) if len(sys.argv) > 1 else 40
rows, t0 = [], time.time()
for p in P:
    if len(rows) == N or time.time() - t0 > 240: break
    t = time.perf_counter(); bug = H.load(p); a = time.perf_counter() - t
    if not bug.cc_eligible or bug.key == "Mockito-15": continue
    spent[0] = 0; t = time.perf_counter(); ids, X, names = L.features(bug); f = time.perf_counter() - t - spent[0]
    m = FZ["LFP"]; C = bug.cov_pt[:, ids].tocsr()
    t = time.perf_counter()
    s = ((X[:, [names.index(n) for n in m["features"]]] - np.array(m["mean"])) / np.array(m["sd"])) @ np.array(m["w"])
    s = np.exp(s - s.max()); s /= s.sum(); (C @ s)[bug.trace] >= m["tau"]; np.bincount(bug.pt_line[ids], weights=s)
    rows.append((bug.key, len(ids), len(bug.status), a, f, spent[0], time.perf_counter() - t))
Z = np.array([r[1:] for r in rows], float)
out = [f"{len(rows)} bugs, one core; seconds: median / 90th percentile / max"]
for n, c in (("load inputs", 2), ("features without order (LFP)", 3), ("order features (LFP-noname only)", 4), ("posterior, CC decision, line ranking", 5)):
    out.append(f"{n}: {np.median(Z[:, c]):.3f} / {np.quantile(Z[:, c], .9):.3f} / {Z[:, c].max():.3f}")
out += ["", "bug points tests load features order scoring"] + [" ".join([r[0], str(r[1]), str(r[2])] + [f"{x:.3f}" for x in r[3:]]) for r in rows]
Path("results/lfp_runtime.txt").write_text("\n".join(out) + "\n"); print("\n".join(out[:5]))
