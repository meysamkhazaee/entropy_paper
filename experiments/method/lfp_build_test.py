"""Build LFP inputs for the Defects4J v1.2 test bugs, one file per project (memory). No method is run.
usage: lfp_build_test.py   -> work/method/lfp/test_<project>.pkl"""
import collections
import final as FN
import lfp as L
by = collections.defaultdict(list)
for p in FN.paths("test"):
    by[p.parent.name].append(p)
for prj, ps in sorted(by.items(), key=lambda x: len(x[1])):
    if not (L.CACHE / f"test_{prj}.pkl").exists():
        L.build(f"test_{prj}", ps)
