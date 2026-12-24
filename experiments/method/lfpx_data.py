"""LFP-X, development data: compact per-bug inputs with additional features (label-free for the target bug).

Points with the same coverage column are merged into classes, which is all that CC probabilities need. Added to LFP's features:
  relative ranks, ranks of methods among methods and of files among files, similarity-weighted spectra (passing tests close to a failing run count
  more), coverage by the nearest passing tests and by the passing tests of the failing test's class, position and share inside the method,
  size of the coverage class; names: package, containment, rare shared tokens.
usage: lfpx_data.py {dev|test|fresh|bugsinpy}   -> work/method/lfpx/<set>/<bug>.pkl (resumable)
"""
from __future__ import annotations

import gc
import json
import os
import pickle
import re
import sys
from pathlib import Path

import numpy as np
import scipy.sparse as sp
from scipy.stats import rankdata

import harness as H
import lfp as L

OUT = H.EP / "work" / "method" / "lfpx"
NAMEF = ("nm_", "nx_")              # features that read identifiers


def _grp_rank(v, g):
    """- log rank of each group among the groups, by its best value"""
    b = np.full(g.max() + 1, -np.inf)
    np.maximum.at(b, g, v)
    return L._lr(b)[g]


def _och(ef, ep, F):
    return ef / np.sqrt(np.maximum(F * (ef + ep), 1e-12))


def _t(s):
    return {w for w in L._toks(s) if len(w) > 1}


FW = Path(os.environ.get("D4J_PROJECTS", H.EP / "work/d4j_fix/framework/defects4j-3.0.1-0008a40ed495/framework/projects"))
BIP = H.EP / "work" / "bugsinpy" / "bugs"
FRAME = re.compile(r"^\s+at ([\w.$]+)\.([\w$<>]+)\((\w+\.java):(\d+)\)")


def failures(bug):
    """per failing test: (error text, frames in project order top first: (path suffix, method or None, line)). Output of the failing run on the buggy
    version only: Defects4J's trigger_tests (Java), pytest's report (Python: file and line of the error)."""
    b, out = bug.meta["benchmark"], []
    fail = {str(t) for t in bug.raw["test_name"][bug.failing]}
    if b["name"] == "defects4j":
        f = FW / b["project"] / "trigger_tests" / str(b["bug"])
        for part in re.split(r"^--- ", f.read_text(errors="replace") if f.exists() else "", flags=re.M)[1:]:
            head, _, body = part.partition("\n")
            if head.strip() not in fail:
                continue
            fr = []
            for l in body.split("\n"):
                if m := FRAME.match(l):
                    fr.append((m[1].split("$")[0].replace(".", "/") + ".java", m[2], int(m[4])))
            out.append((body.split("\n\tat ")[0][:600], fr))
        return out
    o = BIP / b["project"] / str(b["bug"]) / "runs" / "buggy"
    for g in sorted(o.glob("*.log")):
        mod = g.with_suffix(".file").read_text()[:-3].replace("/", ".")
        if not any(t.startswith(mod + "::") for t in fail):
            continue
        tail = {t.split("::")[-1].split("[")[0].split(".")[-1] for t in fail if t.startswith(mod + "::")}
        where = re.findall(r"^/src/(\S+?\.py):(\d+): (.*)$", g.with_suffix(".txt").read_text(errors="replace"), flags=re.M)
        for l in open(g, errors="replace"):
            try:
                r = json.loads(l)
            except ValueError:
                continue
            if r.get("status") != "F" or r["end"].split("::")[-1].split("[")[0] not in tail:
                continue
            why = r.get("why", "")
            fr = [(p, None, int(n)) for p, n, msg in where if msg and (msg[:60] in why)]
            out.append((why[:600], fr[:1]))
    return out


def stack_features(bug, ids, fn, m):
    """does the stack of a failing run contain the point's line, method, file; closer to the error = larger"""
    files = [str(z) for z in bug.raw["files"]]
    pf, pl = bug.raw["pt_file"][ids], bug.raw["pt_line"][ids]
    short = [str(z).split("#")[-1].split("(")[0] for z in fn]
    line, meth, fil, n = np.zeros(len(ids)), np.zeros(len(fn)), np.zeros(len(files)), 0
    mfile = np.zeros(len(fn), int)
    mfile[m] = pf
    lo, hi = np.full(len(fn), 1 << 30), np.zeros(len(fn), int)
    np.minimum.at(lo, m, pl), np.maximum.at(hi, m, pl)
    msg = set()
    R = failures(bug)
    for text, fr in R:
        msg |= _t(re.sub(r"/\S+", " ", text))
        k = 0
        for suf, name, ln in fr:
            hit = [i for i, z in enumerate(files) if z.endswith("/" + suf) or z == suf]
            if not hit:
                continue
            k += 1
            i, v = hit[0], 1 / k
            fil[i] = max(fil[i], v)
            q = (mfile == i) & (lo <= ln) & (hi >= ln)
            if name:
                same = (mfile == i) & np.array([s == name for s in short])
                q = q & same if (q & same).any() else same
            meth[q] = np.maximum(meth[q], v)
            z = (pf == i) & (pl == ln)
            line[z] = np.maximum(line[z], v)
        n += k > 0
    x = dict(st_line=line, st_meth=meth[m], st_file=fil[pf], st_top=(meth[m] == 1).astype(float), st_none=np.full(len(ids), float(n == 0)))
    x["st_near"] = np.where(meth[m] > 0, x["st_meth"], 0) * np.exp(-np.min([np.abs(pl - l) for _, fr in R for _, _, l in fr] or [np.full(len(ids), 1e3)], 0) / 5.)
    return x, msg


