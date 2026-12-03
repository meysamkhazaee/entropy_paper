#!/usr/bin/env python3
"""Compare two runs of the Siemens pipeline for bit-identity.

Stage 1: for every results/<prog>/v<k>/full: decompressed traces.tsv.gz, summary.json
fault_predicate_ids/fault_mapping, source_map.csv and source_changes.json.
Stage 2: every analysis_summary.json of one (algorithm, N) run, ignoring the "input" path.
Stage 3: evaluation CSVs (paper_aggregate, version_metrics, sbfl_metrics, statistical_tests,
paper_comparisons) with timing/path columns dropped.

Usage: check_determinism.py W D   (W = work/siemens, D = W/determinism)
"""
from __future__ import annotations

import csv
import gzip
import io
import json
import sys
from pathlib import Path


def stage1(a: Path, b: Path) -> dict:
    out = {"versions": 0, "identical": 0, "different": []}
    for ds in sorted(a.glob("*/v*/full")):
        rel = ds.relative_to(a)
        other = b / rel
        out["versions"] += 1
        same = True
        for name in ("source_map.csv", "source_changes.json"):
            if (ds / name).read_bytes() != (other / name).read_bytes():
                same = False
        if gzip.decompress((ds / "traces.tsv.gz").read_bytes()) != gzip.decompress((other / "traces.tsv.gz").read_bytes()):
            same = False
        sa, sb = (json.loads((x / "summary.json").read_text()) for x in (ds, other))
        for k in ("fault_predicate_ids", "fault_mapping", "tests_total", "tests_failed", "tests_passed"):
            if sa.get(k) != sb.get(k):
                same = False
        if same:
            out["identical"] += 1
        else:
            out["different"].append(str(rel))
    return out


def stage2(a: Path, b: Path) -> dict:
    out = {"datasets": 0, "identical": 0, "different": []}
    for f in sorted(a.glob("*/v*/full/traces/analysis_summary.json")):
        g = b / f.relative_to(a)
        out["datasets"] += 1
        ja, jb = json.loads(f.read_text()), json.loads(g.read_text())
        ja.pop("input", None)
        jb.pop("input", None)
        if ja == jb:
            out["identical"] += 1
        else:
            out["different"].append(str(f.relative_to(a)))
    return out


DROP = ("time", "wall", "duration", "path", "root", "generated", "seconds")


def _csv(path: Path):
    rows = list(csv.DictReader(io.StringIO(path.read_text())))
    return [{k: v for k, v in r.items() if not any(d in k.lower() for d in DROP)} for r in rows]


def stage3(a: Path, b: Path) -> dict:
    out = {}
    for name in ("paper_aggregate.csv", "version_metrics.csv", "sbfl_metrics.csv", "statistical_tests.csv",
                 "paper_comparisons.csv"):
        fa, fb = a / name, b / name
        if fa.exists() and fb.exists():
            out[name] = _csv(fa) == _csv(fb)
    return out


def main() -> int:
    W, D = Path(sys.argv[1]), Path(sys.argv[2])
    res = {"stage1": stage1(W / "01-instrumentation/results", D / "01-instrumentation/results")}
    res["analysis_enhanced_N1"] = stage2(W / "02-efl-enhanced/cpp/enhanced-ngram-1", D / "02-efl-enhanced/cpp/enhanced-ngram-1")
    res["analysis_legacy_N3"] = stage2(W / "02-efl-basic/cpp/ngram-3", D / "02-efl-basic/cpp/ngram-3")
    res["evaluation_enhanced_N1"] = stage3(W / "03-eval-enhanced/ngram-1", D / "03-eval-enhanced/ngram-1")
    res["evaluation_legacy_N3"] = stage3(W / "03-eval-basic/ngram-3", D / "03-eval-basic/ngram-3")
    print(json.dumps(res, indent=1))
    ok = (not res["stage1"]["different"] and not res["analysis_enhanced_N1"]["different"]
          and not res["analysis_legacy_N3"]["different"]
          and all(res["evaluation_enhanced_N1"].values()) and all(res["evaluation_legacy_N3"].values()))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
