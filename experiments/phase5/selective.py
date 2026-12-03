"""PART 4 - selective CC treatment (Siemens only).

Motivation (PART 1): CC-aware SBFL only helps where the predicted CC set has per-version
precision >= ~0.9, and detector precision varies a lot across versions. So: apply a CC
treatment to version v only if a label-free reliability signal says the detector is
probably precise there, else keep raw SBFL.

  python selective.py            # per-version runs (resumable) + analysis
  python selective.py run        # per-version runs only  -> work/phase5/selective_versions/
  python selective.py analyse    # analysis only          -> results/selective/

Per version (127 exact-oracle versions):
  * detectors: LM-CE (N=2, tmean, fail-observed, Otsu; smoothing add or kn = the family
    LOPO picked in every fold of PART 2) and enhanced EFL N=1 / N=2 (cached detected_cc).
  * prediction sets (B2): the detectors' own sets; LM-CE ∩ enhanced N=1; LM-CE tests with
    GMM posterior >= c (c in 0.9/0.95/0.99); top-k most failure-like passing tests by the
    LM-CE score with k = round(a * #failing), a in 0.1/0.25/0.5/1.
  * label-free reliability signals (B1), all "higher = more reliable" as used by the policy:
    Otsu between-class variance ratio (eta), bimodality coefficient, GMM separation
    (Ashman's D), margin (pooled LOO score: median over predicted CC minus median over
    failing tests, in passing-score std units; closer to 0 / positive = CC look like
    failures), -fraction predicted, Jaccard(LM-CE, enhanced N=1), and for EFL sets
    -fraction predicted.
  * treatments T: relabel (predicted CC count as failing), hard (dropped), soft0.5 (pass
    weight 0.5); FL at predicate level (first-fault rank, MAR, EXAM) for Ochiai, DStar2, Op2,
    Tarantula.
Policy (B3): (signal, prediction set, T, tau): apply T with that set iff signal(v) >= tau,
else raw. tau is a quantile (0, 0.1, ..., 0.9) of the signal over the *training* versions;
"never" (= raw) is always a candidate. Chosen per formula by leave-one-program-out on mean
first-fault rank, exactly like PART 2; the global best over all versions is reported
separately as optimistic.
"""
from __future__ import annotations

import _threads  # noqa: F401  (must precede numpy)

import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from common import (DATA, EXCLUDED, FORMULAS, PROGRAMS, RESULTS, WORK, cliffs_delta, load_efl_cache, load_version,
                    sbfl, version_dirs)
from lm import Corpus
from lmce import Scorer, gmm2, otsu

OUT = RESULTS / "selective"
VDIR = WORK / "selective_versions"
LM_CFGS = {"lmce_add": "add", "lmce_kn": "kn"}
GMM_CS = (0.9, 0.95, 0.99)
TOPK_AS = (0.1, 0.25, 0.5, 1.0)
TREATS = ("relabel", "hard", "soft0.5")
TAU_QS = tuple(np.round(np.arange(0, 1.0, 0.1), 2))


# ------------------------------------------------------------------ ranks
def all_ranks(scores, fault_mask):
    """(first-fault rank, mean rank over all fault predicates, EXAM); tie-averaged."""
    n = len(scores)
    if n == 0 or not fault_mask.any():
        return np.nan, np.nan, np.nan
    s = np.where(np.isfinite(scores), scores, 1e300)
    ss = np.sort(s)[::-1]
    ranks = []
    for f in s[fault_mask]:
        tol = 1e-12 * max(abs(f), 1e-3)
        higher = np.sum(ss > f + tol)
        ties = np.sum(np.abs(ss - f) <= tol)
        ranks.append(higher + (ties + 1) / 2.0)
    r = float(min(ranks))
    return r, float(np.mean(ranks)), r / n


def treat_weights(failed, pred, treat):
    fw = failed.astype(float)
    pw = (~failed).astype(float)
    if treat == "relabel":
        fw = fw + pred
        pw = pw * ~pred
    elif treat == "hard":
        pw = pw * ~pred
    elif treat == "soft0.5":
        pw = pw * (1 - 0.5 * pred)
    return fw, pw


