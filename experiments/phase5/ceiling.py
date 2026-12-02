"""PART 1 - ceiling / noise study.

For every eligible version, synthesize predicted-CC sets with target precision p and
recall r from the ground truth, apply them to SBFL with three treatments and measure the
predicate-level FL change against raw SBFL.

  TP = round(r * |CC|) sampled from true CC passing tests
  FP = round(TP * (1-p)/p) sampled from non-CC passing tests (capped at #non-CC)
Treatments (per predicted CC test t):
  hard     : t removed from the spectrum               (pass weight 0)
  relabel  : t counted as failing                      (fail weight 1, pass weight 0)
  soft0.5  : pass weight 1 - 0.5                       (soft w=1 is identical to hard for
                                                        a binary synthetic set, so not repeated)
Outputs (results/ceiling/): per-cell CSV, heatmaps, min-(p,r) significance tables, EFL
overlay.
"""
from __future__ import annotations

import _threads  # noqa: F401  (must precede numpy)

import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from common import (EXCLUDED, FORMULAS, RESULTS, WORK, cliffs_delta, load_efl_cache, load_version,
                    rank_metrics, sbfl, version_dirs, wilcoxon_improve)

PS = np.round(np.arange(0.3, 1.0001, 0.1), 2)
RS = np.round(np.arange(0.1, 1.0001, 0.1), 2)
SEEDS = 5
TREATS = ("hard", "relabel", "soft0.5")
FP_MODES = ("random", "similar")
EFL_CONFIGS = [(a, n) for a in ("legacy", "enhanced") for n in range(1, 6)]


def apply(v, pred_mask, treat, formula):
    fail_w = v.failed.astype(float)
    pass_w = (~v.failed).astype(float)
    if treat == "hard":
        pass_w = pass_w * (~pred_mask)
    elif treat == "relabel":
        pass_w = pass_w * (~pred_mask)
        fail_w = np.where(pred_mask, 1.0, fail_w)
    elif treat.startswith("soft"):
        w = float(treat[4:])
        pass_w = np.where(pred_mask, pass_w * (1 - w), pass_w)
    return rank_metrics(sbfl(v.cov, fail_w, pass_w, formula), v.fault_mask)["rank"]


def worker(pv):
    prog, ver = pv
    v = load_version(prog, ver)
    pas = ~v.failed
    cc_idx = np.flatnonzero(pas & v.cc)
    non_idx = np.flatnonzero(pas & ~v.cc)
    nT = len(v.test_ids)
    raw = {f: apply(v, np.zeros(nT, bool), "hard", f) for f in FORMULAS}
    # "similar" FP mode: non-CC passing tests ordered by max Jaccard similarity of their
    # coverage set to any failing test (hard negatives, like a real detector's FPs)
    C = v.cov
    sz = C.sum(1)
    inter = C[non_idx] @ C[v.failed].T
    jac = inter / np.maximum(sz[non_idx][:, None] + sz[v.failed][None, :] - inter, 1)
    sim_order = non_idx[np.argsort(-jac.max(1), kind="stable")] if len(non_idx) else non_idx
    ranks = {(m, t, f): np.full((len(PS), len(RS), SEEDS), np.nan)
             for m in FP_MODES for t in TREATS for f in FORMULAS}
    real_p = np.full((len(PS), len(RS), SEEDS), np.nan)
    for i, p in enumerate(PS):
        for j, r in enumerate(RS):
            for s in range(SEEDS):
                rng = np.random.default_rng(1000 * s + 17)
                tp = int(round(r * len(cc_idx)))
                fp = min(int(round(tp * (1 - p) / p)), len(non_idx))
                tps = rng.choice(cc_idx, tp, replace=False)
                for m in FP_MODES:
                    mask = np.zeros(nT, bool)
                    mask[tps] = True
                    if m == "random":
                        mask[rng.choice(non_idx, fp, replace=False)] = True
                    else:
                        mask[sim_order[:fp]] = True
                    if tp + fp:
                        real_p[i, j, s] = tp / (tp + fp)
                    for t in TREATS:
                        for f in FORMULAS:
                            ranks[(m, t, f)][i, j, s] = apply(v, mask, t, f) if tp + fp else raw[f]
    # existing EFL predictions
    efl = {}
    for alg, n in EFL_CONFIGS:
        cache = load_efl_cache(alg, n)
        if cache is None or f"{prog}/v{ver}" not in cache:
            continue
        det = set(cache[f"{prog}/v{ver}"]["detected_cc"])
        mask = np.array([tid in det for tid in v.test_ids]) & pas
        rec = {"tp": int((mask & v.cc).sum()), "fp": int((mask & ~v.cc).sum()),
               "fn": int((pas & v.cc & ~mask).sum())}
        for t in ("hard", "relabel", "soft0.5"):
            for f in FORMULAS:
                rec[f"{t}|{f}"] = apply(v, mask, t, f)
        efl[f"{alg}_N{n}"] = rec
    return {"prog": prog, "ver": ver, "n_cc": len(cc_idx), "n_non": len(non_idx), "raw": raw,
            "ranks": ranks, "real_p": real_p, "efl": efl}


