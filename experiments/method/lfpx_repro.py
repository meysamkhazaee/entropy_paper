"""Recompute LFP-R, LFP-R-noname and LFP (retrained) on V3-new from the trace features and compare with the shipped per-bug results.
usage: lfpx_repro.py check [jobs]   needs work/method/features_v3new, work/traces and D4J_PROJECTS (see README)
       lfpx_repro.py quick          only the tables and hypothesis tests, from the shipped per-bug results"""
import json
import sys
from multiprocessing import get_context

import numpy as np
import pandas as pd

import lfpx as M
import lfpx_eval as V

F, R = (pd.read_csv(V.RES / f"perbug_{k}.csv") for k in ("cc", "rank"))


def one(p):
    from lfp_build_test import safe
    from lfpx_data import compact
    import lfp as L
    Z = json.load(open("lfpx_frozen.json"))
    d = safe(p)
    if d is None or isinstance(d, tuple):
        return []
    d = compact(d)
    pi = {k: M.softmax(V.score(d, m)) for k, m in Z["models"].items()}
    S = {"LFP-R": M.bayes_set(d, M.mass(d, pi["reach"]))[0], "LFP-R-noname": M.bayes_set(d, M.mass(d, pi["reach-noname"]))[0],
         "LFP-1, retrained": M.probs(d, M.mass(d, pi["lfp1"])) >= Z["tau"]["lfp1"]}
    r = {"LFP-R": "location", "LFP-R-noname": "location-noname", "LFP-1, retrained": "lfp1"}
    return [(d["bug"], m, *M.conf(d, s), L.first_rank(d, pi[r[m]])) for m, s in S.items()]


def check():
    from lfpx_data import FW
    if not FW.exists():
        sys.exit("Set D4J_PROJECTS to framework/projects of a Defects4J checkout: the stack traces of the failing tests are read from there")
    P = sorted((V.H.EP / "work/method/features_v3new").glob("*/*/v*.npz"), key=lambda p: p.stat().st_size)
    with get_context("spawn").Pool(int(sys.argv[2]) if len(sys.argv) > 2 else 3, maxtasksperchild=8) as pool:
        X = [x for q in pool.imap_unordered(one, P) for x in q]
    N = pd.DataFrame(X, columns=["bug", "method", "tp", "fp", "fn", "rank"]).set_index(["bug", "method"]).sort_index()
    O = F.merge(R, on=["bug", "project", "method"]).set_index(["bug", "method"])[list(N)]
    O = O[O.index.get_level_values(1).isin(["LFP-R", "LFP-R-noname", "LFP-1, retrained"])].sort_index()
    ok = N.index.equals(O.index) and np.allclose(N.astype(float), O.astype(float), atol=1e-6)
    print("OK " if ok else "DIFFERENT", len(N), "rows,", N.index.get_level_values(0).nunique(), "bugs")
    sys.exit(not ok)


if __name__ == "__main__":
    check() if sys.argv[1] == "check" else print("\n".join(V.tables(F, R)))
