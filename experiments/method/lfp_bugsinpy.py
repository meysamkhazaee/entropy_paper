"""Third held-out set, BugsInPy (paper/preregistration_bugsinpy.md): features and LFP inputs. No method output is printed.
usage: lfp_bugsinpy.py   -> work/method/features_bugsinpy, work/method/lfp/bugsinpy.pkl, results/bugsinpy_excluded.csv
then:  lfp_eval.py run bugsinpy [--sota]   (frozen models, once)"""
import csv
import json
import pickle
from concurrent.futures import ProcessPoolExecutor

import extract as X
import harness as H
import lfp as L
from lfp_build_test import safe

SRC, OUT = H.EP / "work" / "bugsinpy", H.EP / "work" / "method" / "features_bugsinpy"


def ext(p):
    return X.extract(p, OUT, ())


def main():
    ds = sorted(p.parent for p in SRC.glob("results/*/v*/relevant/manifest.json"))
    with ProcessPoolExecutor(4) as ex:
        ps = list(ex.map(ext, ds)) or sorted(OUT.glob("bugsinpy/*/v*.npz"))     # replication package: features only
        R = list(ex.map(safe, ps))
    D, rows = [], []
    for p, r in zip(ps, R):
        k = f"{p.parent.name}-{p.stem[1:]}"
        if r is None:
            c = SRC / "bugs" / p.parent.name / p.stem[1:] / "counts.json"
            rows.append((k, "no fault label: " + (json.loads(c.read_text())["reason"] if c.exists() else "")))
        elif isinstance(r, tuple):
            rows.append((k, "failing tests cover no candidate point"))
        else:
            D.append(r)
    rows += [("-".join(f.parts[-3:-1]), f.read_text()) for f in SRC.glob("bugs/*/*/failed.txt")]
    L.CACHE.mkdir(parents=True, exist_ok=True)
    pickle.dump(D, open(L.CACHE / "bugsinpy.pkl", "wb"), protocol=4)
    if not ds:
        return print(len(ps), "feature files;", len(D), "eligible bugs")
    with open(H.EP / "experiments" / "method" / "results" / "bugsinpy_excluded.csv", "w", newline="") as fh:
        csv.writer(fh).writerows([("bug", "reason")] + sorted(rows))
    print(len(ds), "datasets;", len(D), "eligible bugs;", len(rows), "excluded")


if __name__ == "__main__":
    main()
