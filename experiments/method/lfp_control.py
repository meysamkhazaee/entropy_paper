"""RQ3 control, development: two steps with a LEARNED ranker instead of Ochiai / DStar.

lfp_twostep.py compares the posterior with fixed formulas, so it mixes "one step" with "a better ranker". Here both sides
use the same learned ranker and features; the only difference is whether CC tests are treated before ranking:
  step 1  CC probability of the posterior (training bugs: model fitted without their own and the held-out project)
  treat   remove (clean@tau), down-weight by 1-p (soft) or relabel (relabel@tau) the detected tests; oracle = true CC labels
  step 2  all spectra features recomputed from the treated outcomes, ranker re-trained on treated bugs of other projects
"direct" is the same pipeline without treatment. No tau is tuned: every setting is reported, so the best row is picked in
hindsight, which favours the two-step side. Variants: LFP (spectra + names) and spectra only. Order features are left out.
Candidate points (covered by an original failing test) and the names of the original failing tests stay fixed.
usage: lfp_control.py   -> results/lfp_dev_control.{txt,csv}
"""
from __future__ import annotations

import pickle
import shutil
import time
import warnings
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import pandas as pd
import scipy.sparse as sp
from scipy.stats import wilcoxon

import harness as H
import lfp as L

warnings.filterwarnings("ignore")
HERE = Path(__file__).resolve().parent
TMP = L.CACHE / "control"
SET = [("clean", .35), ("clean", .5), ("clean", .7), ("clean", .9), ("soft", 0), ("relabel", .5), ("relabel", .7), ("relabel", .9)]
ORA = ["oracle-clean", "oracle-relabel"]
SPEC = ["dstar", "ochiai", "ig", "op2", "ig_val", "ef_rate", "core", "lep", "ep_rate", "m_och", "m_ig", "m_best", "f_och", "f_ig",
        "f_best", "cnt_diff", "cnt_fail"]      # the columns that depend on test outcomes


def outcome_features(S, nf, npa):
    """lfp.features restricted to SPEC, for arbitrary non-negative fail / pass weights per unique trace"""
    F, P = nf.sum(), npa.sum()
    ef, ep = S["C"].T @ nf, S["C"].T @ npa
    ep = np.where(ep < 1e-9, 0, ep)
    x = {}
    ig = L._ig(ef, ep, F, P)
    x["dstar"], x["ochiai"] = L._lr(H.scores("dstar2", ef, ep, F, P)), L._lr(H.scores("ochiai", ef, ep, F, P))
    x["ig"], x["op2"], x["ig_val"] = L._lr(ig), L._lr(H.scores("op2", ef, ep, F, P)), ig
    x["ef_rate"], x["core"], x["lep"], x["ep_rate"] = ef / F, (ef >= F - 1e-9).astype(float), np.log1p(ep), ep / max(P, 1)
    for nm in "mf":
        M, g = S[nm]
        gf, gp = M.T @ nf, M.T @ npa
        x[nm + "_och"], x[nm + "_ig"] = L._lr(H.scores("ochiai", gf, gp, F, P))[g], L._lr(L._ig(gf, gp, F, P))[g]
        best = np.full(g.max() + 1, -np.inf)
        np.maximum.at(best, g, x["ochiai"])
        x[nm + "_best"] = L._lr(best)[g]
    mf, mp = (S["L"].T @ nf) / np.maximum(ef, 1), np.where(ep > 0, (S["L"].T @ npa) / np.maximum(ep, L.EPS), 0)
    x["cnt_diff"], x["cnt_fail"] = np.where(ep > 0, mf - mp, 0), mf
    return np.column_stack([x[k] for k in SPEC]).astype(np.float32)


def treat_bug(args):
    """writes one .npz per bug: feature blocks of all settings, equal treatments stored once"""
    path, key, probs, cc, X0 = args
    bug = H.load(Path(path))
    U = bug.uni.shape[0]
    ids = np.flatnonzero(bug.cov_pt.T @ np.bincount(bug.trace, weights=bug.failing.astype(float), minlength=U) > 0)
    ids = ids[ids > 0]
    C = bug.cov_pt[:, ids].tocsr()
    S = {"C": C, "L": bug.uni[:, ids].tocsr().copy()}
    S["L"].data = np.log1p(S["L"].data)
    for nm, col in (("m", "pt_function"), ("f", "pt_file")):
        g = np.unique(bug.raw[col][ids], return_inverse=True)[1]
        M = (C @ sp.csr_matrix((np.ones(len(g)), (np.arange(len(g)), g)), shape=(len(g), g.max() + 1))).tocsr()
        M.data[:] = 1.0
        S[nm] = (M, g)
    blocks, seen, where = [], {}, {}

    def put(name, tr, pred=None, prob=None):
        wf, wp = H.weights(bug, tr, pred, prob)
        nf, npa = (np.bincount(bug.trace, weights=w, minlength=U) for w in (wf, wp))
        k = (nf.tobytes(), npa.tobytes())
        if k not in seen:
            seen[k] = len(blocks)
            blocks.append(outcome_features(S, nf, npa))
        where[name] = seen[k]
    put("direct", "original")
    err = float(np.abs(blocks[0] - X0).max())
    put("oracle-clean", "clean", cc)
    put("oracle-relabel", "relabel", cc)
    for (v, h), p in probs.items():
        for tr, t in SET:
            put(f"{v}|{h}|{tr}|{t}", tr, p >= t, p)
    np.savez(TMP / f"{key}.npz", **{f"b{i}": b for i, b in enumerate(blocks)})
    return key, where, err


