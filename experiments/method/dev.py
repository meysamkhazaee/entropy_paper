"""Development runs (Siemens + Defects4J dev split only). usage: dev.py SET OUTNAME  (configs built in grid())"""
from __future__ import annotations

import functools
import json
import sys
from pathlib import Path

import pandas as pd

import baselines as B
import evaluate as E
import harness as H
import method as M
from split import role

OUT = H.EP / "work" / "method" / "dev"


def predictor(bug, cfg):
    return M.predict(bug, cfg)


def paths(which: str):
    if which == "siemens":
        return H.bug_paths(H.FEATURES, "Siemens")
    if which == "d4jdev":
        ps = [p for p in H.bug_paths(H.FEATURES_D4J, "defects4j") if role(p.parent.name, int(p.stem[1:])) == "dev"]
        return ps  # full run (run 2) only
    raise ValueError(which)


def run(which: str, cfgs: dict, name: str, with_baselines=False, treatments=("relabel", "clean", "soft", "srelabel"), jobs=6):
    preds = {k: functools.partial(predictor, cfg=c) for k, c in cfgs.items()}
    if with_baselines:
        preds = {**B.BASELINES, **preds}
    df = E.run(paths(which), preds, treatments=treatments, jobs=jobs)
    OUT.mkdir(parents=True, exist_ok=True)
    df.to_pickle(OUT / f"{which}_{name}.pkl")
    (OUT / f"{which}_{name}.cfg.json").write_text(json.dumps({k: c.name() for k, c in cfgs.items()}, indent=1))
    return df
