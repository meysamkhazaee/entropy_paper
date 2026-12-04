"""Final evaluation of the frozen operating points (paper/preregistration.md, addendum).

usage: final.py {test|all|dev|siemens} [--jobs N]
writes experiments/method/results/<set>/{perbug.csv.gz, cc_project.csv, cc_overall.csv, cc_tests.csv,
fl.csv, fl_tests.csv, published.md}
"""
from __future__ import annotations

import argparse
import functools
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

import baselines as B
import evaluate as E
import harness as H
import method as M
from split import role

HERE = Path(__file__).resolve().parent
FROZEN = json.loads((HERE / "frozen.json").read_text())
PUBLISHED = {  # EVANS ASE'25 Table III (P, R, F1), pooled per project, Defects4J v1.2 (395 bugs)
    "TriCoCo (published)": {"Chart": (.90, .59, .71), "Closure": (.76, .35, .48), "Lang": (.96, .48, .64),
                            "Math": (.93, .30, .46), "Mockito": (.72, .32, .44), "Time": (.55, .63, .58)},
    "EVANS (published)": {"Chart": (.73, .70, .71), "Closure": (.67, .70, .68), "Lang": (.66, .68, .67),
                          "Math": (.77, .73, .75), "Mockito": (.77, .75, .76), "Time": (.69, .41, .52)},
}
PROJECTS = ("Chart", "Closure", "Lang", "Math", "Mockito", "Time")


def cfg_of(name: str) -> M.Cfg:
    return M.Cfg(**FROZEN["points"][name]["cfg"])


def predictor(bug, cfg):
    return M.predict(bug, cfg)


def paths(which: str):
    if which == "siemens":
        return H.bug_paths(H.FEATURES, "Siemens")
    ps = [p for p in H.bug_paths(H.FEATURES_D4J, "defects4j") if p.parent.name in PROJECTS]
    if which == "all":
        return ps
    return [p for p in ps if role(p.parent.name, int(p.stem[1:])) == which]


def wil(a, b):
    d = np.asarray(a, float) - np.asarray(b, float)
    nz = d[d != 0]
    return (stats.wilcoxon(nz).pvalue if nz.size else 1.0), int((d > 0).sum()), int((d < 0).sum()), int(nz.size)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("which")
    ap.add_argument("--jobs", type=int, default=6)
    a = ap.parse_args()
    out = HERE / "results" / a.which
    out.mkdir(parents=True, exist_ok=True)
    preds = dict(B.BASELINES)
    for name in FROZEN["points"]:
        preds[name] = functools.partial(predictor, cfg=cfg_of(name))
    df = E.run(paths(a.which), preds, treatments=("relabel", "clean"), jobs=a.jobs)
    if a.which == "siemens":  # pre-registered Siemens population: fault.json status ok (127)
        df = df[df.label_status == "ok"]
    df.to_csv(out / "perbug.csv.gz", index=False)
    excl = df[df.method == "__excluded__"]
    methods = list(B.BASELINES) + list(FROZEN["points"])

    # ---- CC tables
    cp = E.cc_summary(df, by_project=True)
    cp.to_csv(out / "cc_project.csv", index=False)
    pb = E.per_bug_cc(df)
    rows = []
    for name in FROZEN["points"]:
        me = pb[pb.method == name].set_index("bug")
        fam = []
        for base in B.BASELINES:
            bb = pb[pb.method == base].set_index("bug").loc[me.index]
            for metric in ("F1b", "MCCb"):
                p, better, worse, n = wil(me[metric], bb[metric])
                fam.append(dict(point=name, baseline=base, metric=metric[:-1], mean_point=me[metric].mean(),
                                mean_baseline=bb[metric].mean(), better=better, worse=worse, n_nonzero=n, p=p,
                                cliff=E.cliffs_delta(me[metric].to_numpy(), bb[metric].to_numpy())))
        hp = E.holm([r["p"] for r in fam])
        for r, h in zip(fam, hp):
            r["p_holm"] = h
            r["p_bonf"] = min(1.0, r["p"] * len(fam))
        rows += fam
    pd.DataFrame(rows).to_csv(out / "cc_tests.csv", index=False)

    # ---- FL tables
    ft = E.fl_table(df[df.method.isin(methods + ["__original__"])], treatments=("relabel", "clean"))
    ft.to_csv(out / "fl.csv", index=False)
    fl_tests = []
    for name in FROZEN["points"]:
        sub = ft[(ft.method == name)].copy()
        sub["p_holm"] = E.holm(sub.p.tolist())
        sub["p_bonf"] = np.minimum(1.0, sub.p * len(sub))
        fl_tests.append(sub)
    pd.concat(fl_tests).to_csv(out / "fl_tests.csv", index=False)

    # ---- markdown summary
    lines = [f"# Final evaluation: {a.which}", "",
             f"Bugs evaluated: {df[df.method == '__original__'].bug.nunique()} (excluded: {len(excl)}: "
             f"{', '.join(excl.bug)})", "", "## CC detection, pooled per project (P / R / F1)", ""]
    projs = sorted(cp.project.unique(), key=lambda x: (x == "ALL", x))
    lines.append("| method | " + " | ".join(projs) + " |")
    lines.append("|---" * (len(projs) + 1) + "|")
    for m in methods:
        c = cp[cp.method == m].set_index("project")
        lines.append(f"| {m} | " + " | ".join(
            f"{c.loc[p, 'P']:.2f}/{c.loc[p, 'R']:.2f}/{c.loc[p, 'F1']:.2f}" if p in c.index else "-" for p in projs) + " |")
    if a.which != "siemens":
        for k, v in PUBLISHED.items():
            lines.append(f"| {k} | " + " | ".join("{:.2f}/{:.2f}/{:.2f}".format(*v[p]) if p in v else "-" for p in projs) + " |")
    lines += ["", "## CC overall", "", cp[cp.project == "ALL"].drop(columns="project").round(3).to_markdown(index=False),
              "", "## CC tests (per-bug Wilcoxon, Holm within each operating point)", "",
              pd.DataFrame(rows).round(4).to_markdown(index=False),
              "", "## FL (statement = line; tie-averaged ranks)", "",
              ft.round(3).to_markdown(index=False), ""]
    (out / "summary.md").write_text("\n".join(lines))
    print("\n".join(lines[:40]))


if __name__ == "__main__":
    main()
