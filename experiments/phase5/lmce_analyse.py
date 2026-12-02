"""PART 2 analysis: honest (leave-one-program-out) evaluation of LM-CE, global-best
(optimistic) configuration, comparison with legacy / enhanced EFL, figures and CSVs.

Inputs : <work>/lmce_versions/<prog>_v<k>.pkl (from lmce.py)
Outputs: results/lmce/*.csv, *.png
"""
from __future__ import annotations

import _threads  # noqa: F401  (must precede numpy)

import json

import numpy as np
import pandas as pd

from common import PROGRAMS, RESULTS, WORK, cliffs_delta, wilcoxon_improve

CFG = ["smoothing", "N", "variant", "fo", "decision", "purify"]
FORMS = ("ochiai", "dstar2")
TREATS = ("hard", "soft_gmm_1.0", "soft_gmm_0.5", "soft_sig_1.0", "soft_sig_0.5")
OUT = RESULTS / "lmce"


def load():
    frames = [pd.read_pickle(p) for p in sorted((WORK / "lmce_versions").glob("*_v*.pkl"))
              if not p.name.endswith("_timing.pkl")]
    df = pd.concat(frames, ignore_index=True)
    tim = pd.concat([pd.read_pickle(p) for p in sorted((WORK / "lmce_versions").glob("*_timing.pkl"))],
                    ignore_index=True)
    return df, tim


def prf(tp, fp, fn):
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return p, r, f


def cc_summary(g):
    """g: rows of one configuration (one per version)."""
    P, R, F = prf(g.tp.sum(), g.fp.sum(), g.fn.sum())
    gm = g[g.n_cc > 0]
    per = [prf(a, b, c) for a, b, c in zip(gm.tp, gm.fp, gm.fn)]
    return {"P_micro": P, "R_micro": R, "F1_micro": F,
            "P_macro": np.mean([x[0] for x in per]), "R_macro": np.mean([x[1] for x in per]),
            "F1_macro": np.mean([x[2] for x in per]), "n_versions": len(g)}


def fl_summary(g, col, form):
    g = g[np.isfinite(g[f"raw|{form}"])]
    raw = g[f"raw|{form}"].values
    tr = g[f"{col}|{form}"].values
    pl, p2 = wilcoxon_improve(tr, raw)
    return {"MFR_raw": raw.mean(), "MFR": tr.mean(), "dMFR": tr.mean() - raw.mean(),
            "Top1": np.mean(tr <= 1), "Top3": np.mean(tr <= 3), "Top5": np.mean(tr <= 5), "Top10": np.mean(tr <= 10),
            "Top1_raw": np.mean(raw <= 1), "Top5_raw": np.mean(raw <= 5),
            "better": int((tr < raw).sum()), "worse": int((tr > raw).sum()),
            "p_less": pl, "p_two": p2, "cliffs": cliffs_delta(tr, raw), "n_fl": len(g)}


def select(df, key):
    m = np.ones(len(df), bool)
    for c, val in zip(CFG, key):
        m &= (df[c] == val).values
    return df[m].copy()


def clean(key):
    return tuple(x.item() if hasattr(x, "item") else x for x in key)


