"""PART 2c - trivial CC baselines, MCC / per-program / per-version tables, and the
coverage-only (order-free) ablation of LM-CE.

  python cc_baselines.py run       # per-version set-ablation + trivial baselines (resumable)
  python cc_baselines.py analyse   # -> results/cc_baselines/ (needs lmce.py outputs)
  python cc_baselines.py           # both

Trivial, label-free baselines (passing tests predicted CC):
  all_pass      every passing test
  core_any      executes >= 1 predicate executed by all failing tests
  core_any_disc same, ignoring predicates executed by every test of the version
  core_all      executes ALL predicates executed by all failing tests
Order ablation, always selected by LOPO (CC micro F1 on 6 programs) inside an equally sized
108-configuration grid (smoothing x variant x fo x decision x purify):
  set    LM-CE on the SET of executed predicates (each once, sorted): coverage only
  N=1    LM-CE unigram: predicate counts, no order
  N=2..5 LM-CE with that order
MCC is 0 when undefined. Macro/per-version values: versions with >= 1 true CC test.
"""
from __future__ import annotations

import _threads  # noqa: F401  (must precede numpy)

import os
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from common import EXCLUDED, PROGRAMS, RESULTS, WORK, cliffs_delta, load_version, version_dirs
from lm import Corpus
from lmce import DECISIONS, MAX_PURIFY, SMOOTHINGS, VARIANTS, Scorer, auc_w, decide
from lmce_analyse import load, select

OUT = RESULTS / "cc_baselines"
VDIR = WORK / "cc_baselines_versions"
CFG = ["smoothing", "N", "variant", "fo", "decision", "purify"]


def run_version(pv):
    prog, ver = pv
    v = load_version(prog, ver)
    pas = ~v.failed
    cov = v.cov > 0
    core = cov[v.failed].all(0)
    disc = core & ~cov.all(0)
    base = {"all_pass": pas.copy(), "core_any": pas & cov[:, core].any(1),
            "core_any_disc": pas & cov[:, disc].any(1), "core_all": pas & cov[:, core].all(1)}

    def counts(m):
        return {"prog": prog, "ver": ver, "tp": int((m & v.cc).sum()), "fp": int((m & ~v.cc).sum()),
                "fn": int((pas & ~m & v.cc).sum()), "n_pass": int(pas.sum()), "n_cc": int((pas & v.cc).sum())}

    brows = [{"method": k, **counts(m)} for k, m in base.items()]
    v.traces = [np.unique(t) for t in v.traces]
    C = Corpus(v, 1)
    pr = np.flatnonzero(~C.failed)
    w = C.mult[pr]
    pos = np.full(len(C.L), -1)
    pos[pr] = np.arange(len(pr))
    idx = pos[C.test_to_u]
    rows = []
    for sm in SMOOTHINGS:
        S = Scorer(C, sm)
        for variant in VARIANTS:
            for fo in (0, 1):
                s0 = S.score(np.zeros(len(pr), bool), variant, fo)
                auc = auc_w(s0, C.cc[pr], w)
                for dec in DECISIONS:
                    for purify in (0, 1):
                        pred = decide(s0, w, dec)[0]
                        for _ in range(MAX_PURIFY if purify else 0):
                            new = decide(S.score(pred, variant, fo), w, dec)[0]
                            if np.array_equal(new, pred):
                                break
                            pred = new
                        m = np.zeros(len(pas), bool)
                        m[pas] = pred[idx[pas]]
                        rows.append({"smoothing": sm, "N": 0, "variant": variant, "fo": fo, "decision": dec,
                                     "purify": purify, "auc": auc, **counts(m)})
    VDIR.mkdir(parents=True, exist_ok=True)
    pd.to_pickle((pd.DataFrame(brows), pd.DataFrame(rows)), VDIR / f"{prog}_v{ver}.pkl")
    return prog, ver


def run_all():
    vers = [pv for pv in version_dirs() if pv not in EXCLUDED and not (VDIR / f"{pv[0]}_v{pv[1]}.pkl").exists()]
    with ProcessPoolExecutor(int(os.environ.get("JOBS", "8"))) as ex:
        for p in ex.map(run_version, vers):
            print(*p, flush=True)


def metrics(tp, fp, fn, n):
    tp, fp, fn, n = float(tp), float(fp), float(fn), float(n)
    tn = n - tp - fp - fn
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    den = np.sqrt((tp + fp) * (tp + fn) * (tn + fp) * (tn + fn))
    return p, r, f, (tp * tn - fp * fn) / den if den > 0 else 0.0


def lopo(df):
    parts, ch = [], []
    for held in PROGRAMS:
        agg = df[df.prog != held].groupby(CFG)[["tp", "fp", "fn"]].sum()
        f1 = 2 * agg.tp / (2 * agg.tp + agg.fp + agg.fn)
        best = f1.idxmax()
        ch.append((held, str(tuple(best))))
        parts.append(select(df[df.prog == held], best))
    return pd.concat(parts), ch


