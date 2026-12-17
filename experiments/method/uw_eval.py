"""FPCC, TriCoCo and EVANS on the public GZoltar coverage (uw_build.py), averaged like the papers (authors' Evaluation.py).

usage: uw_eval.py fpcc   data check + label-free methods on all bugs       -> results/uw/fpcc.txt
       uw_eval.py sota   also TriCoCo / EVANS, on bugs where both finished -> results/uw/sota.txt, perbug.csv
FPCC runs with its frozen point (tuned on our own v1.2 dev traces). Nothing is tuned on this data.
"""
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd
from scipy.stats import wilcoxon

import baselines as B
import final as FN
import harness as H
import sota_validate as V
from sota_run import dst

ROOT = H.EP / "work" / "method" / "features_uw"
OUT = H.Path(__file__).resolve().parent / "results" / "uw"
PUB_N = {"tests": 333018, "failing": 5045, "CC": 58524}      # TriCoCo paper, 395 bugs


def free(p):
    b = H.load(p)
    r = dict(bug=b.key, project=b.project, tests=len(b.status), failing=int(b.failing.sum()), CC=int((b.cc == 1).sum()), ok=b.cc_eligible)
    if not b.cc_eligible:
        return r
    y = b.cc[b.passing] == 1
    for n, f in {"FPCC-F1": lambda b: FN.predictor(b, cfg=FN.cfg_of("FPCC-F1")), "cov_sim": B.BASELINES["cov_sim"], "all passing = CC": B.BASELINES["all_pass"]}.items():
        q = f(b)
        e = V.authors_eval(np.asarray(q[0] if isinstance(q, tuple) else q).astype(bool)[b.passing], y)
        r.update({f"{n}|{k}": v for k, v in zip("PRF", e)})
    return r


def table(d, f):
    M = [c[:-2] for c in d.columns if c.endswith("|P")]
    for lab, x in (("all bugs", d), ("bugs with CC tests", d[d.CC > 0] if "CC" in d else d[d.n_cc > 0])):
        print(f"\n## {lab} ({len(x)}): F1 from averaged P and R per project, their mean, and mean per-bug F1", file=f)
        print(f"{'':28}" + " ".join(f"{q:>8}" for q in V.PROJ) + f"{'mean':>8}{'per-bug':>9}", file=f)
        for m in M:
            g = x.groupby("project")[[f"{m}|P", f"{m}|R"]].mean().reindex(V.PROJ)
            s = 200 * g[f"{m}|P"] * g[f"{m}|R"] / (g[f"{m}|P"] + g[f"{m}|R"])
            print(f"{m:28}" + " ".join(f"{v:8.1f}" for v in s) + f"{s.mean():8.1f}{100 * x[m + '|F'].mean():9.1f}", file=f)
        for k, v in V.PUB.items():
            s = [float(i.split("/")[2]) for i in v.split()]
            print(f"{k + ' PUBLISHED':28}" + " ".join(f"{i:8.1f}" for i in s) + f"{np.mean(s):8.1f}", file=f)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    ps = H.bug_paths(ROOT, "d4juw")
    if sys.argv[1] == "fpcc":
        with ProcessPoolExecutor(3) as ex:
            d = pd.DataFrame(ex.map(free, ps))
        with open(OUT / "fpcc.txt", "w") as f:
            print(f"bugs {len(d)}, usable {d.ok.sum()}; totals {d[['tests', 'failing', 'CC']].sum().to_dict()}, paper (395 bugs) {PUB_N}", file=f)
            print("not usable:", " ".join(d[~d.ok].bug), file=f)
            table(d[d.ok], f)
        print(open(OUT / "fpcc.txt").read())
        return
    ps = [p for p in ps if dst(p).exists()]
    with ProcessPoolExecutor(3) as ex:
        d = pd.DataFrame([r for r in ex.map(V.one, ps) if r])
    d.to_csv(OUT / "perbug.csv", index=False)
    with open(OUT / "sota.txt", "w") as f:
        print(f"bugs {len(d)}; one failing test: {(d.n_fail == 1).sum()}; EVANS score AUC (median) {d.auc_all.median():.2f}", file=f)
        table(d, f)
        for o in ("TriCoCo", "EVANS ours (same>.5)"):
            a, b = d["FPCC-F1|F"], d[o + "|F"]
            print(f"FPCC vs {o}: better {(a > b).sum()} worse {(a < b).sum()} p={wilcoxon(a, b).pvalue:.3g} (uncorrected)", file=f)
    print(open(OUT / "sota.txt").read())


if __name__ == "__main__":
    main()
