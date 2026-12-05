#!/usr/bin/env python3
"""Compare natively generated Siemens v3 datasets with the v2->v3 converted ones, version by version.

Equal means: fault.json status and fault_point_ids, tests.tsv rows (name, status, cc, included, locations) in the
same order, source map, and the trace of every included test (decoded, so trace numbering does not matter).

  compare_native_converted.py NATIVE_RESULTS CONVERTED_RESULTS [--csv OUT]
"""
from __future__ import annotations

import argparse
import array
import csv
import json
import struct
import subprocess
import sys
from pathlib import Path


def zcat(path: Path) -> bytes:
    return subprocess.run(["zstd", "-dc", "--long=27", str(path)], check=True, stdout=subprocess.PIPE).stdout


def load(d: Path) -> dict:
    lines = zcat(d / "tests.tsv.zst").decode().split("\n")
    head = lines[0].split("\t")
    tests = [dict(zip(head, l.split("\t"))) for l in lines[1:] if l]
    raw = zcat(d / "traces.bin.zst")
    magic, ver, w, u, total = struct.unpack_from("<4sIIQQ", raw, 0)
    assert magic == b"EFLT" and ver == 3
    lens = struct.unpack_from(f"<{u}Q", raw, 28)
    ids = array.array("H" if w == 2 else "I")
    ids.frombytes(raw[28 + 8 * u:])
    if sys.byteorder != "little":
        ids.byteswap()
    traces, off = [], 0
    for n in lens:
        traces.append(ids[off:off + n].tobytes())
        off += n
    return {"tests": tests, "traces": traces, "fault": json.loads((d / "fault.json").read_text()),
            "manifest": json.loads((d / "manifest.json").read_text()), "smap": zcat(d / "source_map.tsv.zst")}


def compare(a: dict, b: dict) -> dict:
    out: dict = {}
    out["fault_status_eq"] = int(a["fault"]["status"] == b["fault"]["status"])
    out["fault_points_eq"] = int(a["fault"]["fault_point_ids"] == b["fault"]["fault_point_ids"])
    out["source_map_eq"] = int(a["smap"] == b["smap"])
    ta, tb = a["tests"], b["tests"]
    out["tests_native"], out["tests_converted"] = len(ta), len(tb)
    diff = {"name": 0, "status": 0, "cc": 0, "included": 0, "locations": 0, "trace": 0}
    for x, y in zip(ta, tb):
        for k in ("name", "status", "cc", "included", "locations"):
            diff[k] += x[k] != y[k]
        if x["included"] == y["included"] == "1":
            diff["trace"] += a["traces"][int(x["trace_index"])] != b["traces"][int(y["trace_index"])]
    for k, v in diff.items():
        out[f"diff_{k}"] = v
    ca, cb = a["manifest"]["counts"], b["manifest"]["counts"]
    out["counts_diff"] = ";".join(f"{k}:{ca.get(k)}/{cb.get(k)}" for k in ca if ca.get(k) != cb.get(k))
    out["equal"] = int(all(out[k] for k in ("fault_status_eq", "fault_points_eq", "source_map_eq"))
                       and len(ta) == len(tb) and not any(diff.values()))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("native", type=Path)
    ap.add_argument("converted", type=Path)
    ap.add_argument("--csv", type=Path)
    args = ap.parse_args()
    rows = []
    for mc in sorted(args.converted.glob("siemens/*/v*/*/manifest.json")):
        d = mc.parent
        rel = d.relative_to(args.converted)
        n = args.native / rel
        row = {"version": f"{rel.parts[1]}/{rel.parts[2]}"}
        if not (n / "manifest.json").is_file():
            row["equal"] = 0
            row["missing_native"] = 1
        else:
            row.update(compare(load(n), load(d)))
        rows.append(row)
    keys = list(dict.fromkeys(k for r in rows for k in r))
    if args.csv:
        with open(args.csv, "w", newline="") as fh:
            w = csv.DictWriter(fh, keys)
            w.writeheader()
            w.writerows(rows)
    for r in rows:
        if not r.get("equal"):
            print({k: v for k, v in r.items() if v not in (0, "", None) or k == "version"})
    print(f"{len(rows)} versions compared, {sum(r.get('equal', 0) for r in rows)} equal")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
