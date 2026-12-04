"""Print CC + FL summaries of a saved dev run. usage: summ.py PKL [formulas] [--proj]"""
import sys
import pandas as pd
import evaluate as E
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40); pd.set_option("display.max_rows", 500)
df = pd.read_pickle(sys.argv[1])
excl = [b for b in ["totinfo-2"] if "Siemens" in sys.argv[1] or "siemens" in sys.argv[1]]
df = df[~df.bug.isin(excl)]
fs = tuple(sys.argv[2].split(",")) if len(sys.argv) > 2 and not sys.argv[2].startswith("--") else ("dstar2",)
cs = E.cc_summary(df, by_project="--proj" in sys.argv)
print(cs.round(3).to_string())
ft = E.fl_table(df, formulas=fs, treatments=("relabel", "clean", "soft", "srelabel"))
print(ft[["method", "treatment", "formula", "bugs", "Top1", "Top3", "Top5", "Top10", "MFR", "MAR", "better", "worse", "p"]].round(3).to_string())