def main():
    out = RESULTS / "ceiling"
    out.mkdir(parents=True, exist_ok=True)
    vers = [pv for pv in version_dirs() if pv not in EXCLUDED]
    jobs = int(os.environ.get("JOBS", "10"))
    with ProcessPoolExecutor(jobs) as ex:
        res = list(ex.map(worker, vers))
    pd.to_pickle(res, WORK / "ceiling_raw.pkl")
    analyse(res, out)


def analyse(res_all, out):
    for mode in FP_MODES:
        print(f"===== FP mode: {mode}")
        analyse_mode(res_all, out, mode)


def analyse_mode(res_all, out, mode):
    from plotstyle import DIVERGING, SERIES, TEXT2, TwoSlopeNorm, plt

    # FL population: versions where at least one fault predicate is executed (otherwise the
    # predicate-level rank is undefined and no CC treatment can change it).
    res = [r for r in res_all if np.isfinite(r["raw"]["ochiai"])]
    print(f"versions: {len(res_all)} (CC population), {len(res)} with an executed fault predicate (FL population)")
    rows = []
    for t in TREATS:
        for f in FORMULAS:
            raw = np.array([r["raw"][f] for r in res])
            R = np.stack([r["ranks"][(mode, t, f)] for r in res])  # V,P,R,S
            for i, p in enumerate(PS):
                for j, rr in enumerate(RS):
                    tr = R[:, i, j, :].mean(1)
                    top5 = (R[:, i, j, :] <= 5).mean(1)
                    pl, p2 = wilcoxon_improve(tr, raw)
                    rows.append({"treatment": t, "formula": f, "precision": p, "recall": rr,
                                 "MFR_raw": raw.mean(), "MFR": tr.mean(), "dMFR": tr.mean() - raw.mean(),
                                 "Top5_raw": (raw <= 5).mean(), "Top5": top5.mean(),
                                 "dTop5": top5.mean() - (raw <= 5).mean(),
                                 "p_less": pl, "p_two": p2, "cliffs": cliffs_delta(tr, raw),
                                 "n_better": int((tr < raw - 1e-9).sum()), "n_worse": int((tr > raw + 1e-9).sum())})
    df = pd.DataFrame(rows)
    ncell = len(PS) * len(RS)
    df["sig"] = df.p_less < 0.05
    df["sig_bonf"] = df.p_less < 0.05 / ncell
    df.to_csv(out / f"ceiling_cells_{mode}.csv", index=False, float_format="%.5g")

    # min (p,r) frontier tables
    fr = []
    for (t, f), g in df.groupby(["treatment", "formula"]):
        rec = {"treatment": t, "formula": f}
        for j, rr in enumerate(RS):
            s = g[(g.recall == rr) & g.sig_bonf & (g.dMFR < 0)]
            rec[f"minP@r={rr:.1f}"] = s.precision.min() if len(s) else np.nan
        for p in PS:
            s = g[(g.precision == p) & g.sig_bonf & (g.dMFR < 0)]
            rec[f"minR@p={p:.1f}"] = s.recall.min() if len(s) else np.nan
        # sensitivity: OLS of relative MFR gain on p and r (standardized grid)
        y = -(g.dMFR.values) / g.MFR_raw.values
        X = np.column_stack([np.ones(len(g)), g.precision.values, g.recall.values])
        beta = np.linalg.lstsq(X, y, rcond=None)[0]
        rec["slope_precision"] = beta[1]
        rec["slope_recall"] = beta[2]
        # gain at the two "corners" of a P/R trade
        def gain(p, r):
            c = g[(np.isclose(g.precision, p)) & (np.isclose(g.recall, r))]
            return float(-(c.dMFR.values[0]))
        rec["gain(p=1.0,r=0.5)"] = gain(1.0, 0.5)
        rec["gain(p=0.5,r=1.0)"] = gain(0.5, 1.0)
        rec["gain(p=0.7,r=0.3)"] = gain(0.7, 0.3)
        rec["gain(p=0.5,r=0.5)"] = gain(0.5, 0.5)
        fr.append(rec)
    frdf = pd.DataFrame(fr)
    frdf.to_csv(out / f"ceiling_frontier_{mode}.csv", index=False, float_format="%.4g")

    # EFL overlay table
    erows = []
    for key in [f"{a}_N{n}" for a, n in EFL_CONFIGS]:
        rr_all = [r for r in res_all if key in r["efl"]]
        rr = [r for r in res if key in r["efl"]]
        if not rr:
            continue
        tp = sum(r["efl"][key]["tp"] for r in rr_all)
        fp = sum(r["efl"][key]["fp"] for r in rr_all)
        fn = sum(r["efl"][key]["fn"] for r in rr_all)
        rec = {"config": key, "n": len(rr), "P_micro": tp / max(tp + fp, 1), "R_micro": tp / max(tp + fn, 1)}
        for t in ("hard", "relabel", "soft0.5"):
            for f in FORMULAS:
                raw = np.array([r["raw"][f] for r in rr])
                tr = np.array([r["efl"][key][f"{t}|{f}"] for r in rr])
                pl, _ = wilcoxon_improve(tr, raw)
                rec[f"{t}|{f}|dMFR"] = tr.mean() - raw.mean()
                rec[f"{t}|{f}|MFRraw"] = raw.mean()
                rec[f"{t}|{f}|p"] = pl
        erows.append(rec)
    edf = pd.DataFrame(erows)
    edf.to_csv(out / "efl_overlay.csv", index=False, float_format="%.4g")

    # heatmaps: one figure per formula, 3 treatment panels, cells = relative dMFR (%)
    for f in FORMULAS:
        fig, axes = plt.subplots(1, len(TREATS), figsize=(13.5, 4.2), sharey=True)
        for ax, t in zip(axes, TREATS):
            g = df[(df.treatment == t) & (df.formula == f)]
            M = np.zeros((len(PS), len(RS)))
            S = np.zeros_like(M, dtype=int)
            for _, c in g.iterrows():
                i = int(np.argmin(abs(PS - c.precision)))
                j = int(np.argmin(abs(RS - c.recall)))
                M[i, j] = 100 * c.dMFR / c.MFR_raw
                S[i, j] = 2 if (c.sig_bonf and c.dMFR < 0) else (1 if (c.sig and c.dMFR < 0) else 0)
            lim = 60.0  # common colour scale for all panels (cells beyond +-60 % saturate)
            im = ax.imshow(M, origin="lower", cmap=DIVERGING, norm=TwoSlopeNorm(0, -lim, lim), aspect="auto")
            for i in range(len(PS)):
                for j in range(len(RS)):
                    mark = "**" if S[i, j] == 2 else ("*" if S[i, j] == 1 else "")
                    ax.text(j, i, f"{M[i, j]:.0f}{mark}", ha="center", va="center", fontsize=6.5,
                            color="white" if abs(M[i, j]) > 0.6 * lim else "#191919")
            # EFL overlay points (micro P/R) for hard/relabel/soft
            for k, rec in edf.iterrows():
                if rec.P_micro < PS[0] - 0.05:
                    continue
                y = (rec.P_micro - PS[0]) / 0.1
                x = (rec.R_micro - RS[0]) / 0.1
                leg = rec.config.startswith("legacy")
                col = SERIES[0] if leg else SERIES[1]
                ax.plot(x, y, "o", ms=6, mfc=col, mec="white", mew=1.0)
                n = int(rec.config[-1])
                gain = 100 * rec[f"{t}|{f}|dMFR"] / rec[f"{t}|{f}|MFRraw"]
                # realised dMFR (%) of that EFL set under this treatment; labels fanned out
                ax.annotate(f"{'L' if leg else 'E'}{n} {gain:+.0f}%", (x, y),
                            xytext=((-34 if leg else 6), 10 * (n - 3) + (0 if leg else 14)),
                            textcoords="offset points", fontsize=6, color=TEXT2,
                            arrowprops=dict(arrowstyle="-", color="#9c9c9c", lw=0.5))
            ax.set_xticks(range(len(RS)), [f"{x:.1f}" for x in RS])
            ax.set_yticks(range(len(PS)), [f"{x:.1f}" for x in PS])
            ax.set_xlabel("recall of predicted CC")
            ax.set_title(f"{t}", fontsize=9)
        axes[0].set_ylabel("precision of predicted CC")
        cb = fig.colorbar(im, ax=axes, fraction=0.02, pad=0.01)
        cb.set_label("ΔMFR vs raw (%)  (negative = better)")
        fig.suptitle(f"Ceiling study ({mode} FPs), {f} (predicate level, {len(res)} versions). "
                     f"* p<0.05, ** Bonferroni p<0.05/{ncell} (one-sided Wilcoxon, improvement). "
                     f"Points: legacy L1-L5 (blue) / enhanced E1-E5 (orange) at their micro P/R, label = their realised ΔMFR", fontsize=8.5)
        fig.savefig(out / f"heatmap_{mode}_{f}.png")
        plt.close(fig)
    print(frdf.to_string())
    print(edf[["config", "P_micro", "R_micro", "hard|ochiai|dMFR", "hard|ochiai|p", "relabel|ochiai|dMFR"]].to_string())


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "analyse":
        analyse(pd.read_pickle(WORK / "ceiling_raw.pkl"), RESULTS / "ceiling")
    else:
        main()
