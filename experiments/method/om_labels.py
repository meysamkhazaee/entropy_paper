"""Fault labels for omission faults (fixes that only add code), from the patch and the static point map only.

Rule: an insertion inside a method is represented by the executable lines next to it in the same method: the last line before the insertion position and
the first line at or after it. Insertions of whole members (methods, fields, classes), imports, comments and bare braces give no label.
Checked on Defects4J v1.2, where Pearson et al. (2017) labelled the candidate lines of omissions by hand. No coverage, test outcome or method output is used.
usage: om_labels.py check      agreement with the manual labels on v1.2 -> results/omission_labels.txt
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import harness as H

sys.path[:0] = [str(H.EP / d / "defects4j_instrumenter") for d in ("benchmarks_datasets", "tools")]      # repository, replication package
from defects4j_efl_instrumenter import faultmap as FM, patch as PA          # noqa: E402

FW = Path(os.environ.get("D4J_PROJECTS", H.EP / "work/d4j_fix/framework/defects4j-3.0.1-0008a40ed495/framework/projects"))
MEMBER = re.compile(r"^\s*(?:@\w+[^;{]*\s+)*(?:(?:public|protected|private|static|abstract|synchronized|native|transient|volatile)\s+)+[^=;]*[({=;]"
                    r"|^\s*(?:final\s+)?(?:void|boolean|int|long|double|float|char|byte|short|[A-Z][\w.<>\[\], ?]*)\s+\w+\s*\([^;]*\)\s*(?:throws [\w., ]+)?\{?\s*$"
                    r"|^\s*@\w+|^\s*(?:\w+\s+)*(?:class|interface|enum)\s+\w+")


def insertions(project, bug):
    """[(file, position, added code lines)] of the runs that only add code"""
    out = []
    for r in PA.parse_patch(FW / project / "patches" / f"{bug}.src.patch"):
        if r.kind != "insertion":
            continue
        code = [t for t in FM.code_mask("\n".join(t for _, t in r.fixed)) if t.strip() and not FM._IMPORT.match(t)
                and not FM._STRUCTURAL.match(t) and not t.strip().startswith("*")]
        if code:
            out.append((r.file, r.position, code))
    return out


def label(bug, ins, rule="both"):
    """point ids for one bug; notes on insertions without a label"""
    files = [str(f) for f in bug.raw["files"]]
    pf, pl, fn = bug.raw["pt_file"], bug.raw["pt_line"], bug.raw["pt_function"]
    pts, notes = set(), []
    for file, p, code in ins:
        fi = [i for i, f in enumerate(files) if f == file or f.endswith("/" + file) or file.endswith("/" + f)]
        if not fi:
            notes.append("class not instrumented")
            continue
        if MEMBER.match(code[0]):
            notes.append("whole member")
            continue
        q = np.flatnonzero(pf == fi[0])
        q = q[q > 0]
        # the innermost method around p; else the method that starts next (insertion before its first statement), else the one that ends before
        spans = [(pl[q[fn[q] == g]].min(), pl[q[fn[q] == g]].max(), g) for g in np.unique(fn[q])]
        inside = [s for s in spans if s[0] < p <= s[1]]
        if inside:
            g = min(inside, key=lambda s: s[1] - s[0])[2]
        else:
            after, before = [s for s in spans if s[0] >= p], [s for s in spans if s[1] < p]
            a, b = min(after, default=None), max(before, key=lambda s: s[1], default=None)
            if a is None and b is None:
                notes.append("no method")
                continue
            g = (a if b is None or (a is not None and a[0] - p <= p - b[1]) else b)[2]
        ln = np.unique(pl[q[fn[q] == g]])
        lo, hi = ln[ln < p], ln[ln >= p]
        take = ([lo[-1]] if lo.size and rule in ("both", "previous") else []) + ([hi[0]] if hi.size and rule in ("both", "next") else [])
        if not take:
            take = [lo[-1] if lo.size else hi[0]]
        pts |= set(q[(fn[q] == g) & np.isin(pl[q], take)].tolist())
    return np.array(sorted(pts), np.int64), notes


def cc_of(bug, points):
    if not len(points):
        return np.zeros(len(bug.status), bool)
    hit = np.asarray(bug.cov_pt[:, points].sum(1)).ravel() > 0
    return hit[bug.trace] & bug.passing


def ochiai(bug):
    """per line: score, candidate"""
    n = len(bug.uni.indptr) - 1
    c = bug.cov_line
    ef, tot = c.T @ np.bincount(bug.trace[bug.failing], minlength=n), c.T @ np.bincount(bug.trace, minlength=n)
    cand = tot > 0
    cand[0] = False
    return ef / np.sqrt(np.maximum(bug.failing.sum() * tot, 1e-12)), cand


def rank(bug, points, s, cand):
    fl = np.unique(bug.pt_line[points])
    fl = fl[cand[fl]]
    if not fl.size:
        return np.nan
    v = s[fl].max()
    return (s[cand] > v).sum() + ((s[cand] == v).sum() + 1) / 2


def check_one(p):
    b = H.load(p)
    if b.meta.get("fault_kind") != "omission" or b.meta["label_status"] not in ("ok", "partial") or not b.failing.any():
        return [], None
    rows, skip = [], None
    m = np.asarray(b.fault_points)
    cm, (s, cand) = cc_of(b, m), ochiai(b)
    ins = insertions(b.project, b.meta["benchmark"]["bug"])
    for rule in ("both", "previous", "next"):
        pts, notes = label(b, ins, rule)
        if not len(pts):
            skip = (b.key, notes)
            continue
        c = cc_of(b, pts)
        rows.append(dict(bug=b.key, rule=rule, overlap=bool(set(b.pt_line[pts]) & set(b.pt_line[m])),
                         f1=1. if not (c | cm).any() else 2 * (c & cm).sum() / (c.sum() + cm.sum()), rank_rule=rank(b, pts, s, cand),
                         rank_manual=rank(b, m, s, cand), lines=len(set(b.pt_line[pts])), lines_manual=len(set(b.pt_line[m]))))
    return rows, skip


def check():
    from multiprocessing import get_context
    ps = sorted(H.bug_paths(H.FEATURES_D4J, "defects4j"), key=lambda p: -p.stat().st_size)
    with get_context("spawn").Pool(4) as pool:
        R = list(pool.imap_unordered(check_one, ps))
    skip = sorted(s for _, s in R if s)
    D = pd.DataFrame([x for r, _ in R for x in r])
    g = D.groupby("rule")
    r = np.log(D.rank_rule / D.rank_manual).abs()
    T = pd.DataFrame(dict(bugs=g.size(), share_common_line=g.overlap.mean(), cc_f1_mean=g.f1.mean(), cc_f1_median=g.f1.median(), cc_f1_ge_09=g.f1.apply(lambda x: (x >= .9).mean()),
                          both_ranked=r.notna().groupby(D.rule).sum(), rank_same=r.lt(1e-9).groupby(D.rule).mean(), rank_factor_le_1_5=r.le(np.log(1.5)).groupby(D.rule).mean(),
                          median_rank_rule=g.rank_rule.median(), median_rank_manual=g.rank_manual.median(), lines=g.lines.mean(), lines_manual=g.lines_manual.mean()))
    out = f"Agreement of the rule with the manual labels, omission bugs of Defects4J v1.2\n\n{T.astype(float).round(3).T.to_markdown()}\n\nno label by the rule ({len(skip)}): {skip}\n"
    Path("results/omission_labels.txt").write_text(out)
    D.to_csv(H.EP / "work/method/omission_check.csv", index=False)
    print(out)


if __name__ == "__main__":
    {"check": check}[sys.argv[1]]()