# ------------------------------------------------------------------ signals
def wstats(s, w):
    m = np.average(s, weights=w)
    d = s - m
    var = np.average(d ** 2, weights=w)
    sd = np.sqrt(var)
    if sd < 1e-12:
        return m, 0.0, 0.0, 0.0
    skew = np.average(d ** 3, weights=w) / sd ** 3
    kurt = np.average(d ** 4, weights=w) / sd ** 4 - 3
    return m, sd, skew, kurt


def otsu_eta(s, w, theta):
    lo = s < theta
    if lo.all() or (~lo).all():
        return 0.0
    m = np.average(s, weights=w)
    w0, w1 = w[lo].sum(), w[~lo].sum()
    m0, m1 = np.average(s[lo], weights=w[lo]), np.average(s[~lo], weights=w[~lo])
    tot = np.average((s - m) ** 2, weights=w)
    return float(w0 * w1 / (w0 + w1) ** 2 * (m0 - m1) ** 2 / tot) if tot > 0 else 0.0


def bimodality(s, w):
    n = w.sum()
    _, sd, skew, kurt = wstats(s, w)
    if sd == 0 or n < 4:
        return 0.0
    return float((skew ** 2 + 1) / (kurt + 3 * (n - 1) ** 2 / ((n - 2) * (n - 3))))


def gmm_sep(s, w):
    post, _ = gmm2(s, w)
    if not np.any(post > 0) or np.all(post > 0.999999):
        return 0.0
    r1 = post * w
    r0 = (1 - post) * w
    if r1.sum() < 1e-9 or r0.sum() < 1e-9:
        return 0.0
    m1, m0 = np.average(s, weights=r1), np.average(s, weights=r0)
    v1, v0 = np.average((s - m1) ** 2, weights=r1), np.average((s - m0) ** 2, weights=r0)
    return float(np.sqrt(2) * abs(m1 - m0) / np.sqrt(v1 + v0 + 1e-12))


# ------------------------------------------------------------------ per-version run
def run_version(pv):
    prog, ver = pv
    t0 = time.time()
    v = load_version(prog, ver)
    pas = ~v.failed
    nT = len(v.test_ids)
    nfail = int(v.failed.sum())
    sets, signals, scores_t = {}, {}, {}

    C = Corpus(v, 2)
    pr = np.flatnonzero(~C.failed)
    w_pr = C.mult[pr]
    pos_in_pr = np.full(len(C.L), -1)
    pos_in_pr[pr] = np.arange(len(pr))
    idx = pos_in_pr[C.test_to_u]

    for name, sm in LM_CFGS.items():
        S = Scorer(C, sm)
        s = S.score(np.zeros(len(pr), bool), "tmean", 1)
        theta = otsu(s, w_pr)
        pred_u = s >= theta
        post, _ = gmm2(s, w_pr)
        st = np.full(nT, -np.inf)
        st[pas] = s[idx[pas]]
        scores_t[name] = st
        pt = np.zeros(nT, bool)
        pt[pas] = pred_u[idx[pas]]
        sets[name] = pt
        post_t = np.zeros(nT)
        post_t[pas] = post[idx[pas]]
        for c in GMM_CS:
            sets[f"{name}_gmm{c}"] = pas & (post_t >= c)
        # top-k most failure-like passing tests (k relative to #failing tests)
        order = np.argsort(-st, kind="stable")
        for a in TOPK_AS:
            k = max(1, int(round(a * nfail)))
            m = np.zeros(nT, bool)
            m[order[:k]] = True
            sets[f"{name}_top{a}"] = m & pas
        # pooled leave-one-out score for passing AND failing tests (margin signal)
        wP = np.where(C.failed, 0.0, C.mult)
        wF = np.where(C.failed, C.mult, 0.0)
        HP = C.H_from_nz(C.logp_loo(wP, sm, (wP >= 1).astype(float)))
        HF = C.H_from_nz(C.logp_loo(wF, sm, (wF >= 1).astype(float)))
        sp_ = (HP - HF)
        sp_t = sp_[C.test_to_u]
        sd_pass = np.std(sp_t[pas]) + 1e-12
        if pt.any() and nfail:
            margin = (np.median(sp_t[pt]) - np.median(sp_t[v.failed])) / sd_pass
        else:
            margin = -np.inf
        signals[f"{name}:otsu_eta"] = otsu_eta(s, w_pr, theta)
        signals[f"{name}:bimodality"] = bimodality(s, w_pr)
        signals[f"{name}:gmm_sep"] = gmm_sep(s, w_pr)
        signals[f"{name}:margin"] = float(margin)
        signals[f"{name}:neg_frac_pred"] = -float(pt.sum() / max(pas.sum(), 1))

    for n in (1, 2):
        cache = load_efl_cache("enhanced", n)
        det = set(cache[f"{prog}/v{ver}"]["detected_cc"]) if cache and f"{prog}/v{ver}" in cache else set()
        sets[f"enh{n}"] = np.array([t in det for t in v.test_ids]) & pas
        signals[f"enh{n}:neg_frac_pred"] = -float(sets[f"enh{n}"].sum() / max(pas.sum(), 1))
    for name in LM_CFGS:
        sets[f"{name}&enh1"] = sets[name] & sets["enh1"]
        a, b = sets[name], sets["enh1"]
        u = (a | b).sum()
        signals[f"{name}:jaccard_enh1"] = float((a & b).sum() / u) if u else 0.0

    rec = {"prog": prog, "ver": ver, "n_pass": int(pas.sum()), "n_fail": nfail,
           "n_cc": int((v.cc & pas).sum()), "signals": signals, "sets": {}, "ranks": {}}
    for f in FORMULAS:
        rec["ranks"][("raw", "-", f)] = all_ranks(sbfl(v.cov, v.failed.astype(float), pas.astype(float), f),
                                                  v.fault_mask)
    for name, m in sets.items():
        rec["sets"][name] = {"n_pred": int(m.sum()), "tp": int((m & v.cc).sum()), "fp": int((m & ~v.cc).sum())}
        for t in TREATS:
            fw, pw = treat_weights(v.failed, m, t)
            for f in FORMULAS:
                rec["ranks"][(name, t, f)] = all_ranks(sbfl(v.cov, fw, pw, f), v.fault_mask)
    VDIR.mkdir(parents=True, exist_ok=True)
    pd.to_pickle(rec, VDIR / f"{prog}_v{ver}.pkl")
    return prog, ver, time.time() - t0


