"""PART 2 - n-gram language-model cross-entropy (LM-CE) CC detector: per-version runner.

For every version and every configuration
    smoothing in {kn, wb, add} x N in 1..5 x variant in {pooled, tmax, tmean}
    x fail_observed in {0, 1} x decision in {zero, otsu, gmm} x purify in {0, 1}
compute the CC score of every passing test, the predicted CC set, CC confusion counts and
the predicate-level FL rank of Ochiai / DStar2 under several treatments.

Score (bits / token, higher = more failure-like):
    s(t) = H_P(t) - H_F(t),   H_M(t) = -(1/|t|) sum_i log2 P_M(w_i | w_{i-N+1..i-1})
  * H_P uses M_P (passing traces) with exact leave-one-out (lm.Corpus.logp_loo).
  * pooled: M_F trained on all failing traces.
  * tmax / tmean: one M_F per unique failing trace (target); s = max_f / mean_f of
    H_P - H_{F_f}. At most MAX_TARGETS targets (largest multiplicity first).
  * fail_observed: only N-grams that occur in the failing training traces (pooled) or in
    the target trace contribute to the sums (normalisation stays 1/|t|).
Purification: M_P is retrained without the currently predicted CC tests and all passing
tests are rescored, until the predicted set is unchanged (cap 5 rounds).
Decision on the per-test score distribution of the version's passing tests:
  zero (s > 0), otsu (Otsu threshold, 256 bins), gmm (2-component 1-D Gaussian mixture,
  posterior of the high-mean component > 0.5).
CC probability for soft weighting:
  gmm posterior; sig = logistic((s - theta) / tau), theta = the decision threshold,
  tau = std(s) / 4.
Treatments (passing test weight in the spectrum): hard = 0 for predicted CC; soft_X_w =
1 - w * prob_X(t) for every passing test (w in {1, 0.5}).
"""
from __future__ import annotations

import _threads  # noqa: F401  (must precede numpy)

import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd
import scipy.sparse as sp

from common import EXCLUDED, WORK, load_efl_cache, load_version, rank_metrics, sbfl, version_dirs
from lm import Corpus

SMOOTHINGS = ("kn", "wb", "add")
ORDERS = (1, 2, 3, 4, 5)
VARIANTS = ("pooled", "tmax", "tmean")
DECISIONS = ("zero", "otsu", "gmm")
FL_FORMULAS = ("ochiai", "dstar2")
MAX_TARGETS = 100
MAX_PURIFY = 5


# ------------------------------------------------------------------ decisions
def otsu(s, w, bins=256):
    lo, hi = s.min(), s.max()
    if hi - lo < 1e-12:
        return hi + 1.0
    h, edges = np.histogram(s, bins=bins, range=(lo, hi), weights=w)
    c = (edges[:-1] + edges[1:]) / 2
    w0 = np.cumsum(h)
    w1 = w0[-1] - w0
    m0 = np.cumsum(h * c)
    mt = m0[-1]
    with np.errstate(divide="ignore", invalid="ignore"):
        mu0 = m0 / w0
        mu1 = (mt - m0) / w1
        between = w0 * w1 * (mu0 - mu1) ** 2
    between = np.nan_to_num(between, nan=-1)
    k = int(np.argmax(between))
    return edges[k + 1]


def gmm2(s, w, iters=200):
    """Weighted 2-component 1-D GMM; returns posterior of the high-mean component."""
    if s.max() - s.min() < 1e-12:
        return np.zeros_like(s), np.inf
    o = np.argsort(s)
    cw = np.cumsum(w[o]) / w.sum()
    mu = np.array([s[o][np.searchsorted(cw, 0.25)], s[o][min(np.searchsorted(cw, 0.75), len(s) - 1)]], float)
    if abs(mu[1] - mu[0]) < 1e-9:
        mu = np.array([s.min(), s.max()], float)
    var = np.full(2, max(np.var(s), 1e-8))
    pi = np.array([0.5, 0.5])
    for _ in range(iters):
        ll = -0.5 * (s[:, None] - mu) ** 2 / var - 0.5 * np.log(2 * np.pi * var) + np.log(pi)
        m = ll.max(1, keepdims=True)
        r = np.exp(ll - m)
        r /= r.sum(1, keepdims=True)
        rw = r * w[:, None]
        nk = rw.sum(0) + 1e-12
        mu_new = (rw * s[:, None]).sum(0) / nk
        var = np.maximum((rw * (s[:, None] - mu_new) ** 2).sum(0) / nk, 1e-8 * max(np.var(s), 1e-12) + 1e-12)
        pi = nk / nk.sum()
        if np.allclose(mu_new, mu, atol=1e-10):
            mu = mu_new
            break
        mu = mu_new
    hi = int(np.argmax(mu))
    post = r[:, hi]
    # threshold = smallest s with posterior > 0.5 (for the logistic prob)
    pos = s[post > 0.5]
    theta = pos.min() if len(pos) else np.inf
    return post, theta


