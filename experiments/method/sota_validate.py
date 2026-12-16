"""Validity check of the TriCoCo / EVANS re-implementations against what the papers report (uses v1.2 only).

Needs no new training: works on the cached scores of sota_run.py. Reports, per Defects4J project,
  1. P / R / F1 under the authors' per-bug evaluation (Evaluation.py: no CC and none predicted = 1/1/1), averaged;
  2. purity of the EVANS high-confidence negatives (HN, k = 0.2) against Table VIII of the paper;
  3. AUC of the EVANS score and an ORACLE ceiling: the best threshold of each bug chosen with the ground truth,
     in both score directions. No decision rule on these scores can exceed the oracle.
The oracle is a diagnostic only, never a compared method.
"""
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd
from scipy.stats import rankdata

import final as FN
import harness as H
from sota_run import dst

PROJ = ["Chart", "Closure", "Lang", "Math", "Mockito", "Time"]
PUB = {"TriCoCo": "90/59/71 76/35/48 96/48/64 93/30/46 72/32/44 55/63/58",
       "EVANS": "73/70/71 67/70/68 66/68/67 77/73/75 77/75/76 69/41/52"}
PURITY = [95.55, 89.68, 91.65, 89.04, 93.27, 99.39]


def authors_eval(pred, y):
    a, b, c = y.sum(), pred.sum(), (pred & y).sum()
    if a == 0:
        return (1., 1., 1.) if b == 0 else (0., 0., 0.)
    if b == 0 or c == 0:
        return 0., 0., 0.
    p, r = c / b, c / a
    return p, r, 2 * p * r / (p + r)


def auc(s, y):
    if y.all() or not y.any():
        return np.nan
    r = rankdata(s)
    n1 = y.sum()
    return (r[y].sum() - n1 * (n1 + 1) / 2) / (n1 * (~y).sum())


def oracle(s, y, cand):
    """best achievable (P, R, F1) over all thresholds on s, only `cand` tests may be predicted CC"""
    best = authors_eval(np.zeros(len(y), bool), y)
    for t in np.unique(s[cand]):
        e = authors_eval(cand & (s >= t), y)
        if e[2] > best[2]:
            best = e
    return best


def one(p):
    bug = H.load(p)
    if not bug.cc_eligible:
        return None
    z = np.load(dst(p))
    pas = bug.passing
    n = len(pas)
    y = bug.cc[pas] == 1
    s = z["evans_prob"][pas]  # HN tests carry exactly 0
    hn = s == 0 if s.any() else np.zeros(len(s), bool)
    unl = ~hn
    out = dict(bug=bug.key, project=bug.project, n_fail=int(bug.failing.sum()), n_pass=int(pas.sum()), n_cc=int(y.sum()),
               hn=int(hn.sum()), hn_expected=int(0.2 * len(s)), hn_rp=int((hn & ~y).sum()), auc_all=auc(s, y), auc_unl=auc(s[unl], y[unl]))
    preds = {"TriCoCo": z["tricoco_pred"].astype(bool)[pas], "EVANS ours (same>.5)": z["evans_pred"].astype(bool)[pas],
             "EVANS all unlabelled = CC": unl,
             "FPCC-F1": np.asarray(FN.predictor(bug, cfg=FN.cfg_of("FPCC-F1"))[0]).astype(bool)[pas], "all passing = CC": np.ones(pas.sum(), bool)}
    res = {k: authors_eval(v, y) for k, v in preds.items()}
    res["EVANS ORACLE same"] = oracle(s, y, unl)
    res["EVANS ORACLE different"] = oracle(-s, y, unl)
    for k, v in res.items():
        out.update({f"{k}|P": v[0], f"{k}|R": v[1], f"{k}|F": v[2]})
    return out


def main():
    ps = [p for p in FN.paths("all") if dst(p).exists()]
    with ProcessPoolExecutor(3) as ex:
        d = pd.DataFrame([r for r in ex.map(one, ps) if r])
    d.to_csv(H.Path(__file__).resolve().parent / "results" / "sota_validate.csv", index=False)
    print("bugs", len(d), " with no CC:", int((d.n_cc == 0).sum()), " HN mismatch:", int((d.hn != d.hn_expected).sum()), " single failing test:", int((d.n_fail == 1).sum()))
    for lab, x in (("all bugs", d), ("bugs with CC", d[d.n_cc > 0])):
        print(f"\n## {lab}: mean per-bug P/R/F1 (authors' Evaluation.py)\n{'':28}" + " ".join(f"{q:>9}" for q in PROJ))
        for m in [c[:-2] for c in d.columns if c.endswith("|P")]:
            print(f"{m:28}" + " ".join("{:>9}".format("/".join(f"{100 * x.loc[x.project == q, f'{m}|{k}'].mean():.0f}" for k in "PRF")) for q in PROJ))
        for k, v in PUB.items():
            print(f"{k + ' PUBLISHED':28}" + " ".join(f"{i:>9}" for i in v.split()))
    g = d.groupby("project")
    print("\n## HN purity (RP share, %)")
    print(pd.DataFrame(dict(hn=g.hn.sum(), pooled=100 * g.hn_rp.sum() / g.hn.sum(),
                            per_bug=d[d.hn > 0].assign(q=100 * d.hn_rp / d.hn.clip(lower=1)).groupby("project").q.mean(),
                            base_rate=100 * (1 - g.n_cc.sum() / g.n_pass.sum())), index=PROJ).assign(published=PURITY).round(1))
    print("\n## AUC of the EVANS score"); print(d.groupby([d.project, d.n_fail.gt(1).map({True: ">1 fail", False: "1 fail"})])[["auc_all", "auc_unl"]].mean().unstack().round(2))


if __name__ == "__main__":
    main()
