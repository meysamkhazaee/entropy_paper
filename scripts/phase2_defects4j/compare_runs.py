#!/usr/bin/env python3
"""Compare two runs of the same bugs (run 1 metadata copy vs current results): fault.json, per-test
status/cc/included/locations, and manifest counts. Shows run-to-run nondeterminism.

  compare_runs.py RUN1_ROOT RUN2_ROOT   (both contain defects4j/<P>/v<id>/relevant/)
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path


def tests(d: Path) -> list[dict]:
    raw = subprocess.run(["zstd", "-dc", str(d / "tests.tsv.zst")], check=True, stdout=subprocess.PIPE).stdout.decode()
    lines = raw.split("\n")
    head = lines[0].split("\t")
    return [dict(zip(head, l.split("\t"))) for l in lines[1:] if l]


def main() -> int:
    a_root, b_root = Path(sys.argv[1]), Path(sys.argv[2])
    same = total = 0
    for ma in sorted(a_root.glob("defects4j/*/v*/relevant/manifest.json")):
        rel = ma.parent.relative_to(a_root)
        b = b_root / rel
        if not (b / "manifest.json").is_file():
            continue
        total += 1
        a = ma.parent
        fa, fb = json.loads((a / "fault.json").read_text()), json.loads((b / "fault.json").read_text())
        ta, tb = tests(a), tests(b)
        ca = json.loads(ma.read_text())["counts"]
        cb = json.loads((b / "manifest.json").read_text())["counts"]
        diffs = []
        if fa != fb:
            diffs.append("fault.json")
        if [t["name"] for t in ta] != [t["name"] for t in tb]:
            diffs.append(f"test list {len(ta)}/{len(tb)}")
        else:
            for k in ("status", "cc", "included", "locations"):
                n = sum(x[k] != y[k] for x, y in zip(ta, tb))
                if n:
                    diffs.append(f"{k}:{n}")
        for k in ("events", "unique_traces", "max_len"):
            if ca[k] != cb[k]:
                diffs.append(f"{k} {ca[k]}->{cb[k]}")
        if diffs:
            print(f"{rel.parts[1]}-{rel.parts[2][1:]}\t" + "; ".join(diffs))
        else:
            same += 1
    print(f"{total} bugs compared, {same} identical in fault.json, test rows and event counts")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