def decide(s, w, how):
    if how == "zero":
        theta = 0.0
        pred = s > 0
        post = None
    elif how == "otsu":
        theta = otsu(s, w)
        pred = s >= theta
        post = None
    else:
        post, theta = gmm2(s, w)
        pred = post > 0.5
    return pred, theta, post


def probs(s, w, theta, post):
    tau = max(np.sqrt(np.cov(s, aweights=w)) / 4 if len(s) > 1 else 1.0, 1e-6)
    th = theta if np.isfinite(theta) else s.max() + 1
    sig = 1 / (1 + np.exp(-np.clip((s - th) / tau, -50, 50)))
    if post is None:
        post, _ = gmm2(s, w)
    return {"gmm": post, "sig": sig}


# ------------------------------------------------------------------ scoring
class Scorer:
    def __init__(self, C: Corpus, smoothing: str):
        self.C, self.sm = C, smoothing
        self.pas_rows = np.flatnonzero(~C.failed)
        self.fail_rows = np.flatnonzero(C.failed)
        wF = np.where(C.failed, C.mult, 0.0)
        lpF = C.logp(wF, smoothing)
        self.maskF = (C.M[self.fail_rows].sum(0).A1 > 0).astype(float)
        self.HF = C.H_from_logp(lpF)[self.pas_rows]
        self.HF_fo = C.H_from_logp(lpF, self.maskF)[self.pas_rows]
        order = self.fail_rows[np.argsort(-C.mult[self.fail_rows], kind="stable")][:MAX_TARGETS]
        self.targets = order
        Mp = C.M[self.pas_rows]
        self.Mp = Mp
        HFt, HFt_fo = [], []
        for f in order:
            w = np.zeros(len(C.L))
            w[f] = 1.0
            lp = C.logp(w, smoothing)
            mf = (C.M[f].toarray().ravel() > 0).astype(float)
            HFt.append(-(Mp @ lp) / C.L[self.pas_rows])
            HFt_fo.append(-(Mp @ (lp * mf)) / C.L[self.pas_rows])
        self.HFt = np.array(HFt).T          # [pass, targets]
        self.HFt_fo = np.array(HFt_fo).T
        self.Mask = (C.M[order] > 0).astype(float).T.tocsc()  # [U, targets]
        self._cache = {}

    def HP(self, excluded: np.ndarray):
        """excluded: bool over passing rows removed from M_P training. Returns dict."""
        key = excluded.tobytes()
        if key in self._cache:
            return self._cache[key]
        C = self.C
        w = np.where(C.failed, 0.0, C.mult)
        w[self.pas_rows[excluded]] = 0.0
        loo = (w >= 1).astype(float)
        lp = C.logp_loo(w, self.sm, loo)
        H = C.H_from_nz(lp)[self.pas_rows]
        H_fo = C.H_from_nz(lp, self.maskF)[self.pas_rows]
        X = sp.csr_matrix((C.nz_c * lp, (C.nz_r, C.nz_u)), shape=C.M.shape)[self.pas_rows]
        H_fo_t = -np.asarray((X @ self.Mask).todense()) / C.L[self.pas_rows][:, None]
        out = (H, H_fo, H_fo_t)
        if len(self._cache) > 64:
            self._cache.clear()
        self._cache[key] = out
        return out

    def score(self, excluded, variant, fo):
        H, H_fo, H_fo_t = self.HP(excluded)
        if variant == "pooled":
            return (H_fo - self.HF_fo) if fo else (H - self.HF)
        st = (H_fo_t - self.HFt_fo) if fo else (H[:, None] - self.HFt)
        return st.max(1) if variant == "tmax" else st.mean(1)


def fl_ranks(v, pass_w_test, formula):
    return rank_metrics(sbfl(v.cov, v.failed.astype(float), pass_w_test, formula), v.fault_mask)["rank"]


def auc_w(s, y, w):
    order = np.argsort(s, kind="stable")
    s, y, w = s[order], y[order], w[order]
    # average ranks with weights (ties)
    uniq, inv = np.unique(s, return_inverse=True)
    wsum = np.bincount(inv, weights=w)
    cum = np.cumsum(wsum) - wsum
    rank_mid = cum + (wsum + 1) / 2
    r = rank_mid[inv]
    wp, wn = w[y].sum(), w[~y].sum()
    if wp == 0 or wn == 0:
        return np.nan
    return ((r * w)[y].sum() - wp * (wp + 1) / 2) / (wp * wn)


