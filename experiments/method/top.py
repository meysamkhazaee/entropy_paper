"""Rank variants of a dev run. usage: top.py PKL [n]"""
import sys
import pandas as pd
import evaluate as E
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40)
df = pd.read_pickle(sys.argv[1])
if "siemens" in sys.argv[1]:
    df = df[df.bug != "totinfo-2"]
n = int(sys.argv[2]) if len(sys.argv) > 2 else 12
cs = E.cc_summary(df, by_project=False)
print(cs.sort_values("F1", ascending=False).head(n).round(3).to_string())
print(cs[cs.method.isin(["all_pass", "core_all", "tech1", "tech2", "cov_sim"])].round(3).to_string())
ft = E.fl_table(df, formulas=("dstar2", "ochiai"), treatments=("relabel", "clean", "soft", "srelabel"))
for f in ("dstar2", "ochiai"):
    x = ft[ft.formula == f].sort_values("MFR")
    print(x[["method", "treatment", "formula", "bugs", "Top1", "Top3", "Top5", "Top10", "MFR", "MAR", "better", "worse", "p"]].head(n).round(3).to_string())
    print(x[x.method == "original"][["method", "Top1", "Top5", "MFR", "MAR"]].round(3).to_string())
