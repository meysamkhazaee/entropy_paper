"""RQ3, development: rank lines by the fault posterior (direct) or detect CC first, then re-rank with SBFL (two steps)?

Leave-one-project-out on the Defects4J v1.2 dev bugs. Step 1 of the two-step route: CC probability of LFP, LFP-noname, FPCC or
TriCoCo, or the true CC labels (oracle = ceiling of the route). Step 2: Ochiai / DStar after relabel or clean, hard
(p >= tau) or weighted by p (srelabel, soft). To favour the two-step route, tau is chosen for FL (mean log rank) on the
other projects, with out-of-fold posteriors, and tau = "never" is allowed. "@F1" uses the CC-F1 threshold instead.
usage: lfp_twostep.py     -> results/lfp_dev_twostep.txt, results/lfp_dev_twostep.csv
"""
from __future__ import annotations

import pickle
import warnings
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import wilcoxon

import harness as H
import lfp as L
from sota_run import dst

warnings.filterwarnings("ignore")
HERE = Path(__file__).resolve().parent
TAUS = [0.01, 0.03, *map(float, L.TAUS), 0.97, 0.99, 2.0]      # 2.0 = never treat a test
FMS = ("ochiai", "dstar2")


def ranks(args):
    """FL ranks of one bug for every step-1 source, treatment, formula and tau"""
    path, probs, cc = args
    bug, out = H.load(Path(path)), {}

    def put(src, tr, tau, **kw):
        r = H.fl(bug, tr, formulas=FMS, **kw)
        for fm in FMS:
            out[src, tr, fm, tau] = r[fm]["first"] if r else np.nan
    put("none", "original", 0)
    for tr in ("relabel", "clean"):
        put("oracle", tr, 0, pred=cc)
    for src, p in probs.items():
        for tr in ("srelabel", "soft"):
            put(src, tr, 0, pred=p > 0, prob=p)
        for tr in ("relabel", "clean"):
            for t in TAUS:
                put(src, tr, t, pred=p >= t)
    return out


def main():
    D = pickle.load(open(L.CACHE / "dev.pkl", "rb"))
    N = D[0]["names"]
    V = {"LFP": [i for i, n in enumerate(N) if not n.startswith("o_")],
         "LFP-noname": [i for i, n in enumerate(N) if not n.startswith("nm_")]}
    prs = sorted({d["project"] for d in D})
    # post[held-out project h][variant][bug]: trained without h; for bugs of another project q also without q
    post, tauF1 = {h: {v: {} for v in V} for h in prs}, {}
    pair = {}
    for v, c in V.items():
        for i, h in enumerate(prs):
            for q in prs[i:]:
                pair[v, h, q] = pair[v, q, h] = L.fit([d for d in D if d["project"] not in (h, q)], c, l2=0.1)
        for h in prs:
            for d in D:
                post[h][v][d["bug"]] = pair[v, h, d["project"]](d)
            tr = [d for d in D if d["project"] != h]
            tauF1[v, h] = float(L.pick_tau(tr, [L.cc_p(d, pair[v, h, h](d)) for d in tr], "both"))   # as in lfp.cv
    print("models fitted", flush=True)
    jobs, keys = [], []
    for d in D:
        base = {"FPCC": d["fpcc_p"] * d["pas"]}
        if dst(Path(d["path"])).exists():
            base["TriCoCo"] = np.load(dst(Path(d["path"])))["tricoco_prob"] * d["pas"]
        pr = {**base, **{f"{v}|{h}": L.cc_p(d, post[h][v][d["bug"]]) for v in V for h in prs}}
        jobs.append((d["path"], pr, d["cc"] & d["pas"]))
        keys.append(d["bug"])
    with ProcessPoolExecutor(2) as ex:
        R = dict(zip(keys, ex.map(ranks, jobs)))
    res = {}
    for d in D:
        b, h = d["bug"], d["project"]
        r = {"LFP direct": L.first_rank(d, post[h]["LFP"][b]), "LFP-noname direct": L.first_rank(d, post[h]["LFP-noname"][b])}
        for fm in FMS:
            r[f"{fm} raw"] = R[b]["none", "original", fm, 0]
            for tr in ("relabel", "clean"):
                r[f"oracle CC > {tr} {fm}"] = R[b]["oracle", tr, fm, 0]
        res[b] = r
    chosen = {}
    for src in ("LFP", "LFP-noname", "FPCC", "TriCoCo"):
        for fm in FMS:
            for h in prs:
                s = f"{src}|{h}" if src in V else src
                te = [d["bug"] for d in D if d["project"] == h and (s, "soft", fm, 0) in R[d["bug"]]]
                tn = [d["bug"] for d in D if d["project"] != h and (s, "soft", fm, 0) in R[d["bug"]]]
                for tr in ("relabel", "clean"):
                    t = min(TAUS, key=lambda t: np.nanmean([np.log(R[b][s, tr, fm, t]) for b in tn]))
                    chosen.setdefault(f"{src} > {tr} {fm}", []).append(t)
                    for b in te:
                        res[b][f"{src} > {tr} {fm}"] = R[b][s, tr, fm, t]
                        if src in V:
                            res[b][f"{src} > {tr} {fm} @F1"] = R[b][s, tr, fm, min(TAUS, key=lambda x: abs(x - tauF1[src, h]))]
                for tr in ("srelabel", "soft"):
                    for b in te:
                        res[b][f"{src} > {tr} {fm}"] = R[b][s, tr, fm, 0]
    T = pd.DataFrame(res).T
    T.to_csv(HERE / "results" / "lfp_dev_twostep.csv", index_label="bug")
    rows = []
    for m in T.columns:
        x = T[m].dropna()
        row = dict(method=m, n=len(x), MFR=x.mean(), median=x.median(), gmean=np.exp(np.log(x).mean()),
                   **{f"Top{k}": int((x <= k).sum()) for k in (1, 3, 5, 10)})
        for ref in ("LFP direct", "LFP-noname direct"):
            a = T.loc[x.index, ref]
            row[f"{ref}: better/worse"] = f"{(a < x).sum()}/{(a > x).sum()}"
            row["p" if ref == "LFP direct" else "p "] = wilcoxon(np.log(a), np.log(x)).pvalue if (a != x).any() else 1.0
        row["tau per project"] = " ".join(f"{t:g}" for t in chosen.get(m, []))
        rows.append(row)
    txt = pd.DataFrame(rows).round(4).to_markdown(index=False)
    (HERE / "results" / "lfp_dev_twostep.txt").write_text(
        "RQ3 on dev, leave-one-project-out. p: Wilcoxon on log rank, uncorrected. Projects in tau order: " + " ".join(prs) + "\n\n" + txt + "\n")
    print(txt)


if __name__ == "__main__":
    main()
