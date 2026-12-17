"""Does the bug list shipped with EVANS (cc/CCinfo.yaml) explain the gap to its published numbers? v1.2 only.

Re-averages results/sota_validate.csv (per-bug P / R / F1) over all bugs, our bugs with CC tests, and the bugs in CCinfo.yaml.
"""
import pandas as pd

SRC = "../../work/method/sota_src/evans/cc/"
PROJ = ["Chart", "Closure", "Lang", "Math", "Mockito", "Time"]
PUB = {"TriCoCo": 55.2, "EVANS": 68.2}      # mean over projects of the published F1


def bugs(f):
    out, p = set(), None
    for l in open(SRC + f):
        l = l.strip()
        if l.endswith(":"):
            p = l[:-1]
        elif l.startswith("- "):
            out.add(f"{p}-{l[2:]}")
    return out


cc, al = bugs("CCinfo.yaml"), bugs("allinfo.yaml")
d = pd.read_csv("results/sota_validate.csv")
print(f"allinfo {len(al)}, CCinfo {len(cc)}, ours {len(d)}, ours with CC {(d.n_cc > 0).sum()}; "
      f"in CCinfo and ours {d.bug.isin(cc).sum()}, of these with CC in our labels {(d.bug.isin(cc) & (d.n_cc > 0)).sum()}; "
      f"our CC bugs not in CCinfo {((d.n_cc > 0) & ~d.bug.isin(cc)).sum()}")
M = [c[:-2] for c in d.columns if c.endswith("|P")]
for lab, x in (("all", d), ("with CC (our labels)", d[d.n_cc > 0]), ("in CCinfo", d[d.bug.isin(cc)])):
    print(f"\n{lab}: {len(x)} bugs; mean over projects of F1 from averaged P and R; in brackets mean per-bug F1")
    for m in M:
        g = x.groupby("project")[[f"{m}|P", f"{m}|R", f"{m}|F"]].mean().loc[PROJ]
        p, r = g[f"{m}|P"], g[f"{m}|R"]
        print(f"  {m:28} {100 * (2 * p * r / (p + r)).mean():5.1f}  [{100 * g[f'{m}|F'].mean():5.1f}]")
print("\npublished:", PUB)
