"""Pilot (Siemens dev only): transformer language models over execution traces (neural EFL).

Same logic as EFL / the thesis, with a small causal transformer in place of the n-gram model:
  * per faulty version, train M_pass on passing traces and M_fail on failing traces (no CC labels);
  * CC score of a passing test = CE_pass(t) - CE_fail(t)  (mean per-event cross-entropy, nats);
  * FL score of a point e = mean surprisal of e in failing traces under M_pass
                           - mean surprisal of e in passing traces under M_pass.
Reports per-version AUC / R@P98 of the CC score (labels used only for scoring) and the line-level
tie-averaged first faulty rank of the FL score next to Ochiai / DStar2.

usage: tlm.py [--programs tcas,schedule] [--jobs 6] [--steps 400]  -> results/tlm_siemens/{perbug.csv,summary.md}
"""
from __future__ import annotations

import argparse
import io
import json
import os
import struct
import time
from pathlib import Path

import numpy as np
import pandas as pd
import zstandard

import harness as H

HERE = Path(__file__).resolve().parent
HEADER = struct.Struct("<4sIIQQ")
CTX = 256
MAX_SCORE_TOKENS = 1 << 15  # per unique trace


def read_sequences(dataset: Path) -> list[np.ndarray]:
    with (dataset / "traces.bin.zst").open("rb") as fh:
        rd = zstandard.ZstdDecompressor(max_window_size=1 << 27).stream_reader(fh, read_size=1 << 22)

        def readn(n: int) -> bytes:
            buf = io.BytesIO()
            while n > 0:
                b = rd.read(min(n, 1 << 26))
                if not b:
                    raise EOFError
                buf.write(b)
                n -= len(b)
            return buf.getvalue()

        magic, ver, width, U, I = HEADER.unpack(readn(HEADER.size))
        assert magic == b"EFLT" and ver == 3
        lengths = np.frombuffer(readn(8 * U), dtype="<u8").astype(np.int64)
        dt = "<u2" if width == 2 else "<u4"
        return [np.frombuffer(readn(int(n) * width), dtype=dt).astype(np.int64) for n in lengths]


def make_model(vocab: int, d: int = 64, layers: int = 2, heads: int = 4):
    import torch.nn as nn
    import torch

    class TinyGPT(nn.Module):
        def __init__(self):
            super().__init__()
            self.tok = nn.Embedding(vocab, d)
            self.pos = nn.Embedding(CTX, d)
            layer = nn.TransformerEncoderLayer(d, heads, 4 * d, dropout=0.1, batch_first=True, norm_first=True)
            self.enc = nn.TransformerEncoder(layer, layers)
            self.out = nn.Linear(d, vocab)
            self.register_buffer("mask", torch.triu(torch.full((CTX, CTX), float("-inf")), 1))

        def forward(self, x):
            T = x.shape[1]
            h = self.tok(x) + self.pos(torch.arange(T, device=x.device))
            h = self.enc(h, mask=self.mask[:T, :T], is_causal=True)
            return self.out(h)

    return TinyGPT()


def windows(seq: np.ndarray, bos: int) -> list[np.ndarray]:
    """Non-overlapping chunks of CTX-1 events, each prefixed with BOS (inputs) -> arrays of length <= CTX."""
    out = []
    for s in range(0, len(seq), CTX - 1):
        out.append(np.concatenate([[bos], seq[s:s + CTX - 1]]))
    return out


def train(seqs, weights, vocab, bos, steps, seed):
    import torch
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    m = make_model(vocab)
    opt = torch.optim.AdamW(m.parameters(), lr=3e-3, weight_decay=0.01)
    p = np.asarray(weights, float) * np.array([max(len(s), 1) for s in seqs], float)
    p = p / p.sum()
    m.train()
    for _ in range(steps):
        batch = []
        for i in rng.choice(len(seqs), size=32, p=p):
            s = seqs[i]
            st = int(rng.integers(0, max(1, len(s) - (CTX - 1)) + 1)) if len(s) > CTX - 1 else 0
            batch.append(np.concatenate([[bos], s[st:st + CTX - 1]]))
        L = max(len(b) for b in batch)
        x = np.full((len(batch), L), -100, np.int64)
        for j, b in enumerate(batch):
            x[j, :len(b)] = b
        xt = torch.from_numpy(x)
        inp = xt[:, :-1].clamp(min=0)
        tgt = xt[:, 1:]
        loss = torch.nn.functional.cross_entropy(m(inp).reshape(-1, vocab), tgt.reshape(-1), ignore_index=-100)
        opt.zero_grad()
        loss.backward()
        opt.step()
    m.eval()
    return m


