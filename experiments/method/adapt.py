"""Exploratory (Siemens dev only): per-version adaptive, label-free thresholds on the FPCC posterior p.

FPCC p (frozen FPCC-F1 posterior) ranks passing tests almost perfectly on Siemens (AUC ~0.97), but the
fixed tau=0.8 keeps only ~44% of CC tests. Here the threshold is chosen per version from the p values
of the passing tests alone (weighted by the number of tests per unique trace). "oracle-thr" uses the CC
labels (largest recall with precision >= 0.98) and is only an upper bound for thresholding p.

usage: adapt.py [--jobs N]  -> results/adapt_siemens/{perbug.csv.gz,summary.md}
"""
from __future__ import annotations

import argparse
import dataclasses
import functools
from pathlib import Path

import numpy as np
import pandas as pd

import baselines as B
import combine as C
import evaluate as E
import harness as H
import method as M

HERE = Path(__file__).resolve().parent
RULES = ["tau0.3", "tau0.5", "tau0.8", "otsu", "gap", "gmm", "EP0.90", "EP0.95", "EP0.98",
         "EF0.25", "EF0.5", "oracle-thr"]


def trace_p(bug: H.Bug):
    nf_t, np_t = M._counts(bug)
    pi, Cb, ep = M.posterior(bug, C.FPCC, nf_t, np_t)
    return np.clip(Cb @ pi, 0, 1), nf_t, np_t, pi, Cb


def _sorted_pass(p, w):
    m = w > 0
    idx = np.flatnonzero(m)
    o = idx[np.argsort(-p[idx], kind="stable")]
    return o, p[o], w[o]


def threshold(bug: H.Bug, rule: str, p, np_t, pi=None, Cb=None) -> np.ndarray:
    """-> selected unique traces (bool)."""
    w = np_t
    o, ps, ws = _sorted_pass(p, w)
    sel = np.zeros_like(p, bool)
    if o.size == 0:
        return sel
    if rule.startswith("tau"):
        return (p >= float(rule[3:])) & (w > 0)
    if rule == "otsu":
        x = np.repeat(ps, ws.astype(int))
        return (p > B.otsu(x)) & (w > 0)
    if rule.startswith("gap>="):  # gap rule, but never below the floor F
        f = float(rule[5:])
        return threshold(bug, "gap", p, np_t, pi, Cb) & (p >= f)
    if rule == "gap":  # largest drop between consecutive distinct p values (descending), p >= 0.05
        u = np.unique(ps[ps >= 0.05])[::-1]
        if u.size == 0:
            return sel
        if u.size == 1:
            return (p >= u[0]) & (w > 0)
        d = u[:-1] - u[1:]
        d = np.append(d, u[-1])  # dropping to 0 is also a gap
        k = int(np.argmax(d))
        return (p >= u[k]) & (w > 0)
    if rule == "gmm":
        from sklearn.mixture import GaussianMixture
        u = np.unique(ps)
        if u.size < 3:
            return (p >= 0.5) & (w > 0)
        x = np.repeat(ps, np.minimum(ws, 200).astype(int)).reshape(-1, 1)
        g = GaussianMixture(2, random_state=0).fit(x)
        hi = int(np.argmax(g.means_.ravel()))
        post = g.predict_proba(p.reshape(-1, 1))[:, hi]
        return (post >= 0.5) & (p >= g.means_.ravel().min()) & (w > 0)
    if rule.startswith("EP"):  # largest top-p prefix whose expected precision (weighted mean p) >= alpha
        a = float(rule[2:])
        run = np.cumsum(ps * ws) / np.cumsum(ws)
        ok = np.flatnonzero(run >= a)
        if ok.size == 0:
            return sel
        k = ok.max()
        return (p >= ps[k]) & (w > 0)
    if rule.startswith("EF"):
        beta = float(rule[2:])
        return M.expected_fbeta_set(p, np_t, Cb, pi, Cb.T @ np_t, beta) & (w > 0)
    if rule == "oracle-thr":
        y = np.bincount(bug.trace, weights=((bug.cc == 1) & bug.passing).astype(float), minlength=p.size)
        tp = np.cumsum(y[o])
        prec = tp / np.cumsum(ws)
        ok = np.flatnonzero(prec >= 0.98 - 1e-12)
        if ok.size == 0 or tp[ok].max() == 0:
            return sel
        k = ok[np.argmax(tp[ok])]
        return (p >= ps[k]) & (w > 0)
    raise ValueError(rule)


def predictor(bug: H.Bug, rule: str):
    p, nf_t, np_t, pi, Cb = trace_p(bug)
    s = threshold(bug, rule, p, np_t, pi, Cb)
    return s[bug.trace] & bug.passing, p[bug.trace] * bug.passing


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=int, default=8)
    ap.add_argument("--rules", default=",".join(RULES))
    ap.add_argument("--tag", default="")
    a = ap.parse_args()
    paths = H.bug_paths(H.FEATURES, "Siemens")
    preds = {f"FPCC {r}": functools.partial(predictor, rule=r) for r in a.rules.split(",")}
    preds["core_all"] = B.core_all
    df = E.run(paths, preds, treatments=("relabel", "clean"), jobs=a.jobs)
    df = df[df.label_status == "ok"]
    out = HERE / "results" / f"adapt_siemens{a.tag}"
    out.mkdir(parents=True, exist_ok=True)
    df.to_csv(out / "perbug.csv.gz", index=False)
    ok = df[(df.method == "__original__") & (df.fl_ok == True)]  # noqa: E712
    L = [f"# Adaptive label-free thresholds on FPCC p, Siemens ({ok.bug.nunique()} versions, dev)\n"]
    for fm in ("dstar2", "ochiai"):
        o = ok.set_index("bug")[f"original_{fm}_first"]
        L += [f"\n## {fm}: original MFR {o.mean():.2f}, Top-1 {(o <= 1).sum()}, Top-5 {(o <= 5).sum()}, Top-10 {(o <= 10).sum()}\n",
              "| method | P | R | F1 | MCC | versions P<0.9 | relabel MFR | Top-1 | Top-5 | Top-10 | better/worse | p | clean MFR | p |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for m in preds:
            d = df[(df.method == m) & df.bug.isin(o.index)].set_index("bug")
            s = H.prf(d.tp.sum(), d.fp.sum(), d.fn.sum(), d.tn.sum())
            badp = int(((d.tp / (d.tp + d.fp).where(lambda x: x > 0)) < 0.9).sum())
            row = f"| {m} | {s['P']:.3f} | {s['R']:.3f} | {s['F1']:.3f} | {s['MCC']:.3f} | {badp}"
            v = d["relabel_" + fm + "_first"].reindex(o.index)
            p, b, w = C.wil(v, o)
            row += f" | {v.mean():.2f} | {(v <= 1).sum()} | {(v <= 5).sum()} | {(v <= 10).sum()} | {b}/{w} | {p:.2g}"
            v = d["clean_" + fm + "_first"].reindex(o.index)
            p, b, w = C.wil(v, o)
            row += f" | {v.mean():.2f} | {p:.2g} |"
            L.append(row)
    (out / "summary.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
