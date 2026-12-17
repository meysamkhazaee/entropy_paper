"""RQ3, confirmation: rank by the fault posterior directly, or treat the detected CC tests first? (preregistration_fresh.md, addendum 6)

Route A  detect, treat, then Ochiai / DStar      (dev: lfp_twostep.py); tau per detector chosen for FL on dev, "never treat" allowed
Route B  detect, treat, then the learned ranker  (dev: lfp_control.py); features recomputed, ranker re-trained on treated dev bugs
Everything is trained on dev only. Dev bugs are treated with detectors that did not see their project; fresh bugs with the frozen detectors.
usage: lfp_rq3_fresh.py freeze            -> lfp_rq3_frozen.json
       lfp_rq3_fresh.py run {dev|fresh}   -> results/lfp_{which}_rq3_frozen/   (dev is in-sample: a check of the code only)
"""
from __future__ import annotations

import json
import pickle
import shutil
import sys
import warnings
from concurrent.futures import ProcessPoolExecutor, as_completed
from multiprocessing import get_context
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import wilcoxon

import evaluate as E
import lfp as L
import lfp_control as K
import lfp_twostep as TS
from lfp_eval import FZ, posterior
from sota_run import dst

warnings.filterwarnings("ignore")
HERE = Path(__file__).resolve().parent
FILE = HERE / "lfp_rq3_frozen.json"
CTX = get_context("fork")
SETS = [*K.ORA, *K.SET]
MARGIN = (.80, 1.25)
lab = lambda v, s: f"{v} > {s}" if isinstance(s, str) else f"{v} > {s[0]}" + (f"@{s[1]}" if s[1] else "") + " > learned"


def load(which):
    D = pickle.load(open(L.CACHE / f"{which}.pkl", "rb"))
    N = D[0]["names"]
    V = {"LFP": [i for i, n in enumerate(N) if not n.startswith("o_")], "LFP-noname": [i for i, n in enumerate(N) if not n.startswith("nm_")],
         "spectra": [i for i, n in enumerate(N) if not n.startswith(("o_", "nm_"))]}
    return D, N, V, [N.index(k) for k in K.SPEC]


def frozen_models():
    m = json.loads((HERE / "lfp_learned_frozen.json").read_text())["models"]["spectra logit"]
    return {"LFP": FZ["LFP"], "LFP-noname": FZ["LFP-noname"], "spectra": m}


def fpost(d, m, N, V, v):
    return posterior(d, m) if "features" in m else posterior(d, {**m, "features": [N[i] for i in V[v]]})


def formula_ranks(D, prob, taus):
    TS.TAUS = taus
    jobs = []
    for d in D:
        pr = {"LFP": prob[d["bug"]]["LFP"], "LFP-noname": prob[d["bug"]]["LFP-noname"], "FPCC": d["fpcc_p"] * d["pas"]}
        if dst(Path(d["path"])).exists():
            pr["TriCoCo"] = np.load(dst(Path(d["path"])))["tricoco_prob"] * d["pas"]
        jobs.append((d["path"], pr, d["cc"] & d["pas"]))
    with ProcessPoolExecutor(2, mp_context=CTX) as ex:
        return dict(zip([d["bug"] for d in D], ex.map(TS.ranks, jobs)))


def treated(D, prob, sc, tmp):
    """feature blocks of all treatments on disk; returns bug -> setting -> block"""
    K.TMP = tmp
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    where = {}
    with ProcessPoolExecutor(2, mp_context=CTX) as ex:
        fs = [ex.submit(K.treat_bug, (d["path"], d["bug"], {(v, "all"): prob[d["bug"]][v] for v in ("LFP", "spectra")}, d["cc"] & d["pas"], d["X"][:, sc])) for d in D]
        for i, f in enumerate(as_completed(fs), 1):
            k, w, err = f.result()
            assert err < 1e-3, (k, err)
            where[k] = w
            print(f"treated {i}/{len(D)} {k}", flush=True)

    def view(d, v, s):
        X = d["X"].copy()
        with np.load(tmp / f"{d['bug']}.npz") as z:
            X[:, sc] = z["b%d" % where[d["bug"]][s if isinstance(s, str) else f"{v}|all|{s[0]}|{s[1]}"]]
        assert np.isfinite(X).all(), (d["bug"], s)
        return {**d, "X": X}
    return view


def freeze():
    D, N, V, sc = load("dev")
    prob = {d["bug"]: {} for d in D}
    for v, c in V.items():
        for h in sorted({d["project"] for d in D}):
            pi = L.fit([d for d in D if d["project"] != h], c, l2=.1)
            for d in D:
                if d["project"] == h:
                    prob[d["bug"]][v] = L.cc_p(d, pi(d))
        m, pi = frozen_models()[v], L.fit(D, c, l2=.1)
        print(v, "refit vs frozen, largest posterior difference", max(np.abs(pi(d) - fpost(d, m, N, V, v)).max() for d in D), flush=True)
    grid = list(TS.TAUS)
    R = formula_ranks(D, prob, grid)
    tau = {}
    for src in ("LFP", "LFP-noname", "FPCC", "TriCoCo"):
        bugs = [b for b in R if (src, "soft", "ochiai", 0) in R[b]]
        for fm in TS.FMS:
            for tr in ("relabel", "clean"):
                tau[f"{src}|{tr}|{fm}"] = min(grid, key=lambda t: np.nanmean([np.log(R[b][src, tr, fm, t]) for b in bugs]))
    view = treated(D, prob, sc, L.CACHE / "rq3_dev")
    rk = {}
    for v in ("LFP", "spectra"):
        for s in SETS:
            pi = L.fit([view(d, v, s) for d in D], V[v], l2=.1)
            rk[lab(v, s)] = dict(features=[N[i] for i in V[v]], mean=pi.mu.tolist(), sd=pi.sd.tolist(), w=pi.net.weight.detach().numpy().ravel().tolist())
            print("ranker", lab(v, s), flush=True)
    FILE.write_text(json.dumps({"trained_on": f"Defects4J v1.2 dev, {len(D)} bugs", "formula_tau": tau, "rankers": rk}) + "\n")
    shutil.rmtree(L.CACHE / "rq3_dev")
    print(json.dumps(tau, indent=1))