def surprisal(m, seq, vocab, bos, rng):
    """-> (positions, surprisal per event in nats) for up to MAX_SCORE_TOKENS events of seq."""
    import torch
    ws = windows(seq, bos)
    starts = np.arange(len(ws)) * (CTX - 1)
    if len(seq) > MAX_SCORE_TOKENS:
        keep = np.sort(rng.choice(len(ws), size=max(1, MAX_SCORE_TOKENS // (CTX - 1)), replace=False))
        ws = [ws[k] for k in keep]
        starts = starts[keep]
    pos, val = [], []
    with torch.no_grad():
        for k in range(0, len(ws), 64):
            chunk = ws[k:k + 64]
            L = max(len(w) for w in chunk)
            x = np.full((len(chunk), L), 0, np.int64)
            for j, w in enumerate(chunk):
                x[j, :len(w)] = w
            xt = torch.from_numpy(x)
            lp = torch.log_softmax(m(xt[:, :-1]), -1)
            nll = -lp.gather(2, xt[:, 1:, None])[..., 0].numpy()
            for j, w in enumerate(chunk):
                n = len(w) - 1
                pos.append(starts[k + j] + np.arange(n))
                val.append(nll[j, :n])
    return np.concatenate(pos), np.concatenate(val)


def rank_first(scores: np.ndarray, cand: np.ndarray, fault: np.ndarray) -> float:
    idx = np.flatnonzero(cand)
    s = scores[idx]
    neg = -np.sort(s)[::-1]
    fs = scores[fault[cand[fault]]]
    if fs.size == 0:
        return np.nan
    gt = np.searchsorted(neg, -fs, side="left")
    ge = np.searchsorted(neg, -fs, side="right")
    return float((gt + (ge - gt + 1) / 2.0).min())


def rp(y, s):
    o = np.argsort(-s, kind="stable")
    tp = np.cumsum(y[o])
    prec = tp / np.arange(1, y.size + 1)
    ok = prec >= 0.98 - 1e-12
    return tp[ok].max() / y.sum() if ok.any() and y.sum() else 0.0


def one(path: str, steps: int) -> dict | None:
    import torch
    torch.set_num_threads(2)
    from sklearn.metrics import roc_auc_score
    import combine as C
    import method as M
    t0 = time.time()
    bug = H.load(Path(path))
    if not bug.cc_eligible or bug.meta["label_status"] != "ok":
        return None
    seqs = read_sequences(H.EP / bug.meta["dataset"])
    npts = bug.uni.shape[1] - 1
    vocab, bos = npts + 2, npts + 1
    nf_t, np_t = M._counts(bug)
    fi, pi_ = np.flatnonzero(nf_t > 0), np.flatnonzero(np_t > 0)
    mp = train([seqs[i] for i in pi_], np_t[pi_], vocab, bos, steps, 1)
    mf = train([seqs[i] for i in fi], nf_t[fi], vocab, bos, steps, 2)
    rng = np.random.default_rng(0)
    U = len(seqs)
    ce_p, ce_f = np.zeros(U), np.zeros(U)
    sur_f = np.zeros(npts + 2); cnt_f = np.zeros(npts + 2)  # surprisal under M_pass, by point
    sur_p = np.zeros(npts + 2); cnt_p = np.zeros(npts + 2)
    for u in range(U):
        s = seqs[u]
        if len(s) == 0:
            continue
        pos, v = surprisal(mp, s, vocab, bos, rng)
        ce_p[u] = v.mean()
        ids = s[pos]
        if nf_t[u] > 0:
            np.add.at(sur_f, ids, v * nf_t[u]); np.add.at(cnt_f, ids, nf_t[u])
        if np_t[u] > 0:
            np.add.at(sur_p, ids, v * np_t[u]); np.add.at(cnt_p, ids, np_t[u])
        if np_t[u] > 0 or nf_t[u] > 0:
            _, vf = surprisal(mf, s, vocab, bos, rng)
            ce_f[u] = vf.mean()
    # ---- CC
    y = bug.cc[bug.passing] == 1
    tr = bug.trace[bug.passing]
    sig = {"TLM-LLR": (ce_p - ce_f)[tr], "TLM-CEfail": -ce_f[tr],
           "ngram-LLR n=2": M.llr_scores(bug, 2)[tr]}
    nfp, npp = M._counts(bug)
    piv, Cb, _ = M.posterior(bug, C.FPCC, nfp, npp)
    sig["FPCC p"] = (Cb @ piv)[tr]
    row = dict(bug=bug.key, program=bug.project, n_pass=int(y.size), n_cc=int(y.sum()), sec=0.0)
    for k, s in sig.items():
        row[f"auc[{k}]"] = roc_auc_score(y, s) if 0 < y.sum() < y.size else np.nan
        row[f"r98[{k}]"] = rp(y, np.asarray(s, float)) if y.sum() else np.nan
    # ---- FL (line level)
    with np.errstate(invalid="ignore", divide="ignore"):
        ptscore = np.nan_to_num(sur_f / cnt_f) - np.nan_to_num(sur_p / cnt_p)
        ptscore = np.where(cnt_f > 0, ptscore, -np.inf)
    line = np.full(bug.n_lines, -np.inf)
    np.maximum.at(line, bug.pt_line[1:npts + 1], ptscore[1:npts + 1])
    line[0] = -np.inf
    cand = np.asarray(bug.cov_line.sum(axis=0)).ravel() > 0
    cand[0] = False
    row["rank[TLM-surprisal]"] = rank_first(line, cand, bug.fault_lines)
    orig = H.fl(bug)
    if orig:
        row["rank[ochiai]"] = orig["ochiai"]["first"]
        row["rank[dstar2]"] = orig["dstar2"]["first"]
    row["sec"] = time.time() - t0
    return row


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--programs", default="tcas,schedule")
    ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--steps", type=int, default=400)
    ap.add_argument("--tag", default="")
    a = ap.parse_args()
    progs = a.programs.split(",")
    paths = [str(p) for p in H.bug_paths(H.FEATURES, "Siemens") if p.parent.name in progs]
    from multiprocessing import get_context
    import functools
    with get_context("fork").Pool(a.jobs) as pool:
        rows = [r for r in pool.imap_unordered(functools.partial(one, steps=a.steps), paths) if r]
    df = pd.DataFrame(rows).sort_values("bug")
    out = HERE / "results" / f"tlm_siemens{a.tag}"
    out.mkdir(parents=True, exist_ok=True)
    df.to_csv(out / "perbug.csv", index=False)
    sigs = [c[4:-1] for c in df.columns if c.startswith("auc[")]
    L = [f"# Transformer trace LM pilot, Siemens {','.join(progs)} ({len(df)} versions, steps={a.steps})\n",
         "## CC ranking (mean over versions)\n", "| signal | AUC | R@P98 |", "|---|---|---|"]
    for s in sigs:
        L.append(f"| {s} | {df[f'auc[{s}]'].mean():.3f} | {df[f'r98[{s}]'].mean():.3f} |")
    L += ["\n## FL, line level, tie-averaged first faulty rank\n", "| method | MFR | Top-1 | Top-5 | Top-10 |", "|---|---|---|---|---|"]
    for c in [c for c in df.columns if c.startswith("rank[")]:
        v = df[c].dropna()
        L.append(f"| {c[5:-1]} | {v.mean():.2f} | {(v <= 1).sum()} | {(v <= 5).sum()} | {(v <= 10).sum()} |")
    L.append(f"\nmean seconds per version: {df.sec.mean():.1f}")
    (out / "summary.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
