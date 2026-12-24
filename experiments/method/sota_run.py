"""Compute and cache TriCoCo / EVANS predictions and scores for every bug (one training run per bug, seed 1).

usage: sota_run.py {d4j|siemens} [--jobs N]
writes work/method/sota/<benchmark>/<project>/v<id>.npz with tricoco_pred, tricoco_prob, evans_pred, evans_prob,
and the seconds each took. Resumable: existing files are skipped.
"""
from __future__ import annotations

import argparse
import os
import time
import traceback
from multiprocessing import get_context
from pathlib import Path

os.environ.setdefault("SOTA_THREADS", "2")
import numpy as np

import harness as H
import sota as S

OUT = H.EP / "work" / "method" / "sota"
PROJECTS = ("Chart", "Closure", "Lang", "Math", "Mockito", "Time")


def paths(which):
    if which == "siemens":
        return H.bug_paths(H.FEATURES, "Siemens")
    return [p for p in H.bug_paths(H.FEATURES_D4J, "defects4j") if p.parent.name in PROJECTS]


def dst(p: Path) -> Path:
    return OUT / p.parent.parent.name / p.parent.name / p.name


def one(p: str):
    p = Path(p)
    d = dst(p)
    if d.exists():
        return f"{p.parent.name}-{p.stem} cached"
    try:
        bug = H.load(p)
        if not bug.cc_eligible:
            return f"{p.parent.name}-{p.stem} not eligible"
        out = {}
        for name, fn in (("tricoco", S.tricoco), ("evans", S.evans)):
            if name not in os.environ.get("SOTA_ONLY", "tricoco,evans").split(","):
                continue
            t = time.time()
            pred, prob = fn(bug, return_prob=True) if name == "evans" else _tc(bug)
            out[f"{name}_pred"], out[f"{name}_prob"], out[f"{name}_sec"] = pred, prob, time.time() - t
        d.parent.mkdir(parents=True, exist_ok=True)
        tmp = d.with_suffix(".tmp.npz")
        np.savez(tmp, **out)
        tmp.rename(d)
        return f"{p.parent.name}-{p.stem} " + " ".join(f"{k} {v:.0f}s" for k, v in out.items() if k.endswith("_sec"))
    except Exception:
        return f"{p.parent.name}-{p.stem} ERROR {traceback.format_exc(limit=3)}"


def _tc(bug):
    r = S.tricoco(bug, return_prob=True)
    if isinstance(r, tuple):
        return r
    return r, np.zeros(len(r))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("which")
    ap.add_argument("--jobs", type=int, default=8)
    ap.add_argument("paths", nargs="*")
    a = ap.parse_args()
    if a.which == "one":  # one bug per process (sota_one.sh): a crash or OOM kill loses only that bug
        for p in a.paths:
            print(one(p), flush=True)
        return
    ps = sorted(paths(a.which), key=lambda p: p.stat().st_size)  # small bugs first
    with get_context("fork").Pool(a.jobs, maxtasksperchild=2) as pool:
        for i, r in enumerate(pool.imap_unordered(one, [str(p) for p in ps]), 1):
            print(f"[{i}/{len(ps)}] {r}", flush=True)


if __name__ == "__main__":
    main()
