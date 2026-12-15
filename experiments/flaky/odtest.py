import pandas as pd, glob, os, numpy as np, warnings; warnings.filterwarnings("ignore")
from scipy.stats import wilcoxon
df=pd.concat([pd.read_csv(f) for f in glob.glob("experiments/flaky/results_od_effect/*/perbug.csv") if os.path.getsize(f)>2],ignore_index=True)
import csv
st={}
for r in csv.DictReader(open("work/flaky/data/idoft_pr-data.csv")):
    u=r["PR Link"].strip().rstrip("/").split("/")
    if len(u)>3 and u[-2]=="pull": st.setdefault((u[-3].lower(),u[-1]),set()).add(r["Status"])
df["status"]=[("Accepted" if "Accepted" in st.get((pj.split("@")[0].lower(),str(pr)),()) else ("Opened" if (pj.split("@")[0].lower(),str(pr)) in st else "?")) for pj,pr in zip(df.project,df.pr)]
print(df.groupby("status").size())
dev=(df.project=="fastjson")|df.project.str.split("@").str[1].fillna("").str[:7].isin(["12969f2","fcded16"])
for name,s in [("dev",df[dev]),("test",df[~dev]),("test-Accepted",df[~dev&(df.status=="Accepted")]),("test-Opened",df[~dev&(df.status=="Opened")])]:
    ok=s.dropna(subset=["m_ochiai"]); g=ok.groupby(["project","pr"])
    print(f"\n=== {name}: usable tests {len(ok)}, fixes {g.ngroups}, projects {ok.project.nunique()}")
    M=["rrf_tlm_failonly","tlm","failpoint","count","ochiai","dstar","diverge","ngram","rrf_ngram_failonly"]
    for lv in "lmc":
        pf={m:g[f"{lv}_{m}"].mean() for m in M}
        print(lv+": "+"  ".join(f"{m}={pf[m].mean():.1f}/T1 {(pf[m]<=1).sum()}/T5 {(pf[m]<=5).sum()}/T10 {(pf[m]<=10).sum()}" for m in M))
        if name.startswith("test"):
            for b in ["failpoint","ochiai","diverge","count"]:
                for prim in ["rrf_tlm_failonly","tlm"]:
                    d=pf[prim]-pf[b]
                    try: p=wilcoxon(pf[prim],pf[b]).pvalue
                    except Exception: p=float('nan')
                    print(f"   {prim} vs {b}: better {(d<0).sum()} worse {(d>0).sum()} tie {(d==0).sum()} p={p:.3g}")
