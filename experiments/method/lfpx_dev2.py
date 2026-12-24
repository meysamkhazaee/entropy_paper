"""usage: lfpx_dev2.py NAME ...   variants of the linear posterior, leave-one-project-out on the development bugs"""
import pickle, sys, time
import numpy as np
import lfpx as M

D = M.load()
N = list(D[0]["names"])
CTX = ("one_fail", "tc_none", "st_none", "log_n", "log_P", "log_F")
NAME = ("nm_", "nx_")
ix = lambda f: [i for i, n in enumerate(N) if f(n)]


def interact(keys):
    """products of the features with bug-level context, so that weights may depend on the kind of bug"""
    base = [i for i, n in enumerate(N) if n not in CTX]
    ctx = [N.index(k) for k in keys]
    for d in D:
        d["X"] = np.concatenate([d["X"]] + [d["X"][:, base] * d["X"][:, [c]] for c in ctx], 1)
    for c in keys:
        N.extend(f"{N[i]}*{c}" for i in base)


full, non = (lambda n: n not in CTX and not n.startswith("r_")), (lambda n: n not in CTX and not n.startswith(NAME + ("r_",)))
name = sys.argv[1]
fam, _, l2 = name.partition("@")
l2, _, kap = l2.partition("k")
l2, kap = float(l2 or .1), float(kap or 0)
if "+ctx" in fam:
    interact(("one_fail", "tc_none") if fam.endswith("ctx2") else ("one_fail",))
f0 = f = non if fam.startswith("non") else full
g = {"noreach": lambda n: f0(n) and not n.startswith("r_"), "noorder": lambda n: f0(n) and not n.startswith("o_"), "nosim": lambda n: f0(n) and not n.split("_")[0].startswith("sim") and "sim" not in n and "near" not in n,
     "nost": lambda n: f0(n) and not n.startswith("st_"),
     "notc": lambda n: f0(n) and not n.startswith("tc_"), "nopos": lambda n: f0(n) and n not in ("pos", "span", "m_share", "m_new", "cls_size"),
     "norel": lambda n: f0(n) and not n.startswith("rel_"), "nonx": lambda n: f0(n) and not n.startswith("nx_"), "nomm": lambda n: f0(n) and not n.startswith(("mm_", "ff_"))}
for k, v in g.items():
    if k in fam:
        f = v
t = time.time()
kw = dict(l2=l2, kappa=kap)
if "gbm" in fam:
    kw = dict(kappa=kap, lr=.03, rounds=400, leaves=8, min_leaf=50, l2=20., ff=.3) if "gbm2" in fam else dict(kappa=kap)
S = M.oof(D, "gbm" if "gbm" in fam else "logit", ix(f), **kw)
pickle.dump(S, open(M.OUT / f"oof_{name}.pkl", "wb"))
M.show(name, M.table(D, S, ("tau", "bayes1", "bayes")))
print(name, len(ix(f)), "features", round(time.time() - t), "s", flush=True)
