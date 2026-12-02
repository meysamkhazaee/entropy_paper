#!/usr/bin/env python3
"""Compare a regenerated Siemens efl-dataset-v2 tree with an earlier one.

Per version: are (test_id, status, path) identical, did fault_predicate_ids /
the cc column change, and the new fault_mapping rule. Writes a CSV and prints
a summary. Usage: diff_regenerated.py OLD_RESULTS NEW_RESULTS OUT_CSV
"""
from __future__ import annotations

import csv
import gzip
import json
import sys
from collections import Counter
from pathlib import Path


def _traces(path: Path):
    rows = {}
    cc = 0
    with gzip.open(path, "rt", encoding="utf-8") as f:
        f.readline()
        for line in f:
            tid, status, c, trace = line.rstrip("\n").split("\t")
            rows[tid] = (status, trace)
            cc += c == "1"
    return rows, cc


def main() -> int:
    old_root, new_root, out = map(Path, sys.argv[1:4])
    out_rows = []
    for new_ds in sorted(new_root.glob("*/v*/full"), key=lambda p: (p.parent.parent.name, int(p.parent.name[1:]))):
        prog, ver = new_ds.parent.parent.name, new_ds.parent.name
        old_ds = old_root / prog / ver / "full"
        new_t, new_cc = _traces(new_ds / "traces.tsv.gz")
        old_t, old_cc = _traces(old_ds / "traces.tsv.gz")
        ns = json.loads((new_ds / "summary.json").read_text())
        os_ = json.loads((old_ds / "summary.json").read_text())
        same_map = (new_ds / "source_map.csv").read_bytes() == (old_ds / "source_map.csv").read_bytes()
        out_rows.append({
            "program": prog,
            "version": ver,
            "traces_status_path_identical": int(new_t == old_t),
            "source_map_identical": int(same_map),
            "n_fail": sum(s == "F" for s, _ in new_t.values()),
            "old_fault_ids": " ".join(map(str, os_.get("fault_predicate_ids", []))),
            "new_fault_ids": " ".join(map(str, ns.get("fault_predicate_ids", []))),
            "fault_ids_changed": int(os_.get("fault_predicate_ids") != ns.get("fault_predicate_ids")),
            "fault_mapping": ns.get("fault_mapping"),
            "old_cc": old_cc,
            "new_cc": new_cc,
        })
    with out.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out_rows[0]))
        w.writeheader()
        w.writerows(out_rows)
    n = len(out_rows)
    print(f"versions: {n}")
    print(f"traces (test_id,status,path) identical: {sum(r['traces_status_path_identical'] for r in out_rows)}/{n}")
    print(f"source_map identical: {sum(r['source_map_identical'] for r in out_rows)}/{n}")
    print(f"fault_predicate_ids changed: {sum(r['fault_ids_changed'] for r in out_rows)}/{n}")
    print(f"cc column changed: {sum(r['old_cc'] != r['new_cc'] for r in out_rows)}/{n}")
    print(f"total CC (passing tests): {sum(r['old_cc'] for r in out_rows)} -> {sum(r['new_cc'] for r in out_rows)}")
    print("fault_mapping: " + ", ".join(f"{k}={v}" for k, v in sorted(Counter(r['fault_mapping'] for r in out_rows).items())))
    return 0


if __name__ == "__main__":
    sys.exit(main())