def run_all():
    vers = [pv for pv in version_dirs() if pv not in EXCLUDED]
    vers = [pv for pv in vers if not (VDIR / f"{pv[0]}_v{pv[1]}.pkl").exists()]
    print(f"{len(vers)} versions to run", flush=True)
    with ProcessPoolExecutor(int(os.environ.get("JOBS", "8"))) as ex:
        for prog, ver, dt in ex.map(run_version, vers):
            print(f"{prog} v{ver}: {dt:.1f}s", flush=True)


# ------------------------------------------------------------------ analysis
def load_all():
    recs = [pd.read_pickle(p) for p in sorted(VDIR.glob("*.pkl"))]
    recs.sort(key=lambda r: (PROGRAMS.index(r["prog"]), r["ver"]))
    return recs


def wilcoxon(treat, raw):
    from scipy.stats import wilcoxon as w
    d = np.asarray(treat) - np.asarray(raw)
    if np.allclose(d, 0):
        return 1.0, 1.0
    return (float(w(treat, raw, alternative="less").pvalue), float(w(treat, raw).pvalue))


def summarise(rk, raw, applied, sets_used, cc_info, label, formula):
    """rk/raw: [V, 3] (first rank, MAR, EXAM) arrays."""
    pl, p2 = wilcoxon(rk[:, 0], raw[:, 0])
    tp = sum(cc_info[i][s]["tp"] for i, s in enumerate(sets_used) if applied[i])
    fp = sum(cc_info[i][s]["fp"] for i, s in enumerate(sets_used) if applied[i])
    precs = [cc_info[i][s]["tp"] / (cc_info[i][s]["tp"] + cc_info[i][s]["fp"])
             for i, s in enumerate(sets_used) if applied[i] and (cc_info[i][s]["tp"] + cc_info[i][s]["fp"]) > 0]
    r = rk[:, 0]
    return {"method": label, "formula": formula, "n": len(r),
            "MFR": r.mean(), "MFR_raw": raw[:, 0].mean(), "dMFR": r.mean() - raw[:, 0].mean(),
            "MAR": rk[:, 1].mean(), "MAR_raw": raw[:, 1].mean(),
            "Top1": np.mean(r <= 1), "Top3": np.mean(r <= 3), "Top5": np.mean(r <= 5), "Top10": np.mean(r <= 10),
            "Top1_raw": np.mean(raw[:, 0] <= 1), "Top5_raw": np.mean(raw[:, 0] <= 5),
            "EXAM": rk[:, 2].mean(), "EXAM_raw": raw[:, 2].mean(),
            "p_less": pl, "p_two": p2, "p_less_bonf4": min(1.0, 4 * pl), "p_two_bonf4": min(1.0, 4 * p2),
            "cliffs": cliffs_delta(r, raw[:, 0]),
            "coverage": float(np.mean(applied)), "n_applied": int(np.sum(applied)),
            "applied_P_micro": tp / (tp + fp) if tp + fp else np.nan,
            "applied_P_mean": float(np.mean(precs)) if precs else np.nan,
            "better": int((r < raw[:, 0]).sum()), "worse": int((r > raw[:, 0]).sum()),
            "worse_applied": int(((r > raw[:, 0]) & applied).sum())}


