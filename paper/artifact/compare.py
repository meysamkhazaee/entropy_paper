"""Compare reproduced per-bug results (or weights) with the shipped ones. usage: compare.py RESULT_DIR... | compare.py --weights"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

R = Path(__file__).resolve().parent
bad = False
if sys.argv[1] == "--weights":
    a, b = (json.loads((R / "work/method/lfp" / f"lfp_frozen_{k}.json").read_text())["models"] for k in ("shipped", "new"))
    for m in a:
        d = np.abs(np.array(a[m]["w"]) - np.array(b[m]["w"])).max()
        ok = d < 1e-3 and a[m]["tau"] == b[m]["tau"] and a[m]["features"] == b[m]["features"]
        bad |= not ok
        print("OK " if ok else "DIFFERENT", m, f"largest weight difference {d:.2g}, tau {a[m]['tau']} / {b[m]['tau']}")
else:
    for n in sys.argv[1:]:
        a, b = (pd.read_csv(p / n / "perbug.csv.gz") for p in (R / "expected", R / "experiments/method/results"))
        same = a.shape == b.shape and list(a.columns) == list(b.columns)
        if same:
            num = a.select_dtypes("number").columns
            k = [c for c in a.columns if c not in num]
            a, b = a.sort_values(k).reset_index(drop=True), b.sort_values(k).reset_index(drop=True)
            same = a[k].equals(b[k]) and np.allclose(a[num], b[num], atol=1e-6, equal_nan=True)
        bad |= not same
        print("OK " if same else "DIFFERENT", n, f"{len(a)} rows")
sys.exit(bad)