def cfg_key(row):
    return clean(row[c] for c in CFG)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    df, tim = load()
    efl = df[df.smoothing.str.startswith("EFL")].copy()
    lm = df[~df.smoothing.str.startswith("EFL")].copy()
    lm["fo"] = lm.fo.astype(int)
    lm["purify"] = lm.purify.astype(int)
    nver = lm.groupby(["prog", "ver"]).ngroups
    print("versions:", nver, "configs:", lm.groupby(CFG).ngroups)

    # ---------------- per-config aggregates (all versions) -> ablation / optimistic best
    rows = []
    for key, g in lm.groupby(CFG):
        rec = dict(zip(CFG, key))
        rec.update(cc_summary(g))
        rec["AUC_macro"] = g.auc.mean()
        for t in TREATS:
            rec[f"{t}|ochiai|MFR"] = g[np.isfinite(g["raw|ochiai"])][f"{t}|ochiai"].mean()
        rec["time_s_mean"] = g.time_s.mean()
        rows.append(rec)
    allcfg = pd.DataFrame(rows).sort_values("F1_micro", ascending=False)
    allcfg.to_csv(OUT / "all_configs.csv", index=False, float_format="%.4f")

    # ablations: best micro F1 and macro AUC per factor level
    abl = []
    for c in CFG:
        for val, g in allcfg.groupby(c):
            b = g.iloc[0]
            abl.append({"factor": c, "value": val, "best_F1_micro": b.F1_micro, "best_cfg": str(cfg_key(b)),
                        "mean_F1_micro": g.F1_micro.mean(), "max_AUC_macro": g.AUC_macro.max(),
                        "best_hard_ochiai_MFR": g["hard|ochiai|MFR"].min()})
    pd.DataFrame(abl).to_csv(OUT / "ablation.csv", index=False, float_format="%.4f")
    auc = allcfg[(allcfg.decision == "zero") & (allcfg.purify == 0)].pivot_table(
        index=["smoothing", "variant", "fo"], columns="N", values="AUC_macro")
    auc.to_csv(OUT / "auc_by_order.csv", float_format="%.4f")

    # ---------------- EFL baselines
    erows = []
    for (s, n), g in efl.groupby(["smoothing", "N"]):
        rec = {"config": f"{s}-N{n}"}
        rec.update(cc_summary(g))
        for form in FORMS:
            fs = fl_summary(g, "hard", form)
            rec.update({f"hard|{form}|{k}": v for k, v in fs.items()})
        erows.append(rec)
    efl_tab = pd.DataFrame(erows)
    efl_tab.to_csv(OUT / "efl_baselines.csv", index=False, float_format="%.4f")

    # ---------------- LOPO
    lopo_cc_rows, lopo_fl_rows, chosen = [], [], []
    for held in PROGRAMS:
        tr = lm[lm.prog != held]
        te = lm[lm.prog == held]
        # (a) CC objective: micro F1 on training programs
        agg = tr.groupby(CFG).apply(lambda g: prf(g.tp.sum(), g.fp.sum(), g.fn.sum())[2], include_groups=False)
        best = agg.idxmax()
        sel = select(te, best)
        sel["selected_for"] = "cc"
        lopo_cc_rows.append(sel)
        chosen.append({"held_out": held, "objective": "CC micro F1", "config": str(clean(best)),
                       "train_value": float(agg.max())})
        # (b) FL objective per formula: (config, treatment) minimising mean rank on training
        for form in FORMS:
            trf = tr[np.isfinite(tr[f"raw|{form}"])]
            best_val, best_ct = np.inf, None
            means = trf.groupby(CFG)[[f"{t}|{form}" for t in TREATS]].mean()
            for t in TREATS:
                k = means[f"{t}|{form}"].idxmin()
                v = means[f"{t}|{form}"].min()
                if v < best_val:
                    best_val, best_ct = v, (k, t)
            k, t = best_ct
            s2 = select(te, k)
            s2 = s2.assign(**{f"lopo|{form}": s2[f"{t}|{form}"]})
            s2["treatment"] = t
            lopo_fl_rows.append((form, s2))
            chosen.append({"held_out": held, "objective": f"FL mean rank {form}", "config": str(clean(k)) + " / " + t,
                           "train_value": float(best_val)})
    pd.DataFrame(chosen).to_csv(OUT / "lopo_choices.csv", index=False)
    lopo_cc = pd.concat(lopo_cc_rows, ignore_index=True)

    summary = {}
    s = cc_summary(lopo_cc)
    for form in FORMS:
        for t in TREATS:
            fs = fl_summary(lopo_cc, t, form)
            s[f"{t}|{form}|MFR"] = fs["MFR"]
            s[f"{t}|{form}|p"] = fs["p_less"]
    summary["LOPO (CC-selected)"] = s

    # per-program LOPO table
    pp = []
    for held in PROGRAMS:
        g = lopo_cc[lopo_cc.prog == held]
        rec = {"program": held, **cc_summary(g)}
        ge = efl[(efl.prog == held) & (efl.smoothing == "EFL-enhanced") & (efl.N == 1)]
        gl = efl[(efl.prog == held) & (efl.smoothing == "EFL-legacy") & (efl.N == 3)]
        rec["F1_micro_enhN1"] = cc_summary(ge)["F1_micro"]
        rec["F1_micro_legN3"] = cc_summary(gl)["F1_micro"]
        pp.append(rec)
    pd.DataFrame(pp).to_csv(OUT / "lopo_per_program.csv", index=False, float_format="%.4f")

    fl_tab = []
    for form in FORMS:
        g = pd.concat([x for f_, x in lopo_fl_rows if f_ == form], ignore_index=True)
        fs = fl_summary(g, "lopo", form)
        fs.update({"method": f"LM-CE LOPO (FL-selected)", "formula": form})
        fl_tab.append(fs)
        # vs enhanced/legacy EFL hard cleanse (paired on versions)
        for (sname, n), ge in efl.groupby(["smoothing", "N"]):
            m = g.merge(ge[["prog", "ver", f"hard|{form}"]], on=["prog", "ver"], suffixes=("", "_efl"))
            m = m[np.isfinite(m[f"raw|{form}"])]
            pl, p2 = wilcoxon_improve(m[f"lopo|{form}"].values, m[f"hard|{form}_efl"].values)
            fl_tab.append({"method": f"vs {sname}-N{n} hard (paired)", "formula": form,
                           "MFR": m[f"lopo|{form}"].mean(), "MFR_raw": m[f"hard|{form}_efl"].mean(),
                           "dMFR": m[f"lopo|{form}"].mean() - m[f"hard|{form}_efl"].mean(),
                           "p_less": pl, "p_two": p2,
                           "cliffs": cliffs_delta(m[f"lopo|{form}"].values, m[f"hard|{form}_efl"].values),
                           "n_fl": len(m)})
        for t in TREATS:
            fs = fl_summary(lopo_cc, t, form)
            fs.update({"method": f"LM-CE LOPO (CC-selected) {t}", "formula": form})
            fl_tab.append(fs)
        for (sname, n), ge in efl.groupby(["smoothing", "N"]):
            fs = fl_summary(ge, "hard", form)
            fs.update({"method": f"{sname}-N{n} hard", "formula": form})
            fl_tab.append(fs)
    fl_tab = pd.DataFrame(fl_tab)
    fl_tab.to_csv(OUT / "fl_comparison.csv", index=False, float_format="%.4f")

    # CC comparison: LOPO vs EFL, paired per-version F1 Wilcoxon (two-sided)
    from scipy.stats import wilcoxon
    cc_rows = [{"method": "LM-CE LOPO (CC-selected)", **cc_summary(lopo_cc)}]
    def f1v(g):
        g = g[g.n_cc > 0].sort_values(["prog", "ver"])
        return np.array([prf(a, b, c)[2] for a, b, c in zip(g.tp, g.fp, g.fn)]), g[["prog", "ver"]].values
    lf, lk = f1v(lopo_cc)
    for (sname, n), ge in efl.groupby(["smoothing", "N"]):
        ef, ek = f1v(ge)
        assert (lk == ek).all()
        d = lf - ef
        p = wilcoxon(lf, ef).pvalue if np.any(d != 0) else 1.0
        cc_rows.append({"method": f"{sname}-N{n}", **cc_summary(ge), "F1_macro_diff_LMCE_minus": float(d.mean()),
                        "wilcoxon_p_two_sided": p, "cliffs_LMCE_vs": float(-cliffs_delta(lf, ef))})
    best_global = allcfg.iloc[0]
    gsel = select(lm, cfg_key(best_global))
    cc_rows.append({"method": f"LM-CE GLOBAL BEST (optimistic) {cfg_key(best_global)}", **cc_summary(gsel)})
    cc_tab = pd.DataFrame(cc_rows)
    cc_tab.to_csv(OUT / "cc_comparison.csv", index=False, float_format="%.4f")

    # optimistic global FL best
    gl_fl = []
    for form in FORMS:
        lmf = lm[np.isfinite(lm[f"raw|{form}"])]
        means = lmf.groupby(CFG)[[f"{t}|{form}" for t in TREATS]].mean()
        stacked = means.stack()
        idx = stacked.idxmin()
        k, t = clean(idx[:-1]), idx[-1]
        g = select(lm, k)
        fs = fl_summary(g, t.split("|")[0], form)
        fs.update({"method": f"GLOBAL BEST (optimistic) {k} / {t}", "formula": form})
        gl_fl.append(fs)
    pd.DataFrame(gl_fl).to_csv(OUT / "fl_global_best.csv", index=False, float_format="%.4f")

    # runtime
    t_cfg = lopo_cc.groupby("prog").time_s.agg(["median", "max"])
    t_grid = tim.groupby(["prog", "ver"]).total_s.sum().groupby("prog").agg(["median", "max"])
    t_bld = tim.groupby(["prog", "N"]).build_s.median().unstack()
    rt = pd.concat({"selected_config_s": t_cfg, "full_grid_per_version_s": t_grid}, axis=1)
    rt.to_csv(OUT / "runtime.csv", float_format="%.3f")
    t_bld.to_csv(OUT / "runtime_corpus_build_by_N.csv", float_format="%.3f")

    figures(lm, allcfg, efl_tab, lopo_cc)

    with open(OUT / "summary.json", "w") as fh:
        json.dump({"lopo_cc": cc_summary(lopo_cc), "global_best_cc": {"config": str(cfg_key(best_global)), **cc_summary(gsel)}},
                  fh, indent=1, default=float)
    pd.set_option("display.width", 250)
    print(pd.DataFrame(chosen).to_string())
    print(cc_tab.to_string())
    print(fl_tab.to_string())
    print(pd.DataFrame(gl_fl).to_string())
    print(rt.to_string())
    print(pd.read_csv(OUT / "ablation.csv").to_string())


