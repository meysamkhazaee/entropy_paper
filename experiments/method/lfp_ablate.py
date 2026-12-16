"""Ablations and robustness of LFP on the Defects4J v1.2 dev split (leave-one-project-out). Exploratory."""
import pickle
import warnings

import numpy as np
from scipy.stats import wilcoxon

import lfp as L
from sota_run import dst

warnings.filterwarnings("ignore")
D = pickle.load(open(L.CACHE / "dev.pkl", "rb"))
N = D[0]["names"]
allc = list(range(len(N)))
drop = lambda *p: [i for i in allc if not any(N[i].startswith(q) for q in p)]
ix = lambda *n: [N.index(i) for i in n]
fp = L.f1s([L.conf(d, d["fpcc"]) for d in D])
o = np.array([d["fl0"]["ochiai"]["first"] if d["fl0"] else np.nan for d in D])
H = [d for d in D if dst(L.H.Path(d["path"])).exists()]
tc = {d["bug"]: L.conf(d, np.load(dst(L.H.Path(d["path"])))["tricoco_pred"].astype(bool)) for d in H}
print("TriCoCo on", len(H), "dev bugs: pooled %.3f per-bug %.3f" % L.f1s(list(tc.values()))[:2])
ig = [i for i in allc if "ig" in N[i]]
V = {
    "all": (allc, {}), "all, MLP-8": (allc, dict(hidden=8)), "- names": (drop("nm_"), {}), "- nm_meth": (drop("nm_meth"), {}),
    "- nm_class": (drop("nm_class"), {}), "- method/file spectra": (drop("m_", "f_"), {}), "- info gain": ([i for i in allc if i not in ig], {}),
    "- exec counts": (drop("cnt_"), {}), "dstar+core+names": (ix("dstar", "core", "nm_class", "nm_meth"), {}),
    "names only": (ix("nm_class", "nm_meth"), {}),
}
for n, (c, kw) in V.items():
    for l2 in ((0.1,) if n != "all" else (0.03, 0.1, 0.3)):
        res = L.cv(D, c, l2=l2, **kw)
        per, r = L.report(f"{n} l2={l2}", D, res)
        t = L.f1s([res[b]["conf"] for b in tc])[2]
        tt = L.f1s(list(tc.values()))[2]
        print(f"     F1 vs FPCC +{(per > fp[2]).sum()}/-{(per < fp[2]).sum()} p={wilcoxon(per, fp[2]).pvalue:.2g};  vs TriCoCo +{(t > tt).sum()}/-{(t < tt).sum()} p={wilcoxon(t, tt).pvalue:.2g};"
              f"  rank vs Ochiai +{(r < o).sum()}/-{(r > o).sum()} p={wilcoxon(r, o).pvalue:.2g}", flush=True)
        if n == "all" and l2 == 0.1:
            for pr in sorted({d["project"] for d in D}):
                k = [i for i, d in enumerate(D) if d["project"] == pr]
                print(f"       {pr:8} n={len(k):2} F1 {per[k].mean():.2f} (FPCC {fp[2][k].mean():.2f})  MFR {r[k].mean():6.1f} (Ochiai {o[k].mean():6.1f})  tau {res[D[k[0]]['bug']]['tau']}")
