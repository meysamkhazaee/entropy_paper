"""Original (untreated) SBFL ranks on every extracted Defects4J bug: harness sanity check, no CC method involved.
usage: original_ranks.py [OUT_CSV]"""
import sys
import pandas as pd
import evaluate as E
import harness as H

paths = [p for p in H.bug_paths(H.FEATURES_D4J, "defects4j") if p.parent.name in
         ("Chart", "Closure", "Lang", "Math", "Mockito", "Time")]
df = E.run(paths, {}, jobs=4)
o = df[df.method == "__original__"]
cols = ["bug", "project", "label_status", "n_pass", "n_fail", "n_cc", "fl_ok"] + [c for c in o if c.startswith("original_")]
o = o[cols]
if len(sys.argv) > 1:
    o.to_csv(sys.argv[1], index=False)
ok = o[o.fl_ok == True]  # noqa: E712
print(f"bugs {len(df.bug.unique())}, CC-eligible {len(o)}, FL ok {len(ok)}, excluded {(df.method=='__excluded__').sum()}")
for f in H.FORMULAS:
    v = ok[f"original_{f}_first"]
    print(f"{f:8s} MFR {v.mean():8.2f}  median {v.median():6.1f}  Top1 {(v<=1).sum():3d} Top5 {(v<=5).sum():3d} Top10 {(v<=10).sum():3d}  worst-tie MFR {ok[f'original_{f}_first_worst'].mean():8.2f}  cand median {ok[f'original_{f}_n'].median():.0f}")
print("CC prevalence (pooled):", o.n_cc.sum() / o.n_pass.sum(), " bugs with 0 CC:", (o.n_cc == 0).sum())
