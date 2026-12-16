"""Execution-order evidence per program point for LFP, streamed from the v3 traces (label-free).

For every point e covered by a failing test:
  rec, rec_max   mean / max over failing tests of -log(recency rank): rank of e by its last occurrence, from the end
  fst            the same for the first occurrence
  rec_m          -log recency rank of the method of e (mean over failing tests)
  sur_max/mean   surprisal (bits) of the transitions prev -> e in failing runs under a bigram model with add-1/2
                 smoothing estimated on the passing runs (event counts); mean over failing tests
  psur           the same, max, from test presence instead of event counts
  tr_och         best Ochiai score (test presence) of a transition into or out of e  (as -log rank)
  tr_new         a transition into or out of e occurs in a failing run but in no passing run
"""
from __future__ import annotations

import io
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
import zstandard
from scipy.stats import rankdata

import harness as H
from extract import HEADER

CHUNK = 1 << 23
NAMES = ["rec", "rec_max", "fst", "rec_m", "sur_max", "sur_mean", "psur", "tr_och", "tr_new"]


def stream(dataset: Path, want):
    """yield (trace index, generator of id chunks) for wanted traces; others are skipped"""
    with (dataset / "traces.bin.zst").open("rb") as fh:
        rd = zstandard.ZstdDecompressor(max_window_size=1 << 27).stream_reader(fh, read_size=1 << 22)

        def readn(n):
            buf = io.BytesIO()
            while n > 0:
                b = rd.read(min(n, 1 << 26))
                if not b:
                    raise EOFError("truncated traces.bin")
                buf.write(b)
                n -= len(b)
            return buf.getbuffer()
        magic, ver, width, U, _ = HEADER.unpack(readn(HEADER.size))
        assert magic == b"EFLT" and ver == 3
        lengths = np.frombuffer(readn(8 * U), dtype="<u8").astype(np.int64)
        dt = "<u2" if width == 2 else "<u4"
        last = max(want) if want else -1
        for t in range(U):
            if t > last:
                return
            n = int(lengths[t])
            if t in want:
                def chunks(n=n):
                    while n > 0:
                        k = min(n, CHUNK)
                        yield np.frombuffer(readn(k * width), dtype=dt).astype(np.int64)
                        n -= k
                yield t, chunks()
            else:
                while n > 0:
                    k = min(n, CHUNK)
                    readn(k * width)
                    n -= k


def transitions(chunks, base, pos=None):
    """counts of the transitions of one trace: (codes sorted, counts); start of trace is point 0"""
    parts, prev, off = [], 0, 0
    for ids in chunks:
        code = np.empty(len(ids), np.int64)
        code[0] = prev * base + ids[0]
        code[1:] = ids[:-1] * base + ids[1:]
        prev = int(ids[-1])
        c = pd.Series(code).value_counts(sort=False)
        parts.append(c)
        if pos is not None:
            first, lastp = pos
            lastp[ids] = np.arange(off, off + len(ids))
            rev = ids[::-1]
            f = np.full(len(first), -1, np.int64)
            f[rev] = np.arange(off + len(ids) - 1, off - 1, -1)
            new = (first < 0) & (f >= 0)
            first[new] = f[new]
        off += len(ids)
    if not parts:
        return np.zeros(0, np.int64), np.zeros(0)
    s = parts[0] if len(parts) == 1 else pd.concat(parts).groupby(level=0).sum()
    s = s.sort_index()
    return s.index.to_numpy(np.int64), s.to_numpy(float)


