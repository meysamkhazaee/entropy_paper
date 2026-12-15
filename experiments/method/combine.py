"""Exploratory (Siemens dev only): combine EFL (enhanced, N=1) with FPCC, and soft SBFL weighting.

EFL predictions come from analysis_summary.json of an efl-benchmark run on the same v3 datasets the
features were extracted from (work/v3/siemens). EFL "probability" of a test = fraction of failed
targets whose detected_cc list contains it; its hard prediction = detected_cc of the best target.

usage: combine.py [--efl-root DIR] [--jobs N]   -> results/combine_siemens/{perbug.csv.gz,summary.md}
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

HERE = Path(__file__).resolve().parent
EFL_ROOT = H.EP / "work" / "improve" / "02-efl-enhanced" / "cpp" / "enhanced-ngram-1"
FROZEN = json.loads((HERE / "frozen.json").read_text())
FPCC = M.Cfg(**FROZEN["points"]["FPCC-F1"]["cfg"])
TREATMENTS = ("relabel", "clean", "soft", "srelabel")


def H_read_tests(bug: H.Bug):
    from extract import read_tsv
    return read_tsv(H.EP / bug.meta["dataset"] / "tests.tsv.zst")


def efl(bug: H.Bug, root: Path):
    s = json.loads((root / bug.project / f"v{bug.meta['benchmark']['bug']}" / "full" / "traces"
                    / "analysis_summary.json").read_text())
    # EFL names tests by test_id; the features keep included tests in tests.tsv order
    tests = [t for t in H_read_tests(bug) if t["included"] == "1"]
    names = [t["test_id"] for t in tests]
    assert len(names) == len(bug.status), bug.key
    idx = {n: i for i, n in enumerate(names)}
    pred = np.zeros(len(names), bool)
    for n in s["detected_cc"]:
        pred[idx[n]] = True
    votes = np.zeros(len(names))
    for t in s["targets"]:
        for n in t["detected_cc"]:
            votes[idx[n]] += 1
    prob = votes / max(len(s["targets"]), 1)
    return pred & bug.passing, prob * bug.passing


def oracle(bug):
    return (bug.cc == 1) & bug.passing


def fpcc(bug):
    return M.predict(bug, FPCC)


def combo(bug: H.Bug, root: Path, how: str):
    pe, qe = efl(bug, root)
    pf, qf = fpcc(bug)
    pf = np.asarray(pf, bool) & bug.passing
    if how == "and":
        return pe & pf, np.minimum(qe, qf)
    if how == "or":
        return pe | pf, np.maximum(qe, qf)
    if how == "mean":
        q = (qe + qf) / 2
        return (q >= 0.5) & bug.passing, q
    raise ValueError(how)


def efl_vote(bug, root, k):
    _, q = efl(bug, root)
    return (q >= k) & bug.passing, q


def wil(a, b):
    d = np.asarray(a, float) - np.asarray(b, float)
    nz = d[d != 0]
    return (stats.wilcoxon(nz).pvalue if nz.size else 1.0), int((d < 0).sum()), int((d > 0).sum())


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--efl-root", type=Path, default=EFL_ROOT)
    ap.add_argument("--jobs", type=int, default=6)
    a = ap.parse_args()
    r = a.efl_root
    preds = {
        "all_pass": B.all_pass, "core_all": B.core_all,
        "EFL": functools.partial(efl, root=r),
        "EFL-vote>=0.5": functools.partial(efl_vote, root=r, k=0.5),
        "EFL-vote>=0.8": functools.partial(efl_vote, root=r, k=0.8),
        "FPCC": fpcc,
        "EFL AND FPCC": functools.partial(combo, root=r, how="and"),
        "EFL OR FPCC": functools.partial(combo, root=r, how="or"),
        "mean(EFL,FPCC)": functools.partial(combo, root=r, how="mean"),
        "oracle (ceiling)": oracle,
    }
    out = HERE / "results" / "combine_siemens"
    out.mkdir(parents=True, exist_ok=True)
    df = E.run(H.bug_paths(H.FEATURES, "Siemens"), preds, treatments=TREATMENTS, jobs=a.jobs)
    df = df[df.label_status == "ok"]
    df.to_csv(out / "perbug.csv.gz", index=False)

    ok = df[df.method == "__original__"]
    ok = ok[ok.fl_ok == True]  # noqa: E712
    bugs = set(ok.bug)
    lines = [f"# EFL + FPCC combination and soft weighting, Siemens ({len(bugs)} versions, dev)\n",
             "## CC detection (micro over passing tests)\n", "| method | P | R | F1 | MCC | F1 macro |", "|---|---|---|---|---|---|"]
    for m in preds:
        d = df[(df.method == m) & df.bug.isin(bugs)]
        s = H.prf(d.tp.sum(), d.fp.sum(), d.fn.sum(), d.tn.sum())
        f1m = np.nanmean([H.prf(x.tp, x.fp, x.fn, x.tn)["F1"] for x in d.itertuples() if x.n_cc > 0])
        lines.append(f"| {m} | {s['P']:.3f} | {s['R']:.3f} | {s['F1']:.3f} | {s['MCC']:.3f} | {f1m:.3f} |")
    for fm in ("dstar2", "ochiai"):
        o = ok.set_index("bug")[f"original_{fm}_first"]
        lines += [f"\n## FL, {fm}, line level, tie-averaged first faulty rank\n",
                  f"original: MFR {o.mean():.2f}, Top-1 {(o <= 1).sum()}, Top-5 {(o <= 5).sum()}, Top-10 {(o <= 10).sum()}\n",
                  "| method | treatment | MFR | Top-1 | Top-5 | Top-10 | better/worse | p (Wilcoxon) |", "|---|---|---|---|---|---|---|---|"]
        for m in preds:
            d = df[(df.method == m) & df.bug.isin(bugs)].set_index("bug")
            for t in TREATMENTS:
                c = f"{t}_{fm}_first"
                if c not in d or d[c].isna().all():
                    continue
                v = d[c].reindex(o.index)
                p, bt, wr = wil(v, o)
                lines.append(f"| {m} | {t} | {v.mean():.2f} | {(v <= 1).sum()} | {(v <= 5).sum()} | {(v <= 10).sum()} | {bt}/{wr} | {p:.3g} |")
    (out / "summary.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
