"""Vectorised n-gram language models over predicate traces, with exact leave-one-out.

Tokens: predicate ids mapped to 0..P-1, <s>=P, </s>=P+1. A trace t of length L is padded
with N-1 <s> and one </s>; every one of its L+1 predicted positions has exactly one N-gram
(the token plus its N-1 predecessors), so a trace is fully described by its N-gram count
vector. All lower-order j-grams are suffixes of those N-grams. This gives:

  * Corpus.M  : sparse [unique traces x unique N-grams] count matrix
  * a model is defined by a non-negative weight per unique trace (its multiplicity in
    the training set); raw counts at every order are linear in those weights.

Smoothing (P_0(w) = 1/|V|, |V| = P+1 predictable tokens; h' = h minus its first token):

  KN  (interpolated Kneser-Ney, one discount per order, D_j = n1/(n1+2 n2)):
        P_j(w|h) = [max(a_j(hw) - D_j, 0) + D_j * B_j(h) * P_{j-1}(w|h')] / A_j(h)
        a_j = raw count c(hw) for j = N or if hw starts with <s>, else the continuation
              count N1+(. hw) = #distinct (j+1)-gram types with suffix hw,
        A_j(h) = sum_w a_j(hw),  B_j(h) = #{w : a_j(hw) > 0};  P_j = P_{j-1} if A_j(h) = 0.
  WB  (interpolated Witten-Bell): a_j = raw counts at every order,
        P_j(w|h) = [a_j(hw) + B_j(h) P_{j-1}(w|h')] / [A_j(h) + B_j(h)]
  ADD (additive, order N only):  P(w|h) = (c(hw) + k) / (c(h) + k |V|),  k = 0.1

Leave-one-out (LOO): when scoring trace t under a model whose training set contains t,
one copy of t's counts is subtracted from every statistic that t touches: raw counts,
type existence (a type disappears when its count drops to 0), hence KN continuation
counts, context sums A and type counts B. All other statistics are unchanged, so this is
exact LOO except that the discounts D_j are kept at their full-corpus value.
"""
from __future__ import annotations

import numpy as np
import scipy.sparse as sp

ADD_K = 0.1