def compact(d):
    bug = H.load(Path(d["path"]))
    N = d["names"]
    X0 = d["X"].astype(np.float32)
    col = lambda n: X0[:, N.index(n)]
    C = d["C"].tocsr()
    npts, U = C.shape[1], C.shape[0]
    pas, tr = d["pas"], d["trace"]
    nf = np.bincount(tr, weights=(~pas).astype(float), minlength=U)
    npa = np.bincount(tr, weights=pas.astype(float), minlength=U)
    F, P = nf.sum(), npa.sum()
    cand = np.asarray(bug.cov_pt.T @ nf).ravel() > 0
    cand[0] = False
    ids = np.flatnonzero(cand)
    assert len(ids) == npts, d["bug"]
    # coverage classes
    r = np.random.default_rng(0)
    h = C.T @ r.random((U, 2))
    _, first, cls = np.unique(np.round(h, 6), axis=0, return_index=True, return_inverse=True)
    cls = cls.ravel()
    K = C[:, first].tocsr()
    csize = np.bincount(cls)
    ef, ep = K.T @ nf, K.T @ npa                                   # per class
    x = {}
    n = np.log(npts)
    for k in ("ochiai", "dstar", "op2", "ig"):
        x["rel_" + k] = -col(k) / max(n, 1e-9)                     # log rank relative to the number of candidates
    x["free"] = (ep == 0)[cls].astype(float)
    x["one_fail"] = np.full(npts, float(F == 1))
    x["cls_size"] = np.log(csize)[cls]
    fn = np.unique(bug.raw["pt_function"][ids], return_inverse=True)
    m, f = fn[1], np.unique(bug.raw["pt_file"][ids], return_inverse=True)[1]
    oc = _och(ef, ep, F)[cls]
    x["mm_och"], x["ff_och"] = _grp_rank(oc, m), _grp_rank(oc, f)
    # similarity-weighted spectra
    size = np.asarray(bug.cov_pt.sum(1)).ravel()
    ft, pt = np.flatnonzero(nf > 0), np.flatnonzero(npa > 0)
    I = np.asarray((K @ sp.diags(csize.astype(float)) @ K[ft].T).todense())
    J = (I / np.maximum(size[:, None] + size[ft][None] - I, 1)).max(1)
    for k in (2, 8):
        w = npa * J ** k
        e = K.T @ w
        s = _och(ef, e * (P / max(w.sum(), 1e-12)), F)[cls]
        x[f"sim{k}_och"], x[f"sim{k}_rate"] = L._lr(s), (e / max(w.sum(), 1e-12))[cls]
        x[f"mm_sim{k}"] = _grp_rank(s, m)
    if len(pt):
        near = pt[np.argsort(-J[pt], kind="stable")[:10]]
        x["near_rate"] = np.asarray(K[near].mean(0)).ravel()[cls]
        x["near1"] = np.asarray(K[near[:1]].mean(0)).ravel()[cls]
    else:
        x["near_rate"] = x["near1"] = np.zeros(npts)
    names = [str(t) for t in bug.raw["test_name"]]
    tcls = np.array([t.split("::")[0] for t in names])
    fc = set(tcls[~pas])
    same = pas & np.isin(tcls, list(fc))
    ws = np.bincount(tr[same], minlength=U).astype(float)
    es = K.T @ ws
    x["tc_rate"] = (es / max(ws.sum(), 1))[cls]
    x["tc_och"] = L._lr(_och(ef, es, F)[cls])
    x["tc_none"] = np.full(npts, float(ws.sum() == 0))
    # position and share inside the method
    ln = bug.raw["pt_line"][ids].astype(float)
    lo, hi = np.full(m.max() + 1, np.inf), np.zeros(m.max() + 1)
    np.minimum.at(lo, m, ln), np.maximum.at(hi, m, ln)
    x["pos"], x["span"] = ((ln - lo[m]) / np.maximum(hi - lo, 1)[m]), np.log1p(hi - lo)[m]
    _, allm = np.unique(bug.raw["pt_function"], return_inverse=True)
    allm = allm.ravel()
    tot = np.bincount(allm)
    got = np.bincount(allm[ids], minlength=len(tot))
    x["m_share"] = (got / np.maximum(tot, 1))[allm[ids]]
    x["m_new"] = np.bincount(m, weights=x["free"])[m] / np.bincount(m)[m]
    x["log_F"], x["log_P"], x["log_n"] = np.full(npts, np.log(F)), np.full(npts, np.log1p(P)), np.full(npts, n)
    st, msg = stack_features(bug, ids, fn[0], m)
    x.update(st)
    # names
    ftn = [names[i] for i in np.flatnonzero(~pas)]
    tc = set().union(*[_t(t.split("::")[0].split(".")[-1]) for t in ftn])
    tm = set().union(*[_t(t.split("::")[-1].split("[")[0]) for t in ftn])
    tp = [re.split(r"[./$]", t.split("::")[0])[:-1] for t in ftn]
    files = [str(z) for z in bug.raw["files"]]
    pf = bug.raw["pt_file"][ids]
    fp = [re.split(r"[/]", z)[:-1] for z in files]

    def pkg(a):
        best = 0.
        for b in tp:
            k = 0
            while k < min(len(a), len(b)) and a[-1 - k] == b[-1 - k]:
                k += 1
            best = max(best, k / max(len(b), 1))
        return best
    x["nx_pkg"] = np.array([pkg(a) for a in fp])[pf]
    fk = [_t(z.split("/")[-1].rsplit(".", 1)[0]) for z in files]
    x["nx_in"] = np.array([len(tc & k) / len(k) if k else 0. for k in fk])[pf]
    x["nx_all"] = np.array([float(bool(k) and k == tc) for k in fk])[pf]
    x["nx_tm_cls"] = np.array([len(tm & k) / len(k) if k else 0. for k in fk])[pf]
    mk = [_t(str(z).split("#")[-1].split("(")[0]) for z in fn[0]]
    df = {}
    for k in mk:
        for w in k:
            df[w] = df.get(w, 0) + 1
    idf = {w: np.log((1 + len(mk)) / c) for w, c in df.items()}
    s = np.array([sum(idf[w] for w in k & tm) for k in mk])
    x["nx_idf"], x["nx_idf_rk"] = s[m], L._lr(s)[m]
    s2 = np.array([sum(idf[w] for w in k & tm) / max(sum(idf[w] for w in k), 1e-9) for k in mk])
    x["nx_idf_sh"] = s2[m]
    x["nx_jac"] = np.array([L._jac(tm, k) for k in mk])[m]
    s = np.array([sum(idf[w] for w in k & msg) for k in mk])
    x["nx_msg"], x["nx_msg_rk"] = s[m], L._lr(s)[m]
    x["nx_msg_cls"] = np.array([len(msg & k) / len(k) if k else 0. for k in fk])[pf]
    c = col("nm_class")
    x["nx_cls_rk"] = _grp_rank(c, f)
    x["nx_cls_rel"] = c / max(c.max(), 1e-9)
    X = np.column_stack([X0, *x.values()]).astype(np.float32)
    assert np.isfinite(X).all(), d["bug"]
    lab = np.zeros(U, bool)
    lab[tr[pas & d["cc"]]] = True
    simc = np.array([L._jac(_t(z.split(".")[-1]), tc) for z in np.unique(tcls[pas])]) if pas.any() else np.zeros(0)
    return dict(bug=d["bug"], project=d["project"], path=d["path"], names=N + list(x), X=X, y=d["y"], cls=cls, K=K[pt].astype(np.float32),
                n=npa[pt], lab=lab[pt], J=J[pt], size=size[pt], same=(ws[pt] / npa[pt]), Kf=K[ft].astype(np.float32), nf=nf[ft],
                ids=ids, line=d["line"], n_lines=d["n_lines"], fault_lines=d["fault_lines"], method=m, file=f,
                fpcc=L.conf(d, d["fpcc"]), och=d["fl0"]["ochiai"]["first"] if d["fl0"] else np.nan)


def pickles(which):
    return sorted(L.CACHE.glob("test_*.pkl"), key=lambda p: p.stat().st_size) if which == "test" else [L.CACHE / f"{which}.pkl"]


def main():
    which = sys.argv[1]
    o = OUT / which
    o.mkdir(parents=True, exist_ok=True)
    k = 0
    for p in pickles(which):
        D = pickle.load(open(p, "rb"))
        while D:
            d = D.pop()
            f = o / f"{d['bug']}.pkl"
            if not f.exists():
                pickle.dump(compact(d), open(f.with_suffix(".tmp"), "wb"), protocol=4)
                f.with_suffix(".tmp").rename(f)
            k += 1
            del d
        gc.collect()
    print(which, k, "bugs", flush=True)


if __name__ == "__main__":
    main()
