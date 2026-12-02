"""PART 3 - reconcile the old thesis metric "EFL detected fault / faults".

Old thesis table (per program, detected / faults): printtokens 10/11, printtokens2 10/10,
schedule 10/10, schedule2 10/10, totinfo 20/23, tcas 48/51, replace 35/36, total 143/151.

For the legacy (and, for reference, enhanced) EFL outputs we evaluate several candidate
definitions of "detected" per version (fault = any summary.json fault_predicate_id):
  cand_any   : a fault predicate occurs in the max-score candidate n-grams of ANY failing target
  cand_best  : ... of the best target (the one with most detected CC)
  topK_best  : fault predicate within the top-K of the best target's predicate ranking
               (tie-averaged rank <= K)
  topK_any   : ... of ANY failing target
  ranked_best: fault predicate appears anywhere in the best target's ranking
  executed   : some failing test executes a fault predicate (upper bound of every definition)
"""
from __future__ import annotations

import _threads  # noqa: F401  (must precede numpy)

import json

import numpy as np
import pandas as pd

from common import DATA, EXCLUDED, PROGRAMS, RESULTS, load_efl_cache, version_dirs

THESIS = {"printtokens": (10, 11), "printtokens2": (10, 10), "schedule": (10, 10), "schedule2": (10, 10),
          "totinfo": (20, 23), "tcas": (48, 51), "replace": (35, 36)}
KS = (1, 3, 5, 10)


def tie_rank(pred_ranking, faults):
    scores = [s for _, s in pred_ranking]
    hits = [s for p, s in pred_ranking if p in faults]
    if not hits:
        return np.inf
    b = max(hits)
    higher = sum(1 for s in scores if s > b + 1e-12 * max(abs(b), 1e-3))
    ties = sum(1 for s in scores if abs(s - b) <= 1e-12 * max(abs(b), 1e-3))
    return higher + (ties + 1) / 2


def evaluate(alg, n):
    cache = load_efl_cache(alg, n)
    rows = []
    for prog, ver in version_dirs():
        key = f"{prog}/v{ver}"
        if key not in cache:
            continue
        summ = json.loads((DATA / prog / f"v{ver}" / "full/summary.json").read_text())
        faults = {f"P{x}" for x in summ.get("fault_predicate_ids", [])}
        rec = cache[key]
        tg = rec["targets"]
        best = next((t for t in tg if t["name"] == rec["best_target"]), None)
        cand_hit = [any(set(ng) & faults for ng in t["candidates"]) for t in tg]
        ranks = [tie_rank(t["pred_ranking"], faults) for t in tg]
        brank = tie_rank(best["pred_ranking"], faults) if best else np.inf
        r = {"alg": alg, "N": n, "prog": prog, "ver": ver, "exact": (prog, ver) not in EXCLUDED,
             "has_fault_pred": bool(faults),
             "cand_any": any(cand_hit), "cand_best": bool(best) and any(set(ng) & faults for ng in best["candidates"]),
             "cand_frac_targets": float(np.mean(cand_hit)) if cand_hit else 0.0,
             "ranked_best": np.isfinite(brank), "best_rank": brank, "executed": any(np.isfinite(ranks))}
        for k in KS:
            r[f"top{k}_best"] = brank <= k
            r[f"top{k}_any"] = any(x <= k for x in ranks)
        rows.append(r)
    return pd.DataFrame(rows)


def main():
    out = RESULTS / "thesis_metric"
    out.mkdir(parents=True, exist_ok=True)
    frames = [evaluate(a, n) for a in ("legacy", "enhanced") for n in range(1, 6)]
    df = pd.concat(frames)
    df.to_csv(out / "per_version.csv", index=False)
    defs = ["cand_any", "cand_best", "top1_best", "top3_best", "top5_best", "top10_best",
            "top1_any", "top3_any", "top5_any", "top10_any", "ranked_best", "executed"]
    tab = []
    for (a, n), g in df.groupby(["alg", "N"]):
        for d in defs:
            row = {"alg": a, "N": n, "definition": d}
            tot_hit = tot = 0
            l1 = 0
            for prog in PROGRAMS:
                gp = g[g.prog == prog]
                h = int(gp[d].sum())
                row[prog] = f"{h}/{len(gp)}"
                tot_hit += h
                tot += len(gp)
                l1 += abs(h / max(len(gp), 1) - THESIS[prog][0] / THESIS[prog][1])
            row["total"] = f"{tot_hit}/{tot}"
            row["rate"] = tot_hit / tot
            row["L1_rate_gap_vs_thesis"] = l1
            tab.append(row)
    tab = pd.DataFrame(tab)
    thesis_row = {"alg": "THESIS", "N": "-", "definition": "old table",
                  **{p: f"{a}/{b}" for p, (a, b) in THESIS.items()}, "total": "143/151", "rate": 143 / 151,
                  "L1_rate_gap_vs_thesis": 0.0}
    tab = pd.concat([pd.DataFrame([thesis_row]), tab])
    tab.to_csv(out / "definitions.csv", index=False, float_format="%.3f")
    print(tab[tab.alg.isin(["THESIS", "legacy"]) & tab.N.isin(["-", 3])].to_string())
    print(tab.sort_values("L1_rate_gap_vs_thesis").head(12).to_string())


if __name__ == "__main__":
    main()
