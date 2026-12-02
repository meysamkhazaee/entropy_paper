"""Extract a compact copy of the existing EFL (legacy / enhanced) analysis outputs.

The full analysis trees under work/siemens/02-efl-{basic,enhanced} are large and may be
pruned, so this script keeps only what phase 5 needs:

* global ``detected_cc`` (the predicted CC set the evaluator uses), ``best_target``
* per failing target: name, #detected CC, ``candidates`` (max-score n-grams) and the
  ranking projected to predicates (predicate -> max n-gram score, same projection as
  ``efl_evaluation.metrics.project_ngram_scores_to_predicates``; order kept).

Output: <work>/efl_cache/<alg>_N<n>.json.gz  mapping "prog/vK" -> record.
"""
from __future__ import annotations

import _threads  # noqa: F401  (must precede numpy)

import gzip
import json
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from common import ROOT, WORK

SRC = {
    "legacy": ROOT / "work/siemens/02-efl-basic/cpp",
    "enhanced": ROOT / "work/siemens/02-efl-enhanced/cpp",
}


def _project(ranking):
    scores, order, seq = {}, {}, 0
    for item in ranking:
        sc = float(item["score"])
        for p in item["ngram"]:
            if p == "*":
                continue
            order.setdefault(p, seq)
            seq += 1
            scores[p] = max(scores.get(p, -math.inf), sc)
    return [[p, s] for p, s in sorted(scores.items(), key=lambda kv: (-kv[1], order[kv[0]], kv[0]))]


def _one(path: str):
    p = Path(path)
    d = json.loads(p.read_text())
    # .../<prog>/v<k>/full/traces/analysis_summary.json
    prog, ver = p.parents[3].name, p.parents[2].name
    targets = []
    for t in d.get("targets", []):
        targets.append({
            "name": t.get("name"),
            "n_cc": len(t.get("detected_cc", [])),
            "candidates": t.get("candidates", []),
            "pred_ranking": _project(t.get("ranking", [])),
        })
    return f"{prog}/{ver}", {
        "detected_cc": d.get("detected_cc", []),
        "best_target": d.get("best_target"),
        "best_target_cc_count": d.get("best_target_cc_count"),
        "max_entropy": d.get("max_entropy"),
        "failed_count": d.get("failed_count"),
        "targets": targets,
    }


def main() -> int:
    out = WORK / "efl_cache"
    out.mkdir(parents=True, exist_ok=True)
    jobs = int(os.environ.get("JOBS", "8"))
    for alg, base in SRC.items():
        for n in range(1, 6):
            dst = out / f"{alg}_N{n}.json.gz"
            if dst.exists():
                continue
            sub = base / (f"ngram-{n}" if alg == "legacy" else f"enhanced-ngram-{n}")
            files = sorted(str(f) for f in sub.glob("*/v*/full/traces/analysis_summary.json"))
            if not files:
                print(f"[WARN] no summaries for {alg} N={n} in {sub}", file=sys.stderr)
                continue
            with ProcessPoolExecutor(jobs) as ex:
                rec = dict(ex.map(_one, files, chunksize=4))
            with gzip.open(dst, "wt") as fh:
                json.dump(rec, fh)
            print(f"{alg} N={n}: {len(rec)} versions -> {dst}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
