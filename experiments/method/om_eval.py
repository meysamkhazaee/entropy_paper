"""Frozen evaluation of LFP-R on omission faults (paper/preregistration_omission.md). The bugs are those excluded from V3-new and V2-fresh because their
fix only adds code; labels from om_labels.py. Models, thresholds and metrics are those of lfpx_eval.py, unchanged.

usage: om_eval.py build [jobs]    relabelled copies of the trace features and method inputs (prints counts only)
       om_eval.py run             every method, once -> results/omission/
"""
from __future__ import annotations

import csv
import json
import pickle
import sys
from multiprocessing import get_context

import numpy as np
import pandas as pd

import baselines as BL
import harness as H
import lfp as L
import lfpx as M
import lfpx_eval as V
import om_labels as O
from lfp_build_test import safe
from lfpx_data import OUT, compact

SETS = {"v3new": ("features_v3new", "results/v3new_excluded.csv"), "fresh": ("features_fresh", "results/lfp_fresh/excluded.csv")}
FEAT, RES = H.EP / "work/method/features_omission", V.Path("results/omission")
PRIMARY = [("LFP-R", "TriCoCo", "f1"), ("LFP-R", "FPCC", "f1"), ("LFP-R", "direct", "f1"), ("LFP-R", "LFP-1, retrained", "f1"),
           ("LFP-R", "Ochiai", "rank"), ("LFP-R", "LFP-1, retrained", "rank"), ("LFP-R-noname", "Ochiai", "rank")]


def one(a):
    which, key = a
    prj, b = key.split("-")
    src = H.EP / "work/method" / SETS[which][0] / "defects4j" / prj / f"v{b}.npz"
    bug = H.load(src)
    if not bug.failing.any():
        return which, key, "no failing test"
    pts, notes = O.label(bug, O.insertions(prj, b))
    if not len(pts):
        return which, key, "no label: " + (", ".join(sorted(set(notes))) or "no inserted code")
    p, f = FEAT / "defects4j" / prj / f"v{b}.npz", OUT / "omission" / which / f"{key}.pkl"
    if not p.exists():
        z = dict(np.load(src))
        cc = O.cc_of(bug, pts)
        z["test_cc"] = np.where(bug.passing, cc.astype(np.int64), -1).astype(z["test_cc"].dtype)
        z["fault_points"] = pts
        z["meta"] = np.array(json.dumps({**bug.meta, "label_status": "partial" if notes else "ok", "label_source": "om_labels.py"}))
        p.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(p.with_suffix(".tmp.npz"), **z)
        p.with_suffix(".tmp.npz").rename(p)
    if not f.exists():
        d = safe(p)
        if d is None or isinstance(d, tuple):
            return which, key, "not eligible" if d is None else "failing tests cover no candidate point"
        c = compact(d)
        c["spectra"] = {n: L.conf(d, np.asarray(q[0] if isinstance(q, tuple) else q).astype(bool) & d["pas"])
                        for n in ("all_pass", "tech1", "tech2", "cov_sim") for q in [BL.BASELINES[n](H.load(p))]}
        c["dstar_rank"] = d["fl0"]["dstar2"]["first"] if d["fl0"] else np.nan
        f.parent.mkdir(parents=True, exist_ok=True)
        pickle.dump(c, open(f.with_suffix(".tmp"), "wb"), protocol=4)
        f.with_suffix(".tmp").rename(f)
    return which, key, "ok"


def build():
    todo = [(w, r["bug"]) for w, (_, x) in SETS.items() for r in csv.DictReader(open(x))]
    with get_context("spawn").Pool(int(sys.argv[2]) if len(sys.argv) > 2 else 3, maxtasksperchild=4) as pool:
        R = sorted(pool.imap_unordered(one, todo))
    D = pd.DataFrame(R, columns=["set", "bug", "status"])
    RES.mkdir(parents=True, exist_ok=True)
    D.to_csv(RES / "population.csv", index=False)
    print(D.groupby(["set", "status"]).size())


def run():
    Z, OLD = json.load(open("lfpx_frozen.json")), json.load(open("lfp_frozen.json"))
    DIR = pickle.load(open(OUT / "direct_frozen.pkl", "rb"))
    txt, FF, RR = ["# LFP-R, frozen, on omission faults", ""], [], []
    for w, title in (("v3new", "Primary: excluded bugs of V3-new (unseen projects)"), ("fresh", "Secondary: excluded bugs of V2-fresh (other bugs of these projects are training data)")):
        F, R = [], []
        for f in sorted((OUT / "omission" / w).glob("*.pkl")):
            d = pickle.load(open(f, "rb"))
            C, K = V.evaluate(d, Z, OLD, DIR)
            F += [dict(bug=d["bug"], project=d["project"], method=m, tp=c[0], fp=c[1], fn=c[2], f1=M.f1(c), n_cc=int(d["n"][d["lab"]].sum())) for m, c in C.items()]
            R += [dict(bug=d["bug"], project=d["project"], method=m, rank=r) for m, r in K.items()]
        F, R = pd.DataFrame(F), pd.DataFrame(R)
        txt += [f"## {title}", ""] + V.tables(F, R, PRIMARY)
        FF.append(F.assign(set=w)), RR.append(R.assign(set=w))
    pd.concat(FF).to_csv(RES / "perbug_cc.csv", index=False), pd.concat(RR).to_csv(RES / "perbug_rank.csv", index=False)
    (RES / "summary.md").write_text("\n".join(txt))
    print("\n".join(txt))


if __name__ == "__main__":
    {"build": build, "run": run}[sys.argv[1]]()
