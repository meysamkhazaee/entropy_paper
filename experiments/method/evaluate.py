"""Run CC predictors over bugs, collect per-bug CC confusion and FL ranks, summarise.

Per-bug rows (long format): bug, project, method, tp, fp, fn, tn, n_pass, n_cc, and for each
treatment x formula: first, first_worst, mean, n (FL).
"""
from __future__ import annotations

import os
import sys
import time
from multiprocessing import get_context
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd
from scipy import stats

import harness as H

TREATMENTS = ("relabel", "clean")


def _one(args):
    path, predictors, treatments, with_fl = args
    bug = H.load(Path(path))
    base = dict(bug=bug.key, project=bug.project, label_status=bug.meta["label_status"],
                n_pass=int(bug.passing.sum()), n_fail=int(bug.failing.sum()), n_cc=int((bug.cc[bug.passing] == 1).sum()))
    if not bug.cc_eligible:
        return [dict(base, method="__excluded__")]
    rows = []
    orig = H.fl(bug) if with_fl else None
    rows.append(dict(base, method="__original__", fl_ok=orig is not None,
                     **({f"original_{f}_{k}": v for f, d in orig.items() for k, v in d.items()} if orig else {})))
    for name, fn in predictors.items():
        t0 = time.time()
        out = fn(bug)
        pred, prob = (out if isinstance(out, tuple) else (out, None))
        pred = np.asarray(pred, bool) & bug.passing
        row = dict(base, method=name, n_pred=int(pred.sum()), **H.confusion(pred, bug), sec=time.time() - t0)
        if with_fl and orig is not None:
            for t in treatments:
                if t in ("soft", "srelabel") and prob is None:
                    continue
                r = H.fl(bug, t, pred, prob)
                for f, d in r.items():
                    for k, v in d.items():
                        row[f"{t}_{f}_{k}"] = v
        rows.append(row)
    return rows


def run(paths, predictors: dict[str, Callable], treatments=TREATMENTS, with_fl=True, jobs=6) -> pd.DataFrame:
    tasks = [(str(p), predictors, treatments, with_fl) for p in paths]
    rows = []
    if jobs <= 1:
        for t in tasks:
            rows += _one(t)
    else:
        with get_context("fork").Pool(jobs, maxtasksperchild=4) as pool:
            for r in pool.imap_unordered(_one, tasks):
                rows += r
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- summaries

def cc_summary(df: pd.DataFrame, by_project=True) -> pd.DataFrame:
    d = df[~df.method.str.startswith("__")]
    out = []
    for m, g in d.groupby("method", sort=False):
        groups = list(g.groupby("project")) if by_project else []
        groups.append(("ALL", g))
        for proj, h in groups:
            s = h[["tp", "fp", "fn", "tn"]].sum()
            r = H.prf(s.tp, s.fp, s.fn, s.tn)
            pb = [H.prf(*x) for x in h[["tp", "fp", "fn", "tn"]].to_numpy(float)]
            has_cc = (h.tp + h.fn) > 0
            has_pred = (h.tp + h.fp) > 0
            out.append(dict(method=m, project=proj, bugs=len(h), P=r["P"], R=r["R"], F1=r["F1"], MCC=r["MCC"],
                            P_macro=np.nanmean([x["P"] for x, k in zip(pb, has_pred) if k]) if has_pred.any() else np.nan,
                            R_macro=np.nanmean([x["R"] for x, k in zip(pb, has_cc) if k]) if has_cc.any() else np.nan,
                            F1_macro=np.nanmean([x["F1"] for x, k in zip(pb, has_cc) if k]) if has_cc.any() else np.nan,
                            MCC_macro=float(np.mean([x["MCC"] for x in pb]))))
    return pd.DataFrame(out)


def per_bug_cc(df: pd.DataFrame) -> pd.DataFrame:
    d = df[~df.method.str.startswith("__")].copy()
    m = [H.prf(*x) for x in d[["tp", "fp", "fn", "tn"]].to_numpy(float)]
    d["F1b"] = [0.0 if np.isnan(x["F1"]) else x["F1"] for x in m]  # no CC and no prediction -> F1 undefined -> 0
    d["MCCb"] = [x["MCC"] for x in m]
    d["Pb"] = [x["P"] for x in m]
    return d


def fl_table(df: pd.DataFrame, formulas=H.FORMULAS, treatments=TREATMENTS, ks=(1, 3, 5, 10)) -> pd.DataFrame:
    orig = df[df.method == "__original__"].set_index("bug")
    orig = orig[orig.fl_ok == True]  # noqa: E712
    out = []
    for f in formulas:
        o = orig[f"original_{f}_first"]
        out.append(dict(method="original", treatment="original", formula=f, bugs=len(o),
                        **{f"Top{k}": int((o <= k).sum()) for k in ks}, MFR=o.mean(),
                        MAR=orig[f"original_{f}_mean"].mean(), EXAM=(o / orig[f"original_{f}_n"]).mean()))
    d = df[~df.method.str.startswith("__")]
    for m, g in d.groupby("method", sort=False):
        g = g.set_index("bug")
        g = g.loc[g.index.intersection(orig.index)]
        for t in treatments:
            for f in formulas:
                c = f"{t}_{f}_first"
                if c not in g:
                    continue
                v = g[c]
                o = orig.loc[v.index, f"original_{f}_first"]
                diff = (v - o).to_numpy()
                nz = diff[diff != 0]
                p = stats.wilcoxon(nz).pvalue if nz.size else 1.0
                out.append(dict(method=m, treatment=t, formula=f, bugs=len(v),
                                **{f"Top{k}": int((v <= k).sum()) for k in ks}, MFR=v.mean(),
                                MAR=g[f"{t}_{f}_mean"].mean(), EXAM=(v / g[f"{t}_{f}_n"]).mean(),
                                better=int((diff < 0).sum()), worse=int((diff > 0).sum()), p=p,
                                cliff=cliffs_delta(o.to_numpy(), v.to_numpy())))
    return pd.DataFrame(out)


def cliffs_delta(a, b) -> float:
    """P(a > b) - P(a < b). With a = original ranks, b = treated: positive = treated better."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    if a.size == 0 or b.size == 0:
        return np.nan
    bs = np.sort(b)
    gt = np.searchsorted(bs, a, side="left").sum()
    lt = (b.size - np.searchsorted(bs, a, side="right")).sum()
    return float(gt - lt) / (a.size * b.size)


def holm(p: list[float]) -> list[float]:
    p = np.asarray(p, float)
    o = np.argsort(p)
    m = len(p)
    adj = np.empty(m)
    run_max = 0.0
    for i, j in enumerate(o):
        run_max = max(run_max, (m - i) * p[j])
        adj[j] = min(1.0, run_max)
    return adj.tolist()
