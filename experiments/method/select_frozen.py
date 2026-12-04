"""Pre-registered selection on Defects4J dev: F1 point = max pooled micro F1 (ties: MCC);
FL point = min DStar MFR over (variant, treatment in relabel/clean) with MFR <= original. Writes frozen.json.
usage: select_frozen.py DEV_PKL [--write]"""
import json
import sys
from dataclasses import asdict
from pathlib import Path

import pandas as pd

import evaluate as E
import gridfinal

pd.set_option("display.width", 250)
df = pd.read_pickle(sys.argv[1])
cfgs = gridfinal.configs()
d = df[df.method.isin(list(cfgs) + ["__original__"])]
cs = E.cc_summary(d, by_project=False).sort_values(["F1", "MCC"], ascending=False)
print(cs.head(10).round(3).to_string())
f1 = cs.iloc[0].method
ft = E.fl_table(d, formulas=("dstar2",), treatments=("relabel", "clean"))
orig = ft[ft.method == "original"].MFR.iloc[0]
cand = ft[(ft.method != "original") & (ft.MFR <= orig)].sort_values(["MFR", "Top1"], ascending=[True, False])
print("original DStar MFR", orig)
print(cand.head(10).round(3).to_string())
flm, flt = cand.iloc[0].method, cand.iloc[0].treatment
frozen = {"selected_on": str(sys.argv[1]), "dev_bugs": int(d[d.method == "__original__"].bug.nunique()),
          "points": {"FPCC-F1": {"cfg": asdict(cfgs[f1]), "variant": f1, "treatment": "relabel"},
                     "FPCC-FL": {"cfg": asdict(cfgs[flm]), "variant": flm, "treatment": flt}}}
print(json.dumps(frozen, indent=1))
if "--write" in sys.argv:
    (Path(__file__).with_name("frozen.json")).write_text(json.dumps(frozen, indent=1) + "\n")
