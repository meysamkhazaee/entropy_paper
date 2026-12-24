"""Freeze LFP-R and its controls on all development bugs (Dev, V1-test, V2-fresh, BugsInPy) -> lfpx_frozen.json, work/method/lfpx/direct_frozen.pkl
usage: lfpx_freeze.py"""
import json
import pickle

import numpy as np

import lfp as L
import lfpx as M
import lfpx_base as B

CTX = ("one_fail", "tc_none", "st_none", "log_n", "log_P", "log_F")
NAMEF = ("nm_", "nx_")


def columns(N):
    full = [n for n in N if n not in CTX and not n.startswith("r_")]
    return {"full": full, "noname": [n for n in full if not n.startswith(NAMEF)], "lfp1": [n for n in N[:32] if not n.startswith("o_")]}


def main():
    D = M.load()
    for d in D:
        d["key"] = (d["bug"], d["set"])
    N = D[0]["names"]
    C = columns(N)
    out = dict(trained_on=f"{len(D)} bugs of {len({d['project'] for d in D})} projects", models={})
    for name, cols, kw in (("location", "full", dict(l2=.03, kappa=0)), ("reach", "full", dict(l2=.03, kappa=1)), ("location-noname", "noname", dict(l2=.03, kappa=0)),
                           ("reach-noname", "noname", dict(l2=.03, kappa=1)), ("lfp1", "lfp1", dict(l2=.1, kappa=0))):
        f = M.fit_logit(D, [N.index(n) for n in C[cols]], **kw)
        out["models"][name] = dict(features=C[cols], w=f.w.tolist(), mean=f.mu.tolist(), sd=f.sd.tolist(), **kw)
        print(name, len(C[cols]), "features", flush=True)
    # thresholds of the rules that need one: from the leave-one-project-out scores (pooled + per-bug F1, as for LFP)
    out["tau"] = {}
    for name, oof in (("lfp1", "logit-LFP"), ("reach", "full@.03k1")):
        S = pickle.load(open(M.OUT / f"oof_{oof}.pkl", "rb"))
        A = np.array([[M.conf(d, M.probs(d, M.mass(d, M.softmax(S[d["key"]]))) >= t) for t in L.TAUS] for d in D], float)
        out["tau"][name] = pick(A)
    X = {}
    R = {}
    for nn in ("", "-noname"):
        P = pickle.load(open(M.OUT / f"direct_gbm{nn}.pkl", "rb"))[0]
        out["tau"]["direct" + nn] = pick(np.array([[M.conf(d, P[d["key"]] >= t) for t in L.TAUS] for d in D], float))
        X = {d["key"]: B.test_features(d, bool(nn)) for d in D}
        R["direct" + nn] = B.fit_model(D, X, "gbm")
    pickle.dump(R, open(M.OUT / "direct_frozen.pkl", "wb"))
    open("lfpx_frozen.json", "w").write(json.dumps(out, indent=1) + "\n")
    print(out["trained_on"], out["tau"])


def pick(A):
    f = np.where(A.sum(2) == 0, 1., 2 * A[..., 0] / np.maximum(2 * A[..., 0] + A[..., 1] + A[..., 2], 1)).mean(0)
    t = A.sum(0)
    return float(L.TAUS[int(np.argmax(2 * t[:, 0] / (2 * t[:, 0] + t[:, 1] + t[:, 2]) + f))])


if __name__ == "__main__":
    main()
