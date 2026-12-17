"""Why is LFP's pooled CC F1 weak? Dev only, leave-one-project-out (weights and every threshold come from the other projects).

usage: lfp_pooled.py    -> results/lfp_dev_pooled.{txt,csv}
"""
import pickle
import warnings

import numpy as np
import pandas as pd

import lfp as L

warnings.filterwarnings("ignore")
D = pickle.load(open(L.CACHE / "dev.pkl", "rb"))
N = D[0]["names"]
SETS = {"LFP": [i for i, n in enumerate(N) if not n.startswith("o_")], "LFP-noname": [i for i, n in enumerate(N) if not n.startswith("nm_")]}
GRID = np.unique(np.r_[0, 1e-4, 1e-3, .003, .01, .02, .03, L.TAUS, .97, .99])
out, rows = [], []


def say(*a):
    out.append(" ".join(map(str, a)))
    print(out[-1], flush=True)


def pooled(T):
    tp, fp, fn = np.array(T, float).sum(0)
    return f"pooled {2 * tp / (2 * tp + fp + fn):.3f} (P {tp / max(tp + fp, 1):.3f} R {tp / max(tp + fn, 1):.3f})  per-bug {L.f1s(T)[1]:.3f}"


say(f"{len(D)} dev bugs, leave-one-project-out")
say("all passing = CC:", pooled([L.conf(d, d["pas"]) for d in D]))
say("FPCC:", pooled([L.conf(d, d["fpcc"]) for d in D]))
for name, cols in SETS.items():
    say("\n##", name)
    P, conf = {}, {k: {} for k in ("both", "pooled", "perbug")}
    for h in sorted({d["project"] for d in D}):
        tr, te = [d for d in D if d["project"] != h], [d for d in D if d["project"] == h]
        pi = L.fit(tr, cols, l2=.1)
        ptr = [L.cc_p(d, pi(d)) for d in tr]
        # counts for every threshold on the training bugs; CC iff p >= t (t = 0: every passing test)
        G = np.array([[L.conf(d, (p >= t) & d["pas"]) for d, p in zip(tr, ptr)] for t in GRID], float)
        po = 2 * G[..., 0].sum(1) / np.maximum((2 * G[..., 0] + G[..., 1] + G[..., 2]).sum(1), 1)
        pb = np.array([L.f1s(g)[1] for g in G])
        tau = {k: GRID[int(np.argmax(v))] for k, v in (("both", po + pb), ("pooled", po), ("perbug", pb))}
        for d in te:
            q = P[d["bug"]] = L.cc_p(d, pi(d))
            for k, t in tau.items():
                conf[k][d["bug"]] = L.conf(d, (q >= t) & d["pas"])
        say(f"  held out {h}: tau", {k: float(v) for k, v in tau.items()})
    for k in conf:
        say(f"threshold tuned for {k}:", pooled([conf[k][d["bug"]] for d in D]))
    say("one oracle threshold for all bugs (upper bound):")
    sweep = [[L.conf(d, (P[d["bug"]] >= t) & d["pas"]) for d in D] for t in GRID]
    b = int(np.argmax([L.f1s(s)[0] for s in sweep]))
    say(f"  tau {GRID[b]}:", pooled(sweep[b]))
    say("oracle threshold per bug (upper bound):", pooled([max((s[i] for s in sweep), key=lambda c: 2 * c[0] / max(2 * c[0] + c[1] + c[2], 1)) for i in range(len(D))]))
    for i, d in enumerate(D):
        p, y = P[d["bug"]][d["pas"]], d["cc"][d["pas"]]
        tp, fp, fn = conf["both"][d["bug"]]
        r = pd.Series(p).rank().to_numpy()
        n1, n0 = y.sum(), (~y).sum()
        auc = (r[y].sum() - n1 * (n1 + 1) / 2) / (n1 * n0) if n1 and n0 else np.nan
        rows.append(dict(method=name, bug=d["bug"], project=d["project"], passing=len(y), cc=int(n1), tp=tp, fp=fp, fn=fn, auc=auc,
                         p_cc=np.median(p[y]) if n1 else np.nan, p_non=np.median(p[~y]) if n0 else np.nan))
    t = pd.DataFrame([r for r in rows if r["method"] == name])
    t["err"] = t.fp + t.fn
    t = t.sort_values("err", ascending=False)
    say(f"errors: {t.err.sum()} in total, top 5 bugs {t.err[:5].sum() / t.err.sum():.0%}, top 10 {t.err[:10].sum() / t.err.sum():.0%}; "
        f"missed CC {t.fn.sum()} vs false alarms {t.fp.sum()}; median AUC {t.auc.median():.3f}")
    say(t.head(15).round(3).to_markdown(index=False))
    for lab, k in (("without the 5 worst bugs", 5), ("without the 10 worst bugs", 10)):
        say(lab + " (post hoc):", pooled(t[["tp", "fp", "fn"]].to_numpy()[k:]))
pd.DataFrame(rows).to_csv("results/lfp_dev_pooled.csv", index=False)
open("results/lfp_dev_pooled.txt", "w").write("\n".join(out) + "\n")