def boot(x, seed=0):
    x, r = np.asarray(x), np.random.default_rng(seed)
    q = np.exp(np.quantile(x[r.integers(0, len(x), (10000, len(x)))].mean(1), [.025, .975]))
    return np.exp(x.mean()), q[0], q[1]


def compare(R, H):
    t = []
    for kind, a, b in H:
        z = np.log(R[[a, b]].dropna())
        u = z[a] - z[b]
        g, lo, hi = boot(u)
        t.append(dict(route=kind, direct=a, two_steps=b, n=len(u), direct_better=(u < -1e-12).sum(), direct_worse=(u > 1e-12).sum(), ratio=g, lo=lo, hi=hi,
                      equivalent="yes" if MARGIN[0] <= lo and hi <= MARGIN[1] else "no", gain_excluded="yes" if hi <= MARGIN[1] else "no",
                      p=wilcoxon(u).pvalue if (u != 0).any() else 1.0))
    t = pd.DataFrame(t)
    t["p_holm"] = E.holm(t.p.tolist())
    return t


def run(which):
    Z = json.loads(FILE.read_text())
    D, N, V, sc = load(which)
    M, prob, res = frozen_models(), {}, {}
    for d in D:
        q = {v: fpost(d, M[v], N, V, v) for v in V}
        prob[d["bug"]] = {v: L.cc_p(d, p) for v, p in q.items()}
        res[d["bug"]] = {v + " direct": L.first_rank(d, p) for v, p in q.items()}
    R = formula_ranks(D, prob, sorted(set(Z["formula_tau"].values())))
    for b, r in R.items():
        for fm in TS.FMS:
            res[b][f"{fm} raw"] = r["none", "original", fm, 0]
            for tr in ("relabel", "clean"):
                res[b][f"oracle > {tr} > {fm}"] = r["oracle", tr, fm, 0]
            for src in ("LFP", "LFP-noname", "FPCC", "TriCoCo"):
                if (src, "soft", fm, 0) in r:
                    for tr in ("relabel", "clean"):
                        res[b][f"{src} > {tr} > {fm}"] = r[src, tr, fm, Z["formula_tau"][f"{src}|{tr}|{fm}"]]
                    res[b][f"{src} > soft > {fm}"] = r[src, "soft", fm, 0]
    view = treated(D, prob, sc, L.CACHE / f"rq3_{which}")
    for d in D:
        for v in ("LFP", "spectra"):
            for s in SETS:
                x = view(d, v, s)
                res[d["bug"]][lab(v, s)] = L.first_rank(x, posterior(x, Z["rankers"][lab(v, s)]))
    shutil.rmtree(L.CACHE / f"rq3_{which}")
    T = pd.DataFrame(res).T
    out = HERE / "results" / f"lfp_{which}_rq3_frozen"
    out.mkdir(parents=True, exist_ok=True)
    T.assign(project=[d["project"] for d in D]).to_csv(out / "perbug.csv.gz", index_label="bug")
    a = pd.read_csv(HERE / "results" / f"lfp_{which}_learned_frozen" / "perbug.csv.gz").pivot(index="bug", columns="method", values="rank")
    for n, o in (("LFP direct", "LFP"), ("LFP-noname direct", "LFP-noname"), ("spectra direct", "spectra logit")):
        print("reproduces the earlier run:", n, np.nanmax(np.abs(T[n] - a[o])))
    rows = [dict(method=m, n=T[m].notna().sum(), MFR=T[m].mean(), median=T[m].median(), gmean=np.exp(np.log(T[m]).mean()),
                 **{f"Top{k}": int((T[m] <= k).sum()) for k in (1, 3, 5, 10)}) for m in T]
    H = [("A", f"{v} direct", f"{v} > {tr} > dstar2") for v in ("LFP", "LFP-noname") for tr in ("clean", "soft")]
    H += [("B", f"{v} direct", lab(v, s)) for v in ("LFP", "spectra") for s in (("clean", .9), ("soft", 0), ("relabel", .9))]
    note = "ratio: geometric mean of rank(direct) / rank(two steps), below 1 = direct better, with 95 % bootstrap interval; margin [0.80, 1.25]"
    txt = [f"# RQ3: one posterior or two steps, frozen on dev, on {which}{' (in-sample)' if which == 'dev' else ''}", "", f"tau of route A: {Z['formula_tau']} (2.0 = never treat)", "",
           pd.DataFrame(rows).round(3).to_markdown(index=False), "", "## Secondary hypotheses (addendum 6; Wilcoxon on log rank, Holm over the ten)", "", note, "", compare(T, H).round(4).to_markdown(index=False), ""]
    if which == "fresh":
        keep = np.array([d["project"] != "Closure" for d in D])
        txt += ["## The same without Closure", "", compare(T[keep], H).round(4).to_markdown(index=False), ""]
    (out / "summary.md").write_text("\n".join(txt))
    print("\n".join(txt))


if __name__ == "__main__":
    freeze() if sys.argv[1] == "freeze" else run(sys.argv[2])
