"""Effect of the execution-order features (dev, leave-one-project-out, l2 fixed at 0.1). Exploratory."""
import pickle
import warnings

import numpy as np
from scipy.stats import wilcoxon

import lfp as L

warnings.filterwarnings("ignore")
D = pickle.load(open(L.CACHE / "dev.pkl", "rb"))
N = D[0]["names"]
allc = list(range(len(N)))
drop = lambda *p: [i for i in allc if not any(N[i].startswith(q) for q in p)]
fp = L.f1s([L.conf(d, d["fpcc"]) for d in D])[2]
o = np.array([d["fl0"]["ochiai"]["first"] if d["fl0"] else np.nan for d in D])
V = {"spectra": drop("nm_", "o_"), "spectra+order": drop("nm_"), "spectra+names": drop("o_"), "spectra+names+order": allc,
     "spectra+order - recency": drop("nm_", "o_rec", "o_fst"), "spectra+order - surprisal": drop("nm_", "o_sur", "o_psur"),
     "spectra+order - transitions": drop("nm_", "o_tr"), "order only": [i for i in allc if N[i].startswith("o_")],
     "names+order - surprisal": drop("o_sur", "o_psur")}
R = {}
for n, c in V.items():
    res = L.cv(D, c, l2=0.1)
    per, r = L.report(n, D, res)
    R[n] = per, r
    print(f"     F1 vs FPCC +{(per > fp).sum()}/-{(per < fp).sum()} p={wilcoxon(per, fp).pvalue:.2g};  rank vs Ochiai +{(r < o).sum()}/-{(r > o).sum()} p={wilcoxon(r, o).pvalue:.2g}", flush=True)
for a, b in (("spectra+order", "spectra"), ("spectra+names+order", "spectra+names"), ("spectra+names+order", "spectra+order"),
             ("spectra+order", "spectra+order - surprisal")):
    (f1, r1), (f2, r2) = R[a], R[b]
    print(f"{a} vs {b}: F1 +{(f1 > f2).sum()}/-{(f1 < f2).sum()} p={wilcoxon(f1, f2).pvalue:.2g}; rank +{(r1 < r2).sum()}/-{(r1 > r2).sum()} p={wilcoxon(r1, r2).pvalue:.2g}")
for nm in ("spectra+order", "spectra+names+order"):
    w = L.fit(D, V[nm], l2=0.1).net.weight.detach().numpy().ravel()
    print(nm, "weights:", " ".join(f"{N[V[nm][i]]}={w[i]:+.2f}" for i in np.argsort(-abs(w))[:16]))
