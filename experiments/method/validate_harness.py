"""Independent check of the harness on small datasets: recompute per-test line coverage and DStar/Ochiai
first-faulty ranks in pure Python from the efl reference v3 reader (hash-checked) and compare.
usage: validate_harness.py DATASET_DIR FEATURE_NPZ [...pairs]"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "efl/efl/python/src"))
from efl.dataset_v3 import Dataset  # noqa: E402

import harness as H  # noqa: E402


def brute(ds: Dataset):
    lines = {i + 1: (row[1], int(row[2])) for i, row in enumerate(ds.source_map)}
    cov = []
    for t, tr in ds.expanded():
        cov.append((t.status == "T", {lines[i] for i in set(tr)}))
    F = sum(1 for p, _ in cov if not p)
    P = len(cov) - F
    ef, ep = {}, {}
    for p, c in cov:
        for l in c:
            (ep if p else ef)[l] = (ep if p else ef).get(l, 0) + 1
    cand = set(ef) | set(ep)
    faulty = {lines[int(i)] for i in ds.fault["fault_point_ids"]} & cand
    out = {}
    for name in ("dstar2", "ochiai"):
        sc = {}
        for l in cand:
            a, b = ef.get(l, 0), ep.get(l, 0)
            if name == "dstar2":
                d = b + F - a
                sc[l] = (math.inf if a > 0 else 0.0) if d == 0 else a * a / d
            else:
                sc[l] = a / math.sqrt(F * (a + b)) if a else 0.0
        vals = list(sc.values())
        best = math.inf
        for l in faulty:
            gt = sum(1 for v in vals if v > sc[l])
            eq = sum(1 for v in vals if v == sc[l])
            best = min(best, gt + (eq + 1) / 2)
        out[name] = (best, len(cand))
    return out


def main(args):
    bad = 0
    for d, f in zip(args[::2], args[1::2]):
        ds = Dataset(Path(d))
        b = brute(ds)
        h = H.fl(H.load(Path(f)), formulas=("dstar2", "ochiai"))
        for name in b:
            got = (h[name]["first"], h[name]["n"]) if h else None
            ok = got is not None and abs(got[0] - b[name][0]) < 1e-9 and got[1] == b[name][1]
            bad += not ok
            print(f"{'OK ' if ok else 'BAD'} {d.split('results/')[-1]} {name} brute={b[name]} harness={got}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