def analyse():
    from scipy.stats import wilcoxon
    OUT.mkdir(parents=True, exist_ok=True)
    pk = [pd.read_pickle(p) for p in sorted(VDIR.glob("*.pkl"))]
    base = pd.concat([a for a, _ in pk])
    setdf = pd.concat([b for _, b in pk])
    df, _ = load()
    efl = df[df.smoothing.str.startswith("EFL")]
    lm = df[~df.smoothing.str.startswith("EFL")].copy()
    lm[["fo", "purify"]] = lm[["fo", "purify"]].astype(int)
    M = {f"trivial {k}": g for k, g in base.groupby("method")}
    for (s, n), g in efl.groupby(["smoothing", "N"]):
        M[f"{s}-N{n}"] = g
    choices = []

    def add(name, d):
        M[name], ch = lopo(d)
        choices.extend({"method": name, "held_out": h, "config": c} for h, c in ch)
    add("LM-CE LOPO (all N)", lm)
    add("LM-CE LOPO set (coverage only)", setdf)
    for n in range(1, 6):
        add(f"LM-CE LOPO N={n}", lm[lm.N == n])
    pd.DataFrame(choices).to_csv(OUT / "lopo_choices.csv", index=False)
    M = {k: g.sort_values(["prog", "ver"]).reset_index(drop=True) for k, g in M.items()}
    keys = M["trivial all_pass"][["prog", "ver"]].values
    per = {}
    for k, g in M.items():
        assert (g[["prog", "ver"]].values == keys).all(), k
        ok = (g.n_cc > 0).values
        per[k] = np.array([metrics(*x) for x in zip(g.tp, g.fp, g.fn, g.n_pass)])[ok]

    def test(a, b):
        return 1.0 if np.allclose(a, b) else float(wilcoxon(a, b).pvalue)

    rows, prog_rows = [], []
    for k, g in M.items():
        p, r, f, m = metrics(g.tp.sum(), g.fp.sum(), g.fn.sum(), g.n_pass.sum())
        x = per[k]
        npred = (g.tp + g.fp).values
        prec = (g.tp / np.maximum(npred, 1)).values[npred > 0]
        rec = {"method": k, "P_micro": p, "R_micro": r, "F1_micro": f, "MCC_micro": m, "P_macro": x[:, 0].mean(),
               "R_macro": x[:, 1].mean(), "F1_macro": x[:, 2].mean(), "MCC_macro": x[:, 3].mean(),
               "n_versions": len(g), "n_macro": len(x), "nonempty_versions": len(prec),
               "P_per_version_mean_nonempty": prec.mean(), "P_per_version_median": np.median(prec),
               "versions_P>=0.9": int((prec >= .9).sum()), "versions_P<0.3": int((prec < .3).sum())}
        for ref in ("trivial all_pass", "LM-CE LOPO set (coverage only)", "LM-CE LOPO N=1"):
            y = per[ref]
            t = {"trivial all_pass": "all", "LM-CE LOPO N=1": "N1"}.get(ref, "set")
            rec[f"dF1_vs_{t}"] = (x[:, 2] - y[:, 2]).mean()
            rec[f"F1_better/worse_vs_{t}"] = f"{int((x[:, 2] > y[:, 2] + 1e-12).sum())}/{int((x[:, 2] < y[:, 2] - 1e-12).sum())}"
            rec[f"p_F1_vs_{t}"] = test(x[:, 2], y[:, 2])
            rec[f"p_MCC_vs_{t}"] = test(x[:, 3], y[:, 3])
            rec[f"cliffs_F1_vs_{t}"] = -cliffs_delta(x[:, 2], y[:, 2])
        rows.append(rec)
        for pg in PROGRAMS:
            q = g[g.prog == pg]
            pp = metrics(q.tp.sum(), q.fp.sum(), q.fn.sum(), q.n_pass.sum())
            npq = (q.tp + q.fp).values
            vp = (q.tp.values / np.maximum(npq, 1))[npq > 0]
            prog_rows.append({"method": k, "program": pg, "P_pooled": pp[0], "R_pooled": pp[1], "F1_pooled": pp[2],
                              "MCC_pooled": pp[3], "P_per_version_mean": vp.mean() if len(vp) else np.nan,
                              "CC_prevalence": q.n_cc.sum() / q.n_pass.sum()})
    res = pd.DataFrame(rows)
    res.to_csv(OUT / "cc_table.csv", index=False, float_format="%.4g")
    pd.DataFrame(prog_rows).to_csv(OUT / "per_program.csv", index=False, float_format="%.4f")
    pd.set_option("display.width", 250)
    print(res.to_string())


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "all"
    if what in ("run", "all"):
        run_all()
    if what in ("analyse", "all"):
        analyse()
