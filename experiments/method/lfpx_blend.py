"""usage: lfpx_blend.py A,B[,C] ...   mean of the out-of-fold log-posteriors of several variants"""
import pickle, sys
import numpy as np
import lfpx as M
D = M.load()
ls = lambda s: s - np.logaddexp.reduce(s)
for a in sys.argv[1:]:
    Z = [pickle.load(open(M.OUT / f"oof_{k}.pkl", "rb")) for k in a.split(",")]
    S = {k: np.mean([ls(z[k]) for z in Z], 0) for k in Z[0]}
    M.show(a, M.table(D, S, ("bayes1", "bayes")))
