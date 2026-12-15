"""Exploratory (Siemens dev only): per-version PU classifier for CC detection, with feature ablation.

Positive = failing tests, unlabeled = passing tests (no CC labels used). Rows are unique traces,
weighted by their failing / passing test counts. Each trace's score comes from a model that did not see
that trace (GroupKFold over traces, K <= 5). Elkan-Noto: c = mean held-out score of the positives,
p = g / c.

Feature sets (per unique trace):
  U  binary point coverage (unigrams)        B  binary 2-gram presence     T  binary 3-gram presence
  E  EFL signals: EFL vote fraction (enhanced N=1) + LLR scores n=1,2,3 (standardised)
  F  FPCC posterior p (FPCC-F1 frozen config)

usage: pu.py [--jobs N] [--sets U,UB,...]  -> results/pu_siemens/{perbug.csv.gz,scores.csv.gz,summary.md}
"""
from __future__ import annotations

import argparse
import functools
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import scipy.sparse as sp
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import GroupKFold

import combine as C
import evaluate as E
import harness as H
import method as M

HERE = Path(__file__).resolve().parent
SETS = ("U", "UB", "UBT", "UE", "UF", "UBTEF")
RULES = {"EN>=0.5": ("en", 0.5), "EN>=0.8": ("en", 0.8), "EN>=1.0": ("en", 1.0),
         "Q>=p25": ("q", 0.25), "Q>=p50": ("q", 0.50), "Q>=p75": ("q", 0.75)}
_CACHE: dict = {}


def _binary(m: sp.spmatrix) -> sp.csr_matrix:
    m = sp.csr_matrix(m, dtype=np.float64, copy=True)
    m.data[:] = 1.0
    return m


def _dense(cols: list[np.ndarray]) -> sp.csr_matrix:
    X = np.column_stack(cols).astype(np.float64)
    sd = X.std(axis=0)
    X = (X - X.mean(axis=0)) / np.where(sd > 0, sd, 1.0)
    return sp.csr_matrix(X)


def per_trace(bug: H.Bug, v: np.ndarray) -> np.ndarray:
    U = bug.uni.shape[0]
    s = np.bincount(bug.trace, weights=v, minlength=U)
    n = np.bincount(bug.trace, minlength=U)
    return s / np.maximum(n, 1)


def features(bug: H.Bug, fs: str) -> sp.csr_matrix:
    blocks = [_binary(bug.cov_pt[:, 1:])]
    if "B" in fs:
        blocks.append(_binary(bug.ngrams(2)))
    if "T" in fs:
        blocks.append(_binary(bug.ngrams(3)))
    dense = []
    if "E" in fs:
        _, q = C.efl(bug, C.EFL_ROOT)
        # EFL votes are defined on passing tests only; give failing-only traces the max vote
        U = bug.uni.shape[0]
        npass = np.bincount(bug.trace, weights=bug.passing.astype(float), minlength=U)
        qt = np.bincount(bug.trace, weights=q * bug.passing, minlength=U) / np.maximum(npass, 1)
        qt[npass == 0] = 1.0
        dense += [qt] + [M.llr_scores(bug, n) for n in (1, 2, 3)]
    if "F" in fs:
        nf_t, np_t = M._counts(bug)
        pi, Cb, _ = M.posterior(bug, C.FPCC, nf_t, np_t)
        pt = np.clip(Cb @ pi, 0, 1)  # defined for every trace, failing ones included
        dense.append(pt)
    if dense:
        blocks.append(_dense(dense))
    return sp.hstack(blocks).tocsr()


def pu_scores(bug: H.Bug, fs: str):
    """-> (g per unique trace, c, held-out positive scores, their weights)."""
    key = (bug.key, fs)
    if key in _CACHE:
        return _CACHE[key]
    X = features(bug, fs)
    nf_t, np_t = M._counts(bug)
    pos = np.flatnonzero(nf_t > 0)
    unl = np.flatnonzero(np_t > 0)
    rows = np.concatenate([pos, unl])
    y = np.concatenate([np.ones(pos.size), np.zeros(unl.size)])
    w = np.concatenate([nf_t[pos] / nf_t.sum(), np_t[unl] / np_t.sum()])  # balanced classes
    groups = rows
    g = np.full(X.shape[0], 0.5)
    gpos = np.full(pos.size, np.nan)
    k = min(5, np.unique(groups).size)
    if k >= 2 and pos.size and unl.size:
        for tr, te in GroupKFold(n_splits=k).split(rows, y, groups):
            if y[tr].min() == y[tr].max():
                continue
            clf = LogisticRegression(C=1.0, max_iter=2000)
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                clf.fit(X[rows[tr]], y[tr], sample_weight=w[tr] * len(tr))
            s = clf.predict_proba(X[rows[te]])[:, 1]
            g[rows[te]] = s  # a trace in both classes gets the same score either way
            m = y[te] == 1
            gpos[np.searchsorted(pos, rows[te][m])] = s[m]
    ok = ~np.isnan(gpos)
    c = float(np.average(gpos[ok], weights=nf_t[pos][ok])) if ok.any() else 1.0
    _CACHE.clear()
    _CACHE[key] = (g, max(c, 1e-6), gpos[ok], nf_t[pos][ok])
    return _CACHE[key]