def order_features(bug: H.Bug, ids: np.ndarray):
    ds = Path(bug.meta["dataset"])
    ds = ds if ds.is_absolute() else H.EP / ds
    U, npt = bug.uni.shape[0], bug.uni.shape[1]
    base = npt
    nf = np.bincount(bug.trace, weights=bug.failing.astype(float), minlength=U)
    npa = np.bincount(bug.trace, weights=bug.passing.astype(float), minlength=U)
    F, P = nf.sum(), npa.sum()
    fset = set(np.flatnonzero(nf > 0).tolist())
    pset = set(np.flatnonzero(npa > 0).tolist())
    _, meth = np.unique(bug.raw["pt_function"], return_inverse=True)
    nm = meth.max() + 1
    rec, rmax, fst, recm, cov = (np.zeros(npt) for _ in range(5))
    rmax[:] = -np.inf
    runs = {}
    for t, ch in stream(ds, fset):
        first, last = np.full(npt, -1, np.int64), np.full(npt, -1, np.int64)
        runs[t] = transitions(ch, base, (first, last))
        c = np.flatnonzero(last >= 0)
        if not c.size:
            continue
        lr = -np.log(rankdata(-last[c]))
        rec[c] += nf[t] * lr
        rmax[c] = np.maximum(rmax[c], lr)
        fst[c] += nf[t] * -np.log(rankdata(-first[c]))
        ml = np.full(nm, -1, np.int64)
        np.maximum.at(ml, meth[c], last[c])
        mc = np.flatnonzero(ml >= 0)
        mr = np.zeros(nm)
        mr[mc] = -np.log(rankdata(-ml[mc]))
        recm[c] += nf[t] * mr[meth[c]]
        cov[c] += nf[t]
    K = np.unique(np.concatenate([r[0] for r in runs.values()]))
    ef = np.zeros(len(K))
    for t, (k, _) in runs.items():
        ef[np.searchsorted(K, k)] += nf[t]
    cnt, ep = np.zeros(len(K)), np.zeros(len(K))             # passing events / tests with the transition
    out_ev, out_ts = np.zeros(npt), np.zeros(npt)            # passing events / tests leaving the source point
    for t, ch in stream(ds, pset):
        k, v = runs[t] if t in runs else transitions(ch, base)
        if t in runs:
            for _ in ch:
                pass
        j = np.searchsorted(K, k)
        ok = (j < len(K)) & (K[np.minimum(j, len(K) - 1)] == k)
        cnt[j[ok]] += npa[t] * v[ok]
        ep[j[ok]] += npa[t]
        src = k // base
        out_ev += npa[t] * np.bincount(src, weights=v, minlength=npt)
        out_ts[np.unique(src)] += npa[t]
    src, dst = K // base, K % base
    succ = np.bincount(src, minlength=npt).astype(float) + 1
    sur = -np.log2((cnt + .5) / (out_ev[src] + .5 * succ[src]))
    psur = -np.log2((ep + .5) / (out_ts[src] + 1.))
    smax, smean, pmax = (np.zeros(npt) for _ in range(3))
    for t, (k, v) in runs.items():
        j = np.searchsorted(K, k)
        for acc, s in ((smax, sur), (pmax, psur)):
            m = np.full(npt, 0.)
            np.maximum.at(m, dst[j], s[j])
            acc += nf[t] * m
        n = np.bincount(dst[j], weights=v, minlength=npt)
        smean += nf[t] * np.bincount(dst[j], weights=v * sur[j], minlength=npt) / np.maximum(n, 1)
    och = ef / np.sqrt(F * (ef + ep))
    best, new = np.zeros(npt), np.zeros(npt)
    for e in (src, dst):
        np.maximum.at(best, e, och)
        np.maximum.at(new, e, (ep == 0).astype(float))
    c = np.maximum(cov, 1)
    cols = [rec / c, rmax, fst / c, recm / c, smax / c, smean / c, pmax / c]
    X = [a[ids] for a in cols] + [-np.log(rankdata(-best[ids])), new[ids]]
    X = np.column_stack(X)
    assert np.isfinite(X).all(), bug.key
    return X.astype(np.float32)


if __name__ == "__main__":
    import sys
    for p in sys.argv[1:]:
        b = H.load(Path(p))
        t0 = time.time()
        ids = np.flatnonzero(b.cov_pt.T @ np.bincount(b.trace, weights=b.failing.astype(float), minlength=b.uni.shape[0]) > 0)
        X = order_features(b, ids[ids > 0])
        print(b.key, X.shape, round(time.time() - t0, 1), "s", json.loads(json.dumps(b.meta["counts"]))["events"])
        i = np.isin(ids[ids > 0], b.fault_points)
        print("  fault rows", np.round(X[i][:3], 2).tolist())
