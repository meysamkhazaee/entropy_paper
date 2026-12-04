"""Dev grid 1: rank-posterior variants + baselines. usage: grid1.py {siemens|d4jdev} NAME"""
import sys
import method as M
import dev

cfgs = {}
for f in ("dstar2", "ochiai"):
    for g in (0.5, 1, 1.5, 2, 3):
        for c in (0.0, 1.0):
            for dec, tau in (("ef1", 0), ("tau", 0.3), ("tau", 0.5)):
                k = f"R{f[0]}g{g}c{c:g}{dec}{tau if dec == 'tau' else ''}"
                cfgs[k] = M.Cfg(mode="rank", formula=f, gamma=g, core=c, decision=dec, tau=tau)
dev.run(sys.argv[1], cfgs, sys.argv[2], with_baselines=True, treatments=("relabel", "clean", "soft", "srelabel"))
