"""PART 2b - precision-first use of the LM-CE score (motivated by the ceiling study).

The ceiling study shows that relabel-as-failing gives large FL gains already at recall 0.1
once precision is >= ~0.8, while hard cleansing needs recall ~1. So instead of a threshold
on s(t) we take only the top-q fraction of passing tests by s(t) (the most failure-like
ones) and relabel or cleanse them:
    q in {0.5%, 1%, 2%, 5%, 10%, 20%} of the version's passing tests (at least 1 test)
Configs: smoothing {kn, wb}, N 1..5, variant {pooled, tmax, tmean}, fail_observed {0,1};
no purification. Ties at the cut are broken by unique-trace order (deterministic).
Output: <work>/lmce_topk/<prog>_v<k>.pkl ; analysis in lmce_topk_analyse() below.
"""
from __future__ import annotations

import _threads  # noqa: F401  (must precede numpy)

import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from common import EXCLUDED, PROGRAMS, RESULTS, WORK, cliffs_delta, load_version, rank_metrics, sbfl, version_dirs, \
    wilcoxon_improve
from lm import Corpus
from lmce import Scorer

QS = (0.005, 0.01, 0.02, 0.05, 0.10, 0.20)
FORMS = ("ochiai", "dstar2")
CFG = ["smoothing", "N", "variant", "fo"]


def run_version(pv):
    prog, ver = pv
    t0 = time.time()
    v = load_version(prog, ver)
    pas_t = ~v.failed
    npass = int(pas_t.sum())
    fail_w = v.failed.astype(float)
    raw = {f: rank_metrics(sbfl(v.cov, fail_w, pas_t.astype(float), f), v.fault_mask)["rank"] for f in FORMS}
    rows = []
    for N in (1, 2, 3, 4, 5):
        tb = time.time()
        C = Corpus(v, N)
        tbuild = time.time() - tb
        pr = np.flatnonzero(~C.failed)
        pos = np.full(len(C.L), -1)
        pos[pr] = np.arange(len(pr))
        idx = pos[C.test_to_u]
        for sm in ("kn", "wb"):
            ts = time.time()
            S = Scorer(C, sm)
            none = np.zeros(len(pr), bool)
            for variant in ("pooled", "tmax", "tmean"):
                for fo in (0, 1):
                    s_u = S.score(none, variant, fo)
                    s_t = np.full(len(v.test_ids), -np.inf)
                    s_t[pas_t] = s_u[idx[pas_t]]
                    order = np.argsort(-s_t, kind="stable")
                    for q in QS:
                        k = max(1, int(round(q * npass)))
                        sel = np.zeros(len(v.test_ids), bool)
                        sel[order[:k]] = True
                        sel &= pas_t
                        rec = {"prog": prog, "ver": ver, "smoothing": sm, "N": N, "variant": variant, "fo": fo,
                               "q": q, "k": k, "tp": int((sel & v.cc).sum()), "fp": int((sel & ~v.cc).sum()),
                               "n_cc": int((pas_t & v.cc).sum()), "n_pass": npass,
                               "time_s": tbuild / 6 + (time.time() - ts)}
                        for f in FORMS:
                            rec[f"raw|{f}"] = raw[f]
                            rec[f"relabel|{f}"] = rank_metrics(
                                sbfl(v.cov, np.where(sel, 1.0, fail_w), pas_t * ~sel * 1.0, f), v.fault_mask)["rank"]
                            rec[f"hard|{f}"] = rank_metrics(
                                sbfl(v.cov, fail_w, pas_t * ~sel * 1.0, f), v.fault_mask)["rank"]
                        rows.append(rec)
    out = WORK / "lmce_topk"
    out.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_pickle(out / f"{prog}_v{ver}.pkl")
    return prog, ver, time.time() - t0


def fl(g, col, form):
    g = g[np.isfinite(g[f"raw|{form}"])]
    raw, tr = g[f"raw|{form}"].values, g[f"{col}|{form}"].values
    pl, p2 = wilcoxon_improve(tr, raw)
    return {"MFR_raw": raw.mean(), "MFR": tr.mean(), "dMFR": tr.mean() - raw.mean(),
            "Top1": np.mean(tr <= 1), "Top5": np.mean(tr <= 5), "Top10": np.mean(tr <= 10),
            "Top1_raw": np.mean(raw <= 1), "Top5_raw": np.mean(raw <= 5),
            "better": int((tr < raw).sum()), "worse": int((tr > raw).sum()),
            "p_less": pl, "p_two": p2, "cliffs": cliffs_delta(tr, raw), "n_fl": len(g)}


