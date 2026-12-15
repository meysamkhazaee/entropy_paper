"""Evaluate TriCoCo / EVANS (cached by sota_run.py) next to FPCC and the label-free baselines, same harness.

Variants:
  TriCoCo        released decision (cita 0.5, majority vote), no tuning
  EVANS          probability of being "same" as a failing test > 0.5 (the paper's threshold, value unstated)
  TriCoCo-dev / EVANS-dev  score threshold chosen on the Defects4J dev split by max pooled micro F1 (ties MCC),
                 the same selection rule and data FPCC's frozen points used (select_frozen.py)
usage: sota_eval.py {dev|test|all|siemens} [--jobs N]   (dev must run first: it writes sota_frozen.json)
"""
from __future__ import annotations

import argparse
import functools
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

import baselines as B
import evaluate as E
import final as FN
import harness as H
from sota_run import dst

HERE = Path(__file__).resolve().parent
TAG = os.environ.get("SOTA_TAG", "")  # e.g. "_interim": separate outputs for a partial run
FROZEN_SOTA = HERE / f"sota_frozen{TAG}.json"
GRID = [0.0, 1e-4, 1e-3, 3e-3, 0.01, 0.03, 0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95, 0.99]


def cached(bug, key):
    z = np.load(dst(bug.path))
    return z[key]


def released(bug, name):
    return cached(bug, f"{name}_pred").astype(bool) & bug.passing


def thresh(bug, name, t):
    return (cached(bug, f"{name}_prob") > t) & bug.passing


def predictors(which):
    preds = dict(B.BASELINES)
    for name in FN.FROZEN["points"]:
        preds[name] = functools.partial(FN.predictor, cfg=FN.cfg_of(name))
    preds["TriCoCo"] = functools.partial(released, name="tricoco")
    preds["EVANS"] = functools.partial(released, name="evans")
    if which == "dev":
        for nm in ("tricoco", "evans"):
            for t in GRID:
                preds[f"{nm}@{t}"] = functools.partial(thresh, name=nm, t=t)
    else:
        fz = json.loads(FROZEN_SOTA.read_text())
        preds["TriCoCo-dev"] = functools.partial(thresh, name="tricoco", t=fz["tricoco"])
        preds["EVANS-dev"] = functools.partial(thresh, name="evans", t=fz["evans"])
    return preds


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("which")
    ap.add_argument("--jobs", type=int, default=8)
    a = ap.parse_args()
    ps = [p for p in FN.paths(a.which) if dst(p).exists()]
    out = HERE / "results" / f"sota_{a.which}{TAG}"
    out.mkdir(parents=True, exist_ok=True)
    df = E.run(ps, predictors(a.which), treatments=("relabel", "clean"), jobs=a.jobs)
    if a.which == "siemens":
        df = df[df.label_status == "ok"]
    df.to_csv(out / "perbug.csv.gz", index=False)
    cp = E.cc_summary(df, by_project=True)
    cp.to_csv(out / "cc_project.csv", index=False)
    if a.which == "dev":
        allr = cp[cp.project == "ALL"]
        fz = {}
        for nm in ("tricoco", "evans"):
            s = allr[allr.method.str.startswith(nm + "@")].sort_values(["F1", "MCC"], ascending=False)
            print(s[["method", "P", "R", "F1", "MCC"]].round(3).to_string(index=False))
            fz[nm] = float(s.iloc[0].method.split("@")[1])
        fz["selected_on"] = "Defects4J dev, max pooled micro F1 (ties MCC)"
        FROZEN_SOTA.write_text(json.dumps(fz, indent=1) + "\n")
        print(fz)
    methods = [m for m in df.method.unique() if not m.startswith("__") and "@" not in m]
    pb = E.per_bug_cc(df)
    rows = []
    for mine in FN.FROZEN["points"]:
        me = pb[pb.method == mine].set_index("bug")
        for other in [m for m in methods if m.startswith(("TriCoCo", "EVANS"))]:
            ot = pb[pb.method == other].set_index("bug").loc[me.index]
            for metric in ("F1b", "MCCb"):
                p, better, worse, n = FN.wil(me[metric], ot[metric])
                rows.append(dict(point=mine, vs=other, metric=metric[:-1], mean_point=me[metric].mean(),
                                 mean_other=ot[metric].mean(), better=better, worse=worse, n_nonzero=n, p=p,
                                 cliff=E.cliffs_delta(me[metric].to_numpy(), ot[metric].to_numpy())))
    tests = pd.DataFrame(rows)
    if len(tests):
        tests["p_holm"] = E.holm(tests.p.tolist())
    tests.to_csv(out / "cc_tests.csv", index=False)
    ft = E.fl_table(df[df.method.isin(methods + ["__original__"])], formulas=("ochiai", "dstar2"),
                    treatments=("relabel", "clean"))
    ft.to_csv(out / "fl.csv", index=False)
    projs = sorted(cp.project.unique(), key=lambda x: (x == "ALL", x))
    lines = [f"# TriCoCo / EVANS re-implemented on our traces: {a.which}", "",
             f"Bugs: {df[df.method == '__original__'].bug.nunique()}", "",
             "## CC detection, pooled per project (P / R / F1)", "",
             "| method | " + " | ".join(projs) + " |", "|---" * (len(projs) + 1) + "|"]
    for m in methods:
        c = cp[cp.method == m].set_index("project")
        lines.append(f"| {m} | " + " | ".join(
            f"{c.loc[p, 'P']:.2f}/{c.loc[p, 'R']:.2f}/{c.loc[p, 'F1']:.2f}" if p in c.index else "-" for p in projs) + " |")
    if a.which != "siemens":
        for k, v in FN.PUBLISHED.items():
            lines.append(f"| {k} | " + " | ".join("{:.2f}/{:.2f}/{:.2f}".format(*v[p]) if p in v else "-" for p in projs) + " |")
    lines += ["", "## CC overall", "",
              cp[(cp.project == "ALL") & cp.method.isin(methods)].drop(columns="project").round(3).to_markdown(index=False),
              "", "## FPCC vs TriCoCo / EVANS (per-bug Wilcoxon, Holm over the table)", "",
              tests.round(4).to_markdown(index=False) if len(tests) else "-",
              "", "## FL (line level, tie-averaged)", "", ft.round(3).to_markdown(index=False), ""]
    (out / "summary.md").write_text("\n".join(lines))
    print("\n".join(lines[:60]))


if __name__ == "__main__":
    main()
