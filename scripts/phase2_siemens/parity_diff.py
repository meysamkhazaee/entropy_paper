#!/usr/bin/env python3
"""Characterise Python vs C++ analysis_summary.json differences (N=3, basic)."""
import json
import os
import math
import sys
from pathlib import Path

# Experiment work dir: $W, default <umbrella repo>/work/siemens
W = Path(os.environ.get("W") or Path(__file__).resolve().parents[2] / "work" / "siemens")
par = json.loads((W / "logs" / "python_cpp_parity_tcas_schedule.json").read_text())


def walk(a, b, path, diffs):
    if type(a) != type(b) and not (isinstance(a, (int, float)) and isinstance(b, (int, float))):
        diffs.append((path, "type", repr(a)[:80], repr(b)[:80]))
        return
    if isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                diffs.append((f"{path}.{k}", "missing", k in a, k in b))
            else:
                walk(a[k], b[k], f"{path}.{k}", diffs)
    elif isinstance(a, list):
        if len(a) != len(b):
            diffs.append((path, "len", len(a), len(b)))
        for i, (x, y) in enumerate(zip(a, b)):
            walk(x, y, f"{path}[{i}]", diffs)
    elif isinstance(a, float) or isinstance(b, float):
        if a != b:
            rel = abs(a - b) / max(abs(a), abs(b), 1e-300)
            diffs.append((path, "float", a, b, rel))
    elif a != b:
        diffs.append((path, "value", repr(a)[:80], repr(b)[:80]))


summary = []
for rec in par["records"]:
    if rec["equal"]:
        continue
    py = json.loads(Path(rec["python_summary"]).read_text())
    cp = json.loads(Path(rec["cpp_summary"]).read_text())
    py.pop("input", None); cp.pop("input", None)
    diffs = []
    walk(py, cp, "", diffs)
    floats = [d for d in diffs if d[1] == "float"]
    others = [d for d in diffs if d[1] != "float"]
    maxrel = max((d[4] for d in floats), default=0.0)
    same_cc = py.get("detected_cc") == cp.get("detected_cc")
    same_best = py.get("best_target") == cp.get("best_target")
    summary.append((rec["dataset"], len(floats), maxrel, len(others), same_cc, same_best))
    if "-v" in sys.argv:
        print(rec["dataset"], others[:5], floats[:3])
print("| Dataset | float diffs | max rel. diff | non-float diffs | detected_cc equal | best_target equal |")
print("|---|---|---|---|---|---|")
for row in summary:
    print(f"| {row[0]} | {row[1]} | {row[2]:.2e} | {row[3]} | {row[4]} | {row[5]} |")
