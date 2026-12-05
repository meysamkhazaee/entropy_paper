#!/usr/bin/env python3
"""Per-project summary (markdown) of reports/data/d4j_dataset_stats.csv, for reports/phase2_defects4j.md."""
from __future__ import annotations

import csv
import statistics
import sys
from collections import defaultdict
from pathlib import Path

R = Path("/home/meysam/workspace/codes/personal/entropy_paper")
path = Path(sys.argv[1]) if len(sys.argv) > 1 else R / "reports/data/d4j_dataset_stats.csv"
rows = list(csv.DictReader(open(path)))
by = defaultdict(list)
for r in rows:
    by[r["project"]].append(r)
by["All"] = rows


def num(r, k):
    return float(r[k]) if r.get(k) not in (None, "") else 0.0


print("| Project | bugs | datasets | ok / partial / unavailable | F == trigger | tests (median) | included | failing | CC tests | bugs with CC>0 | fault points (median) | events | max trace | size MB | wall h | cc / loc. mismatches |")
print("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for p, rs in by.items():
    ok = [r for r in rs if r["dataset"] == "ok"]
    st = defaultdict(int)
    for r in ok:
        st[r["fault_status"]] += 1
    print(f"| {p} | {len(rs)} | {len(ok)} | {st['ok']} / {st['partial']} / {st['unavailable']} | "
          f"{sum(r['f_eq_trigger'] == '1' for r in ok)} | {int(sum(num(r, 'tests') for r in ok))} ({statistics.median([num(r, 'tests') for r in ok]) if ok else 0:.0f}) | "
          f"{int(sum(num(r, 'included') for r in ok))} | {int(sum(num(r, 'failing') for r in ok))} | {int(sum(num(r, 'cc') for r in ok))} | "
          f"{sum(num(r, 'cc') > 0 for r in ok)} | {statistics.median([num(r, 'fault_points') for r in ok]) if ok else 0:.0f} | "
          f"{sum(num(r, 'events') for r in ok) / 1e9:.2f}e9 | {max([num(r, 'max_len') for r in ok] or [0]) / 1e6:.0f}M | "
          f"{sum(num(r, 'size_bytes') for r in ok) / 2**20:.0f} | {sum(num(r, 'wall_s') for r in ok) / 3600:.2f} | "
          f"{int(sum(num(r, 'cc_mismatch') for r in ok))} / {int(sum(num(r, 'locations_mismatch') for r in ok))} |")