class Corpus:
    """Unique (trace, status) pairs of one version, encoded as N-gram count vectors."""

    def __init__(self, v, N: int):
        self.N = N
        P = len(v.preds)
        self.P = P
        self.BOS, self.EOS = P, P + 1
        self.B = np.int64(P + 2)
        self.V = P + 1
        groups: dict = {}
        for i, (t, f) in enumerate(zip(v.traces, v.failed)):
            groups.setdefault((t.tobytes(), bool(f)), []).append(i)
        self.groups = list(groups.values())
        nU = len(self.groups)
        self.test_to_u = np.empty(len(v.traces), np.int64)
        for u, g in enumerate(self.groups):
            self.test_to_u[g] = u
        first = np.array([g[0] for g in self.groups])
        self.mult = np.array([len(g) for g in self.groups], float)
        self.failed = v.failed[first]
        self.cc = v.cc[first] & ~self.failed
        pw = self.B ** np.arange(N - 1, -1, -1, dtype=np.int64)
        codes, rows, lens = [], [], np.zeros(nU, np.int64)
        for u, i in enumerate(first):
            tok = np.searchsorted(v.preds, v.traces[i]).astype(np.int64)
            seq = np.concatenate([np.full(N - 1, self.BOS, np.int64), tok, [self.EOS]])
            win = np.lib.stride_tricks.sliding_window_view(seq, N)
            codes.append(win @ pw)
            rows.append(np.full(len(win), u, np.int64))
            lens[u] = len(win)
        codes = np.concatenate(codes)
        rows = np.concatenate(rows)
        self.L = lens.astype(float)
        self.ug, cols = np.unique(codes, return_inverse=True)
        nG = len(self.ug)
        M = sp.coo_matrix((np.ones(len(codes)), (rows, cols)), shape=(nU, nG)).tocsr()
        M.sum_duplicates()
        self.M = M
        coo = M.tocoo()
        self.nz_r, self.nz_u, self.nz_c = coo.row.astype(np.int64), coo.col.astype(np.int64), coo.data
        # per-order tables
        self.sfx_idx, self.types, self.ctx_idx, self.n_ctx, self.bos, self.next_to = {}, {}, {}, {}, {}, {}
        for j in range(1, N + 1):
            t, inv = np.unique(self.ug % (self.B ** j), return_inverse=True)
            self.types[j], self.sfx_idx[j] = t, inv
            ctxc, cinv = np.unique(t // self.B, return_inverse=True)
            self.ctx_idx[j], self.n_ctx[j] = cinv, len(ctxc)
            self.bos[j] = (t // (self.B ** (j - 1))) == self.BOS
        for j in range(1, N):
            self.next_to[j] = np.searchsorted(self.types[j], self.types[j + 1] % (self.B ** j))
        # per-order pair structure (unique trace x j-gram) used by LOO
        self._pairs = {}
        for j in range(1, N + 1):
            g = self.sfx_idx[j][self.nz_u]
            key = self.nz_r * len(self.types[j]) + g
            pk, pinv = np.unique(key, return_inverse=True)
            pr, pg = pk // len(self.types[j]), pk % len(self.types[j])
            ckey = pr * self.n_ctx[j] + self.ctx_idx[j][pg]
            ck, cinv = np.unique(ckey, return_inverse=True)
            self._pairs[j] = dict(pk=pk, pinv=pinv, pr=pr, pg=pg, cinv=cinv, nck=len(ck))

    # ------------------------------------------------------------------ statistics
    def stats(self, w: np.ndarray, smoothing: str):
        N = self.N
        rawN = np.bincount(self.nz_u, weights=w[self.nz_r] * self.nz_c, minlength=len(self.ug))
        st = {}
        raw = {}
        for j in range(N, 0, -1):
            raw[j] = np.bincount(self.sfx_idx[j], weights=rawN, minlength=len(self.types[j]))
        for j in range(1, N + 1):
            if smoothing == "kn" and j < N:
                cont = np.bincount(self.next_to[j], weights=(raw[j + 1] > 0.5).astype(float),
                                   minlength=len(self.types[j]))
                a = np.where(self.bos[j], raw[j], cont)
            else:
                cont = None
                a = raw[j]
            A = np.bincount(self.ctx_idx[j], weights=a, minlength=self.n_ctx[j])
            Bn = np.bincount(self.ctx_idx[j], weights=(a > 0.5).astype(float), minlength=self.n_ctx[j])
            n1 = np.sum(np.isclose(a, 1))
            n2 = np.sum(np.isclose(a, 2))
            D = float(np.clip(n1 / (n1 + 2 * n2), 0.05, 0.95)) if n1 > 0 else 0.5
            st[j] = dict(raw=raw[j], cont=cont, a=a, A=A, Bn=Bn, D=D)
        return st

    @staticmethod
    def _interp(smoothing, a, A, Bn, D, Plow):
        with np.errstate(divide="ignore", invalid="ignore"):
            if smoothing == "kn":
                P = (np.maximum(a - D, 0) + D * Bn * Plow) / A
            else:  # wb
                P = (a + Bn * Plow) / (A + Bn)
        return np.where(A > 0.5, P, Plow)

    def logp(self, w: np.ndarray, smoothing: str, st=None) -> np.ndarray:
        """log2 P(token | N-1 history) for every unique N-gram, model trained with weights w."""
        st = st or self.stats(w, smoothing)
        N = self.N
        if smoothing == "add":
            j = N
            g = self.sfx_idx[j]
            c = self.ctx_idx[j][g]
            P = (st[j]["raw"][g] + ADD_K) / (st[j]["A"][c] + ADD_K * self.V)
            return np.log2(P)
        P = np.full(len(self.ug), 1.0 / self.V)
        for j in range(1, N + 1):
            g = self.sfx_idx[j]
            c = self.ctx_idx[j][g]
            s = st[j]
            P = self._interp(smoothing, s["a"][g], s["A"][c], s["Bn"][c], s["D"], P)
        return np.log2(P)

    def logp_loo(self, w: np.ndarray, smoothing: str, loo: np.ndarray, st=None) -> np.ndarray:
        """log2 P per non-zero (trace, N-gram) entry, with trace r's own counts removed
        (one copy) when loo[r] = 1."""
        st = st or self.stats(w, smoothing)
        N = self.N
        removed_next = None  # (pair keys at order j+1 that disappeared)
        per = {}
        for j in range(N, 0, -1):
            pp = self._pairs[j]
            nt = len(self.types[j])
            s = st[j]
            cpair = np.bincount(pp["pinv"], weights=self.nz_c)
            raw_new = s["raw"][pp["pg"]] - loo[pp["pr"]] * cpair
            removed = (s["raw"][pp["pg"]] > 0.5) & (raw_new < 0.5)
            if smoothing == "kn" and j < N:
                dec = np.zeros(len(pp["pk"]))
                if removed_next is not None and len(removed_next[0]):
                    r_, h_ = removed_next
                    k2 = r_ * nt + self.next_to[j][h_]
                    uk, cnt = np.unique(k2, return_counts=True)
                    pos = np.searchsorted(pp["pk"], uk)
                    dec[pos] += cnt
                a_new = np.where(self.bos[j][pp["pg"]], raw_new, s["cont"][pp["pg"]] - dec)
            else:
                a_new = raw_new
            a_old = s["a"][pp["pg"]]
            delta = a_old - a_new
            lost = ((a_old > 0.5) & (a_new < 0.5)).astype(float)
            dA = np.bincount(pp["cinv"], weights=delta, minlength=pp["nck"])
            dB = np.bincount(pp["cinv"], weights=lost, minlength=pp["nck"])
            ctx_of_pair = self.ctx_idx[j][pp["pg"]]
            A_new = s["A"][ctx_of_pair] - dA[pp["cinv"]]
            B_new = s["Bn"][ctx_of_pair] - dB[pp["cinv"]]
            per[j] = (a_new, A_new, B_new, s["D"])
            removed_next = (pp["pr"][removed], pp["pg"][removed])
        if smoothing == "add":
            a_new, A_new, _, _ = per[N]
            pinv = self._pairs[N]["pinv"]
            return np.log2((a_new[pinv] + ADD_K) / (A_new[pinv] + ADD_K * self.V))
        P = np.full(len(self.nz_u), 1.0 / self.V)
        for j in range(1, N + 1):
            a_new, A_new, B_new, D = per[j]
            pinv = self._pairs[j]["pinv"]
            P = self._interp(smoothing, a_new[pinv], A_new[pinv], B_new[pinv], D, P)
        return np.log2(P)

    # ------------------------------------------------------------------ helpers
    def H_from_logp(self, logp_u: np.ndarray, mask_u: np.ndarray | None = None) -> np.ndarray:
        """Per-token cross-entropy (bits) of every unique trace; optional N-gram mask."""
        x = logp_u if mask_u is None else logp_u * mask_u
        return -(self.M @ x) / self.L

    def H_from_nz(self, logp_nz: np.ndarray, mask_u: np.ndarray | None = None) -> np.ndarray:
        x = self.nz_c * logp_nz
        if mask_u is not None:
            x = x * mask_u[self.nz_u]
        return -np.bincount(self.nz_r, weights=x, minlength=len(self.L)) / self.L
