"""Dev grid 3: precision-oriented threshold sweep for FL. usage: grid3.py {siemens|d4jdev} NAME"""
import sys
import method as M
import dev

cfgs = {}
for g in (1, 1.5, 2):
    for c in (0.0, 1.0):
        for tau in (0.6, 0.7, 0.8, 0.9, 0.95, 0.99):
            cfgs[f"Rg{g}c{c:g}tau{tau}"] = M.Cfg(mode="rank", gamma=g, core=c, decision="tau", tau=tau)
dev.run(sys.argv[1], cfgs, sys.argv[2], treatments=("relabel", "clean"))
