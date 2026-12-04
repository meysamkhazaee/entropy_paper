"""Dev grid 2 (focused): rank posterior with core restriction, gamma, decision; bayes posterior; baselines.
usage: grid2.py {siemens|d4jdev} NAME"""
import sys
import method as M
import dev

cfgs = {}
for g in (0.75, 1, 1.25, 1.5):
    for c in (0.0, 1.0):
        for dec, tau in (("ef1", 0), ("tau", 0.3), ("tau", 0.5), ("tau", 0.8)):
            cfgs[f"Rg{g}c{c:g}{dec}{tau if dec == 'tau' else ''}"] = M.Cfg(mode="rank", gamma=g, core=c, decision=dec, tau=tau)
for lam in (0.0, 1.0):
    for temp in ("1", "sqrtF"):
        cfgs[f"Bl{lam:g}T{temp}"] = M.Cfg(mode="bayes", lam=lam, temp=temp)
dev.run(sys.argv[1], cfgs, sys.argv[2], with_baselines=True)