def run_version(pv):
    prog, ver = pv
    t0 = time.time()
    v = load_version(prog, ver)
    pas_t = ~v.failed
    base_pass = pas_t.astype(float)
    rows = []
    raw = {f: fl_ranks(v, base_pass, f) for f in FL_FORMULAS}
    timing = []
    for N in ORDERS:
        tb = time.time()
        C = Corpus(v, N)
        t_build = time.time() - tb
        pr = np.flatnonzero(~C.failed)
        y = C.cc[pr]
        w = C.mult[pr]
        for sm in SMOOTHINGS:
            ts = time.time()
            S = Scorer(C, sm)
            t_models = time.time() - ts
            none = np.zeros(len(pr), bool)
            for variant in VARIANTS:
                for fo in (0, 1):
                    ta = time.time()
                    s0 = S.score(none, variant, fo)
                    t_score = time.time() - ta + t_models / 6 + t_build / 18
                    auc = auc_w(s0, y, w)
                    for dec in DECISIONS:
                        for purify in (0, 1):
                            tp_ = time.time()
                            s = s0
                            pred, theta, post = decide(s, w, dec)
                            it = 0
                            if purify:
                                while it < MAX_PURIFY:
                                    it += 1
                                    s = S.score(pred, variant, fo)
                                    new, theta, post = decide(s, w, dec)
                                    if np.array_equal(new, pred):
                                        break
                                    pred = new
                            pb = probs(s, w, theta, post)
                            # map to tests
                            u_of_test = C.test_to_u
                            pos_in_pr = np.full(len(C.L), -1)
                            pos_in_pr[pr] = np.arange(len(pr))
                            idx = pos_in_pr[u_of_test]
                            pred_t = np.zeros(len(v.test_ids), bool)
                            pred_t[pas_t] = pred[idx[pas_t]]
                            rec = {"prog": prog, "ver": ver, "smoothing": sm, "N": N, "variant": variant,
                                   "fo": fo, "decision": dec, "purify": purify, "iters": it,
                                   "auc": auc,
                                   "tp": int((pred_t & v.cc & pas_t).sum()),
                                   "fp": int((pred_t & ~v.cc & pas_t).sum()),
                                   "fn": int((~pred_t & v.cc & pas_t).sum()),
                                   "n_pass": int(pas_t.sum()), "n_cc": int((v.cc & pas_t).sum()),
                                   "time_s": t_score + (time.time() - tp_)}
                            for f in FL_FORMULAS:
                                rec[f"raw|{f}"] = raw[f]
                                rec[f"hard|{f}"] = fl_ranks(v, base_pass * ~pred_t, f)
                                for pname in ("gmm", "sig"):
                                    p_t = np.zeros(len(v.test_ids))
                                    p_t[pas_t] = pb[pname][idx[pas_t]]
                                    for ww in (1.0, 0.5):
                                        rec[f"soft_{pname}_{ww}|{f}"] = fl_ranks(v, base_pass * (1 - ww * p_t), f)
                            rows.append(rec)
            timing.append({"prog": prog, "ver": ver, "N": N, "smoothing": sm, "build_s": t_build,
                           "models_s": t_models, "total_s": time.time() - ts})
    # existing EFL predictions on the same footing
    for alg in ("legacy", "enhanced"):
        for n in range(1, 6):
            cache = load_efl_cache(alg, n)
            key = f"{prog}/v{ver}"
            if cache is None or key not in cache:
                continue
            det = set(cache[key]["detected_cc"])
            pred_t = np.array([t in det for t in v.test_ids]) & pas_t
            rec = {"prog": prog, "ver": ver, "smoothing": f"EFL-{alg}", "N": n, "variant": "-", "fo": -1,
                   "decision": "-", "purify": -1, "iters": 0, "auc": np.nan,
                   "tp": int((pred_t & v.cc).sum()), "fp": int((pred_t & ~v.cc).sum()),
                   "fn": int((~pred_t & v.cc & pas_t).sum()), "n_pass": int(pas_t.sum()),
                   "n_cc": int((v.cc & pas_t).sum()), "time_s": np.nan}
            for f in FL_FORMULAS:
                rec[f"raw|{f}"] = raw[f]
                rec[f"hard|{f}"] = fl_ranks(v, base_pass * ~pred_t, f)
            rows.append(rec)
    out = WORK / "lmce_versions"
    out.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_pickle(out / f"{prog}_v{ver}.pkl")
    pd.DataFrame(timing).to_pickle(out / f"{prog}_v{ver}_timing.pkl")
    return prog, ver, time.time() - t0


def main():
    jobs = int(os.environ.get("JOBS", "10"))
    only = sys.argv[1:]  # optional prog/vK filters
    vers = [pv for pv in version_dirs() if pv not in EXCLUDED]
    if only:
        vers = [pv for pv in vers if f"{pv[0]}/v{pv[1]}" in only or pv[0] in only]
    done = WORK / "lmce_versions"
    vers = [pv for pv in vers if not (done / f"{pv[0]}_v{pv[1]}.pkl").exists()]
    # biggest first for load balance
    size = {p: i for i, p in enumerate(["replace", "printtokens2", "printtokens", "totinfo", "schedule2", "schedule", "tcas"])}
    vers.sort(key=lambda pv: size[pv[0]])
    print(f"{len(vers)} versions to run", flush=True)
    with ProcessPoolExecutor(jobs) as ex:
        for prog, ver, dt in ex.map(run_version, vers):
            print(f"{prog} v{ver}: {dt:.1f}s", flush=True)


if __name__ == "__main__":
    main()
