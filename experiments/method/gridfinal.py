"""Final development grid (Defects4J dev + Siemens). Selection rule in select_frozen.py.
usage: gridfinal.py {siemens|d4jdev} NAME"""
import functools
import sys

import evaluate as E
import method as M
import dev
import baselines as B


def configs():
    cfgs = {}
    for f in ("dstar2",):
        for g in (0.75, 1.0, 1.25, 1.5, 2.0):
            for c in (0.0, 1.0):
                for sl in ("pt",):
                    for dec, tau in (("ef1", 0.0), ("tau", 0.3), ("tau", 0.5), ("tau", 0.7), ("tau", 0.8), ("tau", 0.9)):
                        k = f"R{f[0]}g{g:g}c{c:g}{'n' if sl != 'pt' else ''}{dec}{tau if dec == 'tau' else ''}"
                        cfgs[k] = M.Cfg(mode="rank", formula=f, gamma=g, core=c, score_level=sl, decision=dec, tau=tau)
    for g in (1.0, 1.5, 2.0):
        for tau in (0.5, 0.7, 0.9):
            for cap in (1.0, 3.0, 10.0):
                cfgs[f"Rdg{g:g}c1tau{tau}cap{cap:g}"] = M.Cfg(mode="rank", gamma=g, core=1.0, decision="tau", tau=tau, cap=cap)
    return cfgs


def ablations():
    preds = {}
    for n in (1, 2, 3):
        preds[f"abl_llr{n}"] = functools.partial(M.predict_llr, n=n)
    for sl in ("ng2", "ng3"):
        preds[f"abl_rank_{sl}"] = functools.partial(dev.predictor, cfg=M.Cfg(mode="rank", gamma=1.0, core=1.0, score_level=sl, decision="tau", tau=0.5))
    preds["abl_bayes"] = functools.partial(dev.predictor, cfg=M.Cfg(mode="bayes"))
    preds["abl_bayes_l1"] = functools.partial(dev.predictor, cfg=M.Cfg(mode="bayes", lam=1.0))
    preds["abl_rank_iter2"] = functools.partial(dev.predictor, cfg=M.Cfg(mode="rank", gamma=1.0, core=1.0, decision="tau", tau=0.5, iters=2))
    return preds


if __name__ == "__main__":
    which, name = sys.argv[1], sys.argv[2]
    if len(sys.argv) > 3 and sys.argv[3] == "ablations":  # n-gram ablations: memory heavy, fewer workers
        preds = {**ablations(), **{f"abl_ptng2_{k}": functools.partial(dev.predictor, cfg=M.Cfg(**{**c.__dict__, "score_level": "pt+ng2"}))
                                    for k, c in configs().items() if c.tau in (0.3, 0.5, 0.9) and c.cap == 0 and c.core == 1.0}}
        jobs = 3 if which == "siemens" else 1
    else:
        preds = {**B.BASELINES, **{k: functools.partial(dev.predictor, cfg=c) for k, c in configs().items()}}
        jobs = 6 if which == "siemens" else 8
    df = E.run(dev.paths(which), preds, treatments=("relabel", "clean", "soft", "srelabel"), jobs=jobs)
    dev.OUT.mkdir(parents=True, exist_ok=True)
    df.to_pickle(dev.OUT / f"{which}_{name}.pkl")
