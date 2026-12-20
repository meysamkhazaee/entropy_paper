"""Build LFP inputs for the Defects4J v1.2 test bugs, one file per project (memory). No method is run.
Bugs whose failing tests cover no candidate point cannot get any posterior; they are listed in test_excluded.txt.
usage: lfp_build_test.py   -> work/method/lfp/test_<project>.pkl; Closure: one file per bug, test_Closure_v<id>.pkl (memory, resumable)"""
import collections
import pickle
from concurrent.futures import ProcessPoolExecutor
import final as FN
import harness as H
import lfp as L


def safe(p):
    try:
        return L.one(p)
    except ValueError as e:
        if "zero-size" not in str(e):
            raise
        return ("excluded", H.load(p).key, str(e))


def save_one(p):
    f = L.CACHE / f"test_Closure_{p.stem}.pkl"
    r = safe(p)
    if isinstance(r, tuple):
        with open(L.CACHE / "test_excluded.txt", "a") as fh:
            fh.write(f"{r[1]}\tno candidate point ({r[2]})\n")
        r = None
    tmp = f.with_suffix(".tmp")
    pickle.dump([r] if r else [], open(tmp, "wb"), protocol=4)      # an empty list marks a bug without an eligible fault label
    tmp.rename(f)
    return p.stem, bool(r)


def main():
    by = collections.defaultdict(list)
    for p in FN.paths("test"):
        by[p.parent.name].append(p)
    todo = [p for p in by.pop("Closure") if not (L.CACHE / f"test_Closure_{p.stem}.pkl").exists()]
    for prj, ps in sorted(by.items(), key=lambda x: len(x[1])):
        f = L.CACHE / f"test_{prj}.pkl"
        if f.exists():
            continue
        with ProcessPoolExecutor(3) as ex:
            R = [r for r in ex.map(safe, ps) if r]
        ex_ = [r for r in R if isinstance(r, tuple)]
        D = [r for r in R if not isinstance(r, tuple)]
        with open(L.CACHE / "test_excluded.txt", "a") as fh:
            for _, k, e in ex_:
                fh.write(f"{k}\tno candidate point ({e})\n")
        pickle.dump(D, open(f, "wb"), protocol=4)
        print(f"test_{prj}", len(D), "bugs;", len(ex_), "excluded; fault covered by a failing test in", sum(d["y"].any() for d in D), flush=True)
    with ProcessPoolExecutor(2, max_tasks_per_child=1) as ex:
        for i, (k, ok) in enumerate(ex.map(save_one, sorted(todo, key=lambda p: p.stat().st_size)), 1):
            print(f"Closure {k} {'ok' if ok else 'not eligible'} {i}/{len(todo)}", flush=True)


if __name__ == "__main__":
    main()
