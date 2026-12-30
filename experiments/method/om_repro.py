"""Recompute LFP-R, LFP-R-noname and LFP (retrained) on the omission bugs from the trace features and compare with the shipped per-bug results.
The labels come from results/omission/labels.json, so no patches are needed (om_labels.py derives them from the patches).
usage: om_repro.py check [jobs]   needs work/method/features_v3new and features_fresh, work/traces and D4J_PROJECTS (see README)
       om_repro.py quick          only the tables and hypothesis tests, from the shipped per-bug results
       om_repro.py labels         write labels.json from the evaluation inputs (already done)"""
import json
import sys
from multiprocessing import get_context
from pathlib import Path

import numpy as np
import pandas as pd

import harness as H
import lfpx_eval as V
import om_eval as E
import om_labels as O

LAB = E.RES / "labels.json"


def labels():
    P = pd.read_csv(E.RES / "population.csv")
    out = {w: {} for w in E.SETS}
    for w, b in P[P.status == "ok"][["set", "bug"]].itertuples(index=False):
        prj, v = b.split("-")
        out[w][b] = H.load(E.FEAT / "defects4j" / prj / f"v{v}.npz").fault_points.tolist()
    LAB.write_text("{\n" + ",\n".join(f' "{w}": {{\n' + ",\n".join(f'  "{b}": {json.dumps(p)}' for b, p in q.items()) + "\n }" for w, q in out.items()) + "\n}\n")
    print({w: len(q) for w, q in out.items()})


def one(a):
    from lfpx_repro import one as recompute
    w, b, pts = a
    prj, v = b.split("-")
    bug = H.load(H.EP / "work/method" / E.SETS[w][0] / "defects4j" / prj / f"v{v}.npz")
    p = H.EP / "work/method/omission_repro/defects4j" / prj / f"v{v}.npz"
    z = dict(np.load(bug.path))
    z["fault_points"] = np.array(pts, np.int64)
    z["test_cc"] = np.where(bug.passing, O.cc_of(bug, z["fault_points"]).astype(np.int64), -1).astype(z["test_cc"].dtype)
    z["meta"] = np.array(json.dumps({**bug.meta, "label_status": "ok"}))
    p.parent.mkdir(parents=True, exist_ok=True)
    np.savez(p, **z)
    return [(w, *x) for x in recompute(p)]


def check():
    from lfpx_data import FW
    if not FW.exists():
        sys.exit("Set D4J_PROJECTS to framework/projects of a Defects4J checkout: the stack traces of the failing tests are read from there")
    A = [(w, b, p) for w, q in json.loads(LAB.read_text()).items() for b, p in q.items()]
    with get_context("spawn").Pool(int(sys.argv[2]) if len(sys.argv) > 2 else 3, maxtasksperchild=8) as pool:
        X = [x for r in pool.imap_unordered(one, A) for x in r]
    k = ["set", "bug", "method"]
    N = pd.DataFrame(X, columns=k + ["tp", "fp", "fn", "rank"]).set_index(k).sort_index()
    F, R = (pd.read_csv(E.RES / f"perbug_{c}.csv") for c in ("cc", "rank"))
    S = F.merge(R, on=["set", "bug", "project", "method"]).set_index(k)[list(N)]
    S = S[S.index.get_level_values(2).isin(["LFP-R", "LFP-R-noname", "LFP-1, retrained"])].sort_index()
    ok = N.index.equals(S.index) and np.allclose(N.astype(float), S.astype(float), atol=1e-6, equal_nan=True)
    print("OK " if ok else "DIFFERENT", len(N), "rows,", len(A), "bugs")
    sys.exit(not ok)


def quick():
    F, R = (pd.read_csv(E.RES / f"perbug_{c}.csv") for c in ("cc", "rank"))
    for w in E.SETS:
        print("\n".join([f"## excluded bugs of {w}", ""] + V.tables(F[F.set == w], R[R.set == w], E.PRIMARY)))


if __name__ == "__main__":
    {"check": check, "quick": quick, "labels": labels}[sys.argv[1]]()