def main():
    t0 = time.time()
    shutil.rmtree(TMP, ignore_errors=True)
    TMP.mkdir(parents=True)
    D = pickle.load(open(L.CACHE / "dev.pkl", "rb"))
    N = D[0]["names"]
    keep = [i for i, n in enumerate(N) if not n.startswith("o_")]
    for d in D:
        d["X"] = d["X"][:, keep].copy()
    N = [N[i] for i in keep]
    V = {"LFP": list(range(len(N))), "spectra": [i for i, n in enumerate(N) if not n.startswith("nm_")]}
    sc = [N.index(k) for k in SPEC]
    prs = sorted({d["project"] for d in D})
    pair = {}
    for v, c in V.items():
        for i, h in enumerate(prs):
            for q in prs[i:]:
                pair[v, h, q] = pair[v, q, h] = L.fit([d for d in D if d["project"] not in (h, q)], c, l2=0.1)
    print("detectors fitted", round(time.time() - t0), "s", flush=True)
    jobs = [(d["path"], d["bug"], {(v, h): L.cc_p(d, pair[v, h, d["project"]](d)) for v in V for h in prs}, d["cc"] & d["pas"], d["X"][:, sc])
            for d in D]
    where = {}
    with ProcessPoolExecutor(2) as ex:
        for i, f in enumerate(as_completed([ex.submit(treat_bug, j) for j in jobs]), 1):
            k, w, err = f.result()
            assert err < 1e-3, (k, err)          # the untreated features must equal those of lfp.py
            where[k] = w
            print(f"treated {i}/{len(D)} {k} blocks {max(w.values()) + 1} {time.time() - t0:.0f} s", flush=True)
    del jobs
    Z = {d["bug"]: np.load(TMP / f"{d['bug']}.npz") for d in D}
    res = {d["bug"]: {"direct " + v: L.first_rank(d, pair[v, d["project"], d["project"]](d)) for v in V} for d in D}
    names = [*ORA, *SET]
    for v, c in V.items():
        for s in names:
            lab = f"{v} > {s}" if isinstance(s, str) else f"{v} > {s[0]}" + (f"@{s[1]}" if s[1] else "")
            for h in prs:
                T = []
                for d in D:
                    X = d["X"].copy()
                    X[:, sc] = Z[d["bug"]]["b%d" % where[d["bug"]][s if isinstance(s, str) else f"{v}|{h}|{s[0]}|{s[1]}"]]
                    T.append({**d, "X": X})
                pi = L.fit([d for d in T if d["project"] != h], c, l2=0.1)
                for d in T:
                    if d["project"] == h:
                        res[d["bug"]][lab] = L.first_rank(d, pi(d))
                del T
            print(lab, f"{np.nanmean([r[lab] for r in res.values()]):.1f}  {time.time() - t0:.0f} s", flush=True)
    R = pd.DataFrame(res).T
    R.to_csv(HERE / "results" / "lfp_dev_control.csv", index_label="bug")
    rows = []
    for m in R.columns:
        x, a = R[m], R["direct " + ("LFP" if "LFP" in m else "spectra")]
        rows.append({"method": m, "n": x.notna().sum(), "MFR": x.mean(), "median": x.median(), "gmean": np.exp(np.log(x).mean()),
                     **{f"Top{k}": int((x <= k).sum()) for k in (1, 3, 5, 10)}, "direct better": (a < x).sum(), "direct worse": (a > x).sum(),
                     "p": wilcoxon(np.log(a), np.log(x)).pvalue if (a != x).any() else 1.0})
    txt = pd.DataFrame(rows).round(4).to_markdown(index=False)
    (HERE / "results" / "lfp_dev_control.txt").write_text("RQ3 control on dev, leave-one-project-out; learned ranker on both sides. "
                                                          "p: Wilcoxon on log rank vs direct with the same features, uncorrected.\n\n" + txt + "\n")
    print(txt)
    shutil.rmtree(TMP)


if __name__ == "__main__":
    main()