def single_direct_mapping(prog, ver):
    """Exactly one non-cosmetic change, mapped by exact_line or enclosing_statement."""
    meta = json.loads((DATA / prog / f"v{ver}" / "full/metadata.json").read_text())
    rules = [r for r in meta["fault_mapping_rules"] if r != "cosmetic"]
    return len(rules) == 1 and rules[0] in ("exact_line", "enclosing_statement")


def analyse():
    from scipy.stats import spearmanr
    OUT.mkdir(parents=True, exist_ok=True)
    recs = load_all()
    V = len(recs)
    progs = np.array([r["prog"] for r in recs])
    set_names = list(recs[0]["sets"])
    sig_names = list(recs[0]["signals"])
    sig = np.array([[r["signals"][s] for s in sig_names] for r in recs], float)
    sig = np.where(np.isfinite(sig), sig, -1e9)
    cc_info = [r["sets"] for r in recs]
    print(f"{V} versions, {len(set_names)} prediction sets, {len(sig_names)} signals")

    # ---- B1: signal vs per-version precision (Spearman), for the base sets
    rows = []
    for sname in ["lmce_add", "lmce_kn", "enh1", "enh2", "lmce_add&enh1", "lmce_add_gmm0.99", "lmce_add_top0.25"]:
        prec = np.array([(r["sets"][sname]["tp"] / (r["sets"][sname]["tp"] + r["sets"][sname]["fp"]))
                         if r["sets"][sname]["n_pred"] else np.nan for r in recs])
        ok = np.isfinite(prec)
        for j, g in enumerate(sig_names):
            rho, p = spearmanr(sig[ok, j], prec[ok])
            rows.append({"prediction_set": sname, "signal": g, "n_versions": int(ok.sum()),
                         "spearman_rho": rho, "p": p,
                         "mean_precision": float(np.nanmean(prec)),
                         "frac_versions_P>=0.9": float(np.mean(prec[ok] >= 0.9))})
    corr = pd.DataFrame(rows)
    corr.to_csv(OUT / "signal_precision_spearman.csv", index=False, float_format="%.4f")

    # ---- B2: precision of the prediction sets
    prow = []
    for sname in set_names:
        tp = sum(r["sets"][sname]["tp"] for r in recs)
        fp = sum(r["sets"][sname]["fp"] for r in recs)
        ncc = sum(r["n_cc"] for r in recs)
        precs = np.array([r["sets"][sname]["tp"] / r["sets"][sname]["n_pred"] for r in recs if r["sets"][sname]["n_pred"]])
        prow.append({"prediction_set": sname, "P_micro": tp / (tp + fp) if tp + fp else np.nan,
                     "R_micro": tp / ncc, "pred_total": tp + fp,
                     "versions_nonempty": len(precs), "P_per_version_mean": precs.mean() if len(precs) else np.nan,
                     "P_per_version_median": np.median(precs) if len(precs) else np.nan,
                     "frac_versions_P>=0.9": float(np.mean(precs >= 0.9)) if len(precs) else np.nan})
    ncc, npas = sum(r["n_cc"] for r in recs), sum(r["n_pass"] for r in recs)
    prev = np.array([r["n_cc"] / r["n_pass"] for r in recs])
    prow.append({"prediction_set": "trivial: all passing tests", "P_micro": ncc / npas, "R_micro": 1.0,
                 "pred_total": npas, "versions_nonempty": len(prev), "P_per_version_mean": prev.mean(),
                 "P_per_version_median": np.median(prev), "frac_versions_P>=0.9": float(np.mean(prev >= 0.9))})
    for pg in PROGRAMS:  # pooled precision per program
        for row in prow[:-1]:
            t = [r["sets"][row["prediction_set"]] for r in recs if r["prog"] == pg]
            n = sum(x["n_pred"] for x in t)
            row[f"P_{pg}"] = sum(x["tp"] for x in t) / n if n else np.nan
        prow[-1][f"P_{pg}"] = (sum(r["n_cc"] for r in recs if r["prog"] == pg)
                               / sum(r["n_pass"] for r in recs if r["prog"] == pg))
    pd.DataFrame(prow).to_csv(OUT / "prediction_set_precision.csv", index=False, float_format="%.4f")

    # rank tensors: R[set, treat, formula] -> [V, 3]
    raw = {f: np.array([r["ranks"][("raw", "-", f)] for r in recs]) for f in FORMULAS}
    R = {(s, t, f): np.array([r["ranks"][(s, t, f)] for r in recs]) for s in set_names for t in TREATS for f in FORMULAS}

    def policy_ranks(s, t, f, j, tau, mask):
        apply = sig[mask, j] >= tau
        rk = np.where(apply[:, None], R[(s, t, f)][mask], raw[f][mask])
        return rk, apply

    def best_policy(f, mask):
        best = (raw[f][mask][:, 0].mean(), ("raw", "-", None, np.inf))
        for j, g in enumerate(sig_names):
            taus = sorted(set(np.quantile(sig[mask, j], TAU_QS)))
            for s in set_names:
                for t in TREATS:
                    Rm = R[(s, t, f)][mask][:, 0]
                    rawm = raw[f][mask][:, 0]
                    for tau in taus:
                        apply = sig[mask, j] >= tau
                        val = np.where(apply, Rm, rawm).mean()
                        if val < best[0] - 1e-12:
                            best = (val, (s, t, j, tau))
        return best

    n_search = {"all": 1 + sum(len(set(np.quantile(sig[:, j], TAU_QS))) for j in range(len(sig_names)))
                * len(set_names) * len(TREATS),
                "grid": 1 + len(sig_names) * len(set_names) * len(TREATS) * len(TAU_QS)}
    direct = np.array([single_direct_mapping(r["prog"], r["ver"]) for r in recs])

    def apply_policy(pol, f, mask):
        s, t, j, tau = pol
        if s == "raw":
            return raw[f][mask], np.zeros(mask.sum(), bool), ["raw"] * mask.sum()
        rk, ap = policy_ranks(s, t, f, j, tau, mask)
        return rk, ap, [s] * mask.sum()

    def pol_str(pol):
        s, t, j, tau = pol
        return "raw" if s == "raw" else f"{sig_names[j]} >= {tau:.4g} -> {t} with {s}"

    results, choices, per_version = [], [], []
    for f in FORMULAS:
        rk_all = np.zeros((V, 3))
        ap_all = np.zeros(V, bool)
        used = ["raw"] * V
        for held in PROGRAMS:
            tr = progs != held
            te = progs == held
            val, pol = best_policy(f, tr)
            rk, ap, us = apply_policy(pol, f, te)
            rk_all[te] = rk
            ap_all[te] = ap
            for i, u in zip(np.flatnonzero(te), us):
                used[i] = u
            choices.append({"formula": f, "held_out": held, "policy": pol_str(pol), "train_MFR": val,
                            "train_MFR_raw": raw[f][tr][:, 0].mean(),
                            "held_out_coverage": float(ap.mean()) if len(ap) else 0.0})
        results.append(summarise(rk_all, raw[f], ap_all, used, cc_info, "selective LOPO", f))
        # leakage check: selection must not change when the held-out program's outcomes are destroyed
        saved = {k: v.copy() for k, v in R.items() if k[2] == f}
        for held in PROGRAMS:
            te = progs == held
            before = best_policy(f, ~te)
            rng = np.random.default_rng(0)
            for k in saved:
                R[k][te] = rng.permutation(1000)[:te.sum()][:, None]
            after = best_policy(f, ~te)
            for k in saved:
                R[k][te] = saved[k][te]
            assert before == after, f"held-out data influenced the policy ({f}, {held})"
        sub = direct
        results.append(summarise(rk_all[sub], raw[f][sub], ap_all[sub], [used[i] for i in np.flatnonzero(sub)],
                                 [cc_info[i] for i in np.flatnonzero(sub)],
                                 "selective LOPO, subset: single exact_line/enclosing_statement change", f))
        for i, r in enumerate(recs):
            per_version.append({"formula": f, "prog": r["prog"], "ver": r["ver"], "raw_rank": raw[f][i, 0],
                                "lopo_rank": rk_all[i, 0], "applied": bool(ap_all[i]), "set": used[i]})
        # optimistic global best
        allm = np.ones(V, bool)
        val, pol = best_policy(f, allm)
        rk, ap, us = apply_policy(pol, f, allm)
        res = summarise(rk, raw[f], ap, us, cc_info, f"global best (optimistic): {pol_str(pol)}", f)
        results.append(res)
        # reference: always-on (non-selective) treatment with the best single (set, T), LOPO-free
        for s in ["lmce_add", "enh1", "lmce_add&enh1", "lmce_add_gmm0.99", "lmce_add_top0.25"]:
            for t in TREATS:
                results.append(summarise(R[(s, t, f)], raw[f], np.ones(V, bool), [s] * V, cc_info,
                                         f"always {t} with {s}", f))
    res = pd.DataFrame(results)
    res.to_csv(OUT / "selective_results.csv", index=False, float_format="%.4f")
    pd.DataFrame(choices).to_csv(OUT / "lopo_choices.csv", index=False, float_format="%.4f")
    pd.DataFrame(per_version).to_csv(OUT / "per_version_lopo.csv", index=False, float_format="%.4f")

    # per-program effect of the LOPO policy (Ochiai, DStar2)
    pv = pd.DataFrame(per_version)
    pp = pv.groupby(["formula", "prog"]).agg(raw_MFR=("raw_rank", "mean"), lopo_MFR=("lopo_rank", "mean"),
                                             coverage=("applied", "mean"),
                                             better=("lopo_rank", lambda x: 0), n=("raw_rank", "size")).reset_index()
    b = pv.assign(better=pv.lopo_rank < pv.raw_rank, worse=pv.lopo_rank > pv.raw_rank)
    bw = b.groupby(["formula", "prog"])[["better", "worse"]].sum().reset_index()
    pp = pp.drop(columns="better").merge(bw, on=["formula", "prog"])
    pp.to_csv(OUT / "per_program_lopo.csv", index=False, float_format="%.4f")

    summary = {"n_versions": V, "n_single_direct_mapping": int(direct.sum()),
               "combinations_searched_per_fold_and_formula": n_search, "signals": sig_names, "prediction_sets": set_names, "treatments": TREATS,
               "tau_quantiles": list(TAU_QS)}
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1))
    pd.set_option("display.width", 250)
    pd.set_option("display.max_colwidth", 90)
    cols = ["method", "formula", "MFR", "MFR_raw", "MAR", "MAR_raw", "Top1", "Top1_raw", "Top5", "Top5_raw",
            "EXAM", "p_less", "p_two", "cliffs", "coverage", "applied_P_micro", "better", "worse"]
    print(res[res.method.str.startswith(("selective", "global"))][cols].to_string())
    print(pd.DataFrame(choices).to_string())
    print(corr[corr.prediction_set.isin(["lmce_add", "enh1"])].to_string())


def leaktest():
    """GT CC labels must not reach scores, sets, signals or ranks: permute them and compare."""
    import selective as me
    real = load_version
    for pv in [("tcas", 1), ("schedule", 2), ("totinfo", 5), ("printtokens2", 4)]:
        out = []
        for flip in (False, True):
            def fake(prog, ver, flip=flip):
                v = real(prog, ver)
                if flip:
                    v.cc = ~v.cc
                return v
            me.load_version = fake
            me.run_version(pv)
            out.append(pd.read_pickle(me.VDIR / f"{pv[0]}_v{pv[1]}.pkl"))
        me.load_version = real
        me.run_version(pv)
        a, b = out
        assert a["signals"] == b["signals"]
        assert all(np.allclose(a["ranks"][k], b["ranks"][k], equal_nan=True) for k in a["ranks"])
        assert all(a["sets"][k]["n_pred"] == b["sets"][k]["n_pred"] for k in a["sets"])
        print(pv, "independent of GT CC labels")


def main():
    what = sys.argv[1] if len(sys.argv) > 1 else "all"
    if what in ("run", "all"):
        run_all()
    if what == "leaktest":
        leaktest()
    if what in ("analyse", "all"):
        analyse()


if __name__ == "__main__":
    main()