def analyse():
    out = RESULTS / "lmce"
    out.mkdir(parents=True, exist_ok=True)
    df = pd.concat([pd.read_pickle(p) for p in sorted((WORK / "lmce_topk").glob("*.pkl"))], ignore_index=True)
    key = CFG + ["q"]
    # precision of the top-q sets
    prec = df.groupby(key).apply(lambda g: pd.Series({"P_micro": g.tp.sum() / max(g.tp.sum() + g.fp.sum(), 1),
                                                      "P_macro": (g.tp / (g.tp + g.fp)).mean()}),
                                 include_groups=False).reset_index()
    prec.to_csv(out / "topk_precision.csv", index=False, float_format="%.4f")
    rows, chosen, lopo = [], [], {f: [] for f in FORMS}
    for form in FORMS:
        for treat in ("relabel", "hard"):
            for held in PROGRAMS:
                tr = df[(df.prog != held) & np.isfinite(df[f"raw|{form}"])]
                m = tr.groupby(key)[f"{treat}|{form}"].mean()
                best = m.idxmin()
                te = df[df.prog == held]
                msk = np.ones(len(te), bool)
                for c, val in zip(key, best):
                    msk &= (te[c] == val).values
                sel = te[msk].copy()
                sel["treat"] = treat
                lopo[form].append(sel)
                chosen.append({"formula": form, "treatment": treat, "held_out": held,
                               "config": str(tuple(x.item() if hasattr(x, "item") else x for x in best)),
                               "train_MFR": float(m.min())})
            g = pd.concat([x for x in lopo[form] if x.treat.iloc[0] == treat])
            r = fl(g, treat, form)
            r.update({"method": f"LM-CE top-q {treat} (LOPO)", "formula": form,
                      "P_micro_selected": g.tp.sum() / max(g.tp.sum() + g.fp.sum(), 1)})
            rows.append(r)
            # optimistic global best
            gm = df[np.isfinite(df[f"raw|{form}"])].groupby(key)[f"{treat}|{form}"].mean()
            b = gm.idxmin()
            msk = np.ones(len(df), bool)
            for c, val in zip(key, b):
                msk &= (df[c] == val).values
            r = fl(df[msk], treat, form)
            r.update({"method": f"LM-CE top-q {treat} GLOBAL BEST (optimistic) "
                                f"{tuple(x.item() if hasattr(x, 'item') else x for x in b)}", "formula": form,
                      "P_micro_selected": df[msk].tp.sum() / max(df[msk].tp.sum() + df[msk].fp.sum(), 1)})
            rows.append(r)
    res = pd.DataFrame(rows)
    res.to_csv(out / "topk_fl.csv", index=False, float_format="%.4f")
    pd.DataFrame(chosen).to_csv(out / "topk_lopo_choices.csv", index=False)
    # per-q curve for a fixed reasonable config family (best per q, optimistic) for the figure
    curve = df[np.isfinite(df["raw|ochiai"])].groupby(key)[["relabel|ochiai", "hard|ochiai", "raw|ochiai"]].mean()
    curve = curve.reset_index()
    curve = curve.merge(prec, on=key)
    curve.to_csv(out / "topk_all_configs.csv", index=False, float_format="%.4f")
    figure(curve, out)
    pd.set_option("display.width", 250)
    print(res.to_string())
    print(pd.DataFrame(chosen).to_string())
    return res


def figure(curve, out):
    from plotstyle import SERIES, TEXT2, plt
    fig, ax = plt.subplots(figsize=(6.2, 4.2))
    raw = curve["raw|ochiai"].iloc[0]
    for i, var in enumerate(("pooled", "tmax", "tmean")):
        g = curve[(curve.variant == var)]
        ax.scatter(g.P_micro, g["relabel|ochiai"], s=10, color=SERIES[i], alpha=0.7, edgecolors="none",
                   label=f"relabel top-q, {var}")
    ax.axhline(raw, color=TEXT2, lw=1, ls="--")
    ax.text(0.01, raw, " raw Ochiai", va="bottom", fontsize=7, color=TEXT2)
    ax.set_xlabel("micro precision of the top-q set (q = 0.5 ... 20 %)")
    ax.set_ylabel("mean predicate rank, Ochiai (lower = better)")
    ax.legend(fontsize=7, frameon=False)
    ax.set_title("Relabelling the most failure-like passing tests: FL vs precision", fontsize=9)
    fig.savefig(out / "topk_relabel_vs_precision.png")
    plt.close(fig)


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "analyse":
        analyse()
        return
    jobs = int(os.environ.get("JOBS", "8"))
    vers = [pv for pv in version_dirs() if pv not in EXCLUDED]
    done = WORK / "lmce_topk"
    vers = [pv for pv in vers if not (done / f"{pv[0]}_v{pv[1]}.pkl").exists()]
    size = {p: i for i, p in enumerate(["replace", "printtokens2", "printtokens", "totinfo", "schedule2", "schedule", "tcas"])}
    vers.sort(key=lambda pv: size[pv[0]])
    with ProcessPoolExecutor(jobs) as ex:
        for prog, ver, dt in ex.map(run_version, vers):
            print(f"{prog} v{ver}: {dt:.1f}s", flush=True)
    analyse()


if __name__ == "__main__":
    main()
