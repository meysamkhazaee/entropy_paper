"""The six pre-registered primary hypotheses on the fresh set, Holm over all six (preregistration_fresh.md, addendum 3)."""
import pandas as pd
from scipy.stats import wilcoxon
import evaluate as E
a=pd.read_csv('results/lfp_fresh/perbug.csv.gz'); s=pd.read_csv('results/lfp_fresh_sota/perbug.csv.gz')
A=a[a.kind=='cc'].pivot(index='bug',columns='method',values='f1'); S=s[s.kind=='cc'].pivot(index='bug',columns='method',values='f1')
R=a[a.kind=='fl'].pivot(index='bug',columns='method',values='rank').dropna()
H=[]
for m in ('LFP','LFP-noname'):
  H+=[(m,'FPCC F1',A[m],A['FPCC-F1'],1),(m,'TriCoCo F1',S[m],S['tricoco'],1),(m,'Ochiai rank',R[m],R['ochiai'],-1)]
p=[wilcoxon(x,y).pvalue for _,_,x,y,_ in H]
for (m,o,x,y,u),pp,ph in zip(H,p,E.holm(p)): print(m,o,len(x),round(x.mean(),3),round(y.mean(),3),'better',(u*(x-y)>0).sum(),'worse',(u*(x-y)<0).sum(),'p=%.3g holm=%.3g'%(pp,ph))
# does the rerun reproduce the first run on shared bugs, and which are missing
print('missing',sorted(set(A.index)-set(S.index)),'max diff',(A.loc[S.index,['LFP','LFP-noname','FPCC-F1']]-S[['LFP','LFP-noname','FPCC-F1']]).abs().max().max())