def predictor(bug: H.Bug, fs: str, rule: str):
    g, c, gpos, wpos = pu_scores(bug, fs)
    kind, t = RULES[rule]
    if kind == "en":
        sel = g / c >= t
    else:  # score at least the t-quantile (weighted) of the held-out failing traces
        if gpos.size:
            o = np.argsort(gpos)
            cw = np.cumsum(wpos[o]) / wpos.sum()
            thr = gpos[o][min(np.searchsorted(cw, t), len(o) - 1)]
        else:
            thr = np.inf
        sel = g >= thr
    p = np.clip(g / c, 0, 1)
    return sel[bug.trace] & bug.passing, p[bug.trace] * bug.passing


def score_rows(path: str, sets) -> list[dict]:
    bug = H.load(Path(path))
    if not bug.cc_eligible or bug.meta["label_status"] != "ok":
        return []
    y = bug.cc[bug.passing] == 1
    out = []
    for fs in sets:
        g, c, _, _ = pu_scores(bug, fs)
        s = g[bug.trace[bug.passing]]
        auc = roc_auc_score(y, s) if 0 < y.sum() < y.size else np.nan
        r = {}
        o = np.argsort(-s, kind="stable")
        tp = np.cumsum(y[o])
        prec = tp / np.arange(1, y.size + 1)
        for P in (0.95, 0.98, 1.0):
            okk = prec >= P - 1e-12
            r[f"R@P{int(P * 100)}"] = (tp[okk].max() / y.sum()) if (okk.any() and y.sum()) else (np.nan if not y.sum() else 0.0)
        out.append(dict(bug=bug.key, set=fs, n_pass=int(y.size), n_cc=int(y.sum()), auc=auc, c=c, **r))
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=int, default=8)
    ap.add_argument("--sets", default=",".join(SETS))
    ap.add_argument("--fl-sets", default="U,UBTEF")
    a = ap.parse_args()
    sets = a.sets.split(",")
    paths = [str(p) for p in H.bug_paths(H.FEATURES, "Siemens")]
    out = HERE / "results" / "pu_siemens"
    out.mkdir(parents=True, exist_ok=True)

    from multiprocessing import get_context
    with get_context("fork").Pool(a.jobs) as pool:
        sc = pd.DataFrame([r for rs in pool.imap_unordered(functools.partial(score_rows, sets=sets), paths) for r in rs])
    sc.to_csv(out / "scores.csv.gz", index=False)

    preds = {}
    for fs in a.fl_sets.split(","):
        for rule in RULES:
            preds[f"PU-{fs} {rule}"] = functools.partial(predictor, fs=fs, rule=rule)
    preds["FPCC tau0.8"] = functools.partial(M.predict, cfg=__import__("dataclasses").replace(C.FPCC, tau=0.8))
    df = E.run(paths, preds, treatments=("relabel", "clean"), jobs=a.jobs)
    df = df[df.label_status == "ok"]
    df.to_csv(out / "perbug.csv.gz", index=False)

    L = [f"# PU-learning CC detection, Siemens ({sc.bug.nunique()} versions, dev; no CC labels used)\n",
         "## Ranking quality of the PU score (labels used only for scoring)\n",
         "Mean over versions with at least one CC and one non-CC passing test (AUC) / at least one CC (R@P).\n",
         "| features | AUC | R@P95 | R@P98 | R@P100 |", "|---|---|---|---|---|"]
    for fs in sets:
        d = sc[sc.set == fs]
        L.append(f"| {fs} | {d.auc.mean():.3f} | {d['R@P95'].mean():.3f} | {d['R@P98'].mean():.3f} | {d['R@P100'].mean():.3f} |")
    ok = df[(df.method == "__original__") & (df.fl_ok == True)]  # noqa: E712
    o = ok.set_index("bug")["original_dstar2_first"]
    L += ["\n## Label-free decisions: CC detection and DStar2 FL (line, tie-averaged first rank)\n",
          f"original DStar2: MFR {o.mean():.2f}, Top-1 {(o <= 1).sum()}, Top-5 {(o <= 5).sum()}, Top-10 {(o <= 10).sum()}\n",
          "| method | P | R | F1 | MCC | relabel MFR | Top-1 | Top-5 | better/worse | p | clean MFR | better/worse | p |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for m in preds:
        d = df[(df.method == m) & df.bug.isin(o.index)].set_index("bug")
        s = H.prf(d.tp.sum(), d.fp.sum(), d.fn.sum(), d.tn.sum())
        row = f"| {m} | {s['P']:.3f} | {s['R']:.3f} | {s['F1']:.3f} | {s['MCC']:.3f}"
        for t in ("relabel", "clean"):
            v = d[f"{t}_dstar2_first"].reindex(o.index)
            p, b, w = C.wil(v, o)
            row += (f" | {v.mean():.2f} | {(v <= 1).sum()} | {(v <= 5).sum()} | {b}/{w} | {p:.2g}" if t == "relabel"
                    else f" | {v.mean():.2f} | {b}/{w} | {p:.2g} |")
        L.append(row)
    (out / "summary.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