def figures(lm, allcfg, efl_tab, lopo_cc):
    from plotstyle import SERIES, TEXT2, plt

    fig, ax = plt.subplots(figsize=(6.4, 5.2))
    for f1 in (0.2, 0.4, 0.6, 0.8):
        r = np.linspace(f1 / 2 + 1e-3, 1, 200)
        p = f1 * r / (2 * r - f1)
        ok = (p > 0) & (p <= 1)
        ax.plot(r[ok], p[ok], color="#cccccc", lw=0.8, zorder=0)
        ax.text(1.0, f1 / (2 - f1), f"F1={f1}", fontsize=7, color=TEXT2, va="bottom", ha="right")
    ax.scatter(allcfg.R_micro, allcfg.P_micro, s=6, color="#9c9c9c", alpha=0.35, label="LM-CE, all 540 configs",
               edgecolors="none")
    for _, r in efl_tab.iterrows():
        col = SERIES[0] if "legacy" in r.config else SERIES[1]
        ax.scatter(r.R_micro, r.P_micro, s=36, color=col, edgecolors="white", linewidths=1, zorder=3)
        ax.annotate(r.config.replace("EFL-", ""), (r.R_micro, r.P_micro), xytext=(4, -2), textcoords="offset points",
                    fontsize=6.5, color=TEXT2)
    s = cc_summary(lopo_cc)
    ax.scatter(s["R_micro"], s["P_micro"], s=80, marker="*", color=SERIES[5], edgecolors="white", zorder=4,
               label="LM-CE LOPO (held-out)")
    b = allcfg.iloc[0]
    ax.scatter(b.R_micro, b.P_micro, s=50, marker="D", color=SERIES[6], edgecolors="white", zorder=4,
               label="LM-CE global best (optimistic)")
    ax.scatter([], [], s=36, color=SERIES[0], label="legacy EFL N=1..5")
    ax.scatter([], [], s=36, color=SERIES[1], label="enhanced EFL N=1..5")
    ax.set_xlim(0, 1.02)
    ax.set_ylim(0, 1.02)
    ax.set_xlabel("CC recall (micro)")
    ax.set_ylabel("CC precision (micro)")
    ax.legend(fontsize=7, frameon=False, loc="lower left")
    ax.set_title("CC detection, 127 versions", fontsize=9)
    fig.savefig(OUT / "cc_pr_scatter.png")
    plt.close(fig)

    # AUC by order
    sub = allcfg[(allcfg.decision == "zero") & (allcfg.purify == 0)]
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.4), sharey=True)
    for ax, fo in zip(axes, (0, 1)):
        for k, (var, sm) in enumerate([(v, s) for v in ("pooled", "tmax", "tmean") for s in ("kn", "wb", "add")]):
            g = sub[(sub.variant == var) & (sub.smoothing == sm) & (sub.fo == fo)].sort_values("N")
            ax.plot(g.N, g.AUC_macro, marker="o", ms=3, lw=1.2, color=SERIES[["pooled", "tmax", "tmean"].index(var)],
                    ls=["-", "--", ":"][["kn", "wb", "add"].index(sm)], label=f"{var}/{sm}")
        ax.set_title(f"fail-observed={fo}", fontsize=9)
        ax.set_xlabel("n-gram order N")
        ax.set_xticks([1, 2, 3, 4, 5])
    axes[0].set_ylabel("macro AUC of s(t) vs ground-truth CC")
    axes[1].legend(fontsize=6.5, frameon=False, ncol=1, bbox_to_anchor=(1.0, 1.0), loc="upper left")
    fig.savefig(OUT / "auc_by_order.png")
    plt.close(fig)


if __name__ == "__main__":
    main()
