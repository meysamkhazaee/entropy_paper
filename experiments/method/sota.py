"""Re-implementations of TriCoCo (Xie et al., TSE 2024) and EVANS (Liu et al., ASE 2025) on our traces.

Both follow the authors' released code (anonymous.4open.science/r/TriCoCo-6B24 and /r/EVANS-B651), with the
published hyper-parameters and no tuning on our data; loops are vectorised where the result is identical.
Input per bug: included tests x executed lines (binary, line = (file, line) as in harness.py), label = failing.

TriCoCo (complete in the released code, label-free):
  CCE = lines with fT = 1 and pT <= 0.5; on the CCE columns, three features per passing test (mean Ochiai of the
  covered high (>= .5) or else low lines, ratio of high lines, 1 / min distance to a failing test in the
  Ochiai-weighted space), standardised; a test with >= 2 features <= 0.5 is a "true passing" test, the others are
  CC candidates. A triplet net (anchor true passing, positive random true passing, negative random failing; MSE
  on the softmax of the two distances; SGD lr .01 momentum .5, batch 16, 29 epochs) is trained; a candidate is CC
  when, for >= ceil(|F| / 2) failing tests, softmax(d(cand, random true passing), d(cand, failing))[0] >= 0.5.

EVANS (the released code stops at a ranking; gaps filled from the paper, marked [completion]):
  masked-reconstruction pre-training of an MLP auto-encoder (5 % of dims set to -1, MSE, Adam 1e-3, batch 64,
  30 epochs; the optimiser is re-created every step as in the released code); the 20 % of passing tests with the
  lowest minimum cosine similarity (encoder output) to the failing tests are high-confidence negatives (HN);
  a pair classifier on the shared encoder is trained on (HN, failing) = different, (failing, failing) and
  (HN, HN) = same (cross-entropy, Adam 1e-3, batch 32, 100 epochs). [completion] A remaining passing test is CC
  when its probability of being "same" as some failing test exceeds 0.5 (Eq. 10 of the paper: closer to a
  positive than to a negative); HN tests are not CC. The paper's progressive fine-tuning with a validation set
  and adaptive weights is not in the released code and is not used (a validation set would need CC labels).
"""
from __future__ import annotations

import math

import numpy as np
import scipy.sparse as sp

from harness import Bug

SEED = 1


def _matrix(bug: Bug):
    """tests x executed lines (dense float32), failing mask."""
    C = bug.cov_line[bug.trace]
    used = np.asarray(C.sum(axis=0)).ravel() > 0
    used[0] = False
    X = C[:, used].toarray().astype(np.float32)
    return X, bug.failing.copy()


def _torch():
    import torch
    torch.set_num_threads(int(__import__("os").environ.get("SOTA_THREADS", "2")))
    return torch


# ---------------------------------------------------------------- TriCoCo

def _ochiai(X, fail):
    ncf = X[fail].sum(0)
    ncs = X[~fail].sum(0)
    nf = fail.sum()
    with np.errstate(divide="ignore", invalid="ignore"):
        s = ncf / np.sqrt(nf * (ncf + ncs))
    return np.nan_to_num(s)


def _tricoco_split(Xc, fail, threshold=(0.5, 0.5, 0.5)):
    """returns (true passing idx, candidate idx) over all tests, from the CCE-restricted matrix."""
    pas = np.flatnonzero(~fail)
    s = _ochiai(Xc, fail)
    P = Xc[pas]
    high = (s >= 0.5) & (s <= 1.0)
    low = (s < 0.5) & (s >= 0)
    hc, hs = P @ high, P @ (s * high)
    lc, ls = P @ low, P @ (s * low)
    ssp = np.where(hc > 0, hs / np.maximum(hc, 1), np.where(lc > 0, ls / np.maximum(lc, 1), 0.0))
    cr = hc / len(s)
    Pv, Fv = P * s, Xc[fail] * s
    d = np.sqrt(((Pv[:, None, :] - Fv[None, :, :]) ** 2).sum(-1)).min(1)
    sf = 1.0 / np.maximum(d, 1e-8)
    F = np.stack([ssp, cr, sf], 1)
    sd = F.std(0)
    Z = (F - F.mean(0)) / np.where(sd > 0, sd, 1.0)
    votes = (Z <= np.asarray(threshold)).sum(1)
    tp = votes >= len(threshold) / 2
    return pas[tp], pas[~tp]


def tricoco(bug: Bug, cita: float = 0.5, epochs: int = 30, return_prob: bool = False):
    X, fail = _matrix(bug)
    pred = np.zeros(len(fail), bool)
    if not (~fail).any() or not fail.any():
        return pred
    fT = X[fail].mean(0)
    pT = X[~fail].mean(0)
    cce = (fT == 1.0) & (pT <= cita)
    if not cce.any():
        return pred
    Xc = X[:, cce]
    if (~fail).sum() <= 1:
        return pred
    tpi, cand = _tricoco_split(Xc, fail)
    if len(tpi) == 0 or len(cand) == 0:
        return pred
    torch = _torch()
    import torch.nn as nn
    import torch.nn.functional as Fn
    torch.manual_seed(SEED)
    rng = np.random.default_rng(SEED)
    d = Xc.shape[1]
    h1 = math.floor(d * 1.5)
    h2 = math.floor(h1 * 1.5)
    net = nn.Sequential(nn.Linear(d, h1), nn.Dropout(.25), nn.Linear(h1, h2), nn.Dropout(.25),
                        nn.Linear(h2, h1), nn.Dropout(.25), nn.Linear(h1, d), nn.Dropout(.25), nn.Linear(d, 128))

    def probs(a, p, f):
        da = Fn.pairwise_distance(net(a), net(p), p=2)
        db = Fn.pairwise_distance(net(a), net(f), p=2)
        return torch.softmax(torch.vstack((da, db)), dim=0)

    opt = torch.optim.SGD(net.parameters(), lr=0.01, momentum=0.5)
    T, Fx = torch.tensor(Xc[tpi]), torch.tensor(Xc[fail])
    bs = min(16, len(tpi))
    for _ in range(1, epochs):
        net.train()
        order = rng.permutation(len(tpi))
        for i in range(0, len(order), bs):
            b = order[i:i + bs]
            a = T[b]
            p = T[rng.integers(len(tpi), size=len(b))]
            f = Fx[rng.integers(Fx.shape[0], size=len(b))]
            pr = probs(a, p, f)
            target = torch.tensor([[0.0] * len(b), [1.0] * len(b)])
            loss = Fn.mse_loss(pr, target)
            opt.zero_grad()
            loss.backward()
            opt.step()
    net.eval()
    nf = Fx.shape[0]
    with torch.no_grad():
        C = torch.tensor(Xc[cand])
        votes = np.zeros(len(cand))
        score = np.zeros(len(cand))
        for j in range(nf):
            p = T[rng.integers(len(tpi), size=len(cand))]
            pr = probs(C, p, Fx[j].expand(len(cand), -1))[0].numpy()
            votes += pr >= cita
            score += pr
    hit = votes >= math.ceil(nf / 2)
    pred[cand[hit]] = True
    if return_prob:
        prob = np.zeros(len(fail))
        prob[cand] = score / nf
        return pred, prob
    return pred


# ---------------------------------------------------------------- EVANS

def _evans_models(torch, d):
    import torch.nn as nn
    import torch.nn.functional as Fn

    class Enc(nn.Module):
        def __init__(self):
            super().__init__()
            self.fc1, self.fc2, self.fc3 = nn.Linear(d, 1024), nn.Linear(1024, 512), nn.Linear(512, 256)
            self.fc4, self.fc5 = nn.Linear(256, 128), nn.Linear(128, 16)
            self.bn1, self.bn2, self.bn3 = nn.BatchNorm1d(1024), nn.BatchNorm1d(512), nn.BatchNorm1d(256)

        def forward(self, x):
            t = self.training
            x = Fn.dropout(Fn.relu(self.bn1(self.fc1(x))), .2, t)
            x = Fn.dropout(Fn.relu(self.bn2(self.fc2(x))), .25, t)
            x = Fn.dropout(Fn.relu(self.bn3(self.fc3(x))), .3, t)
            x = Fn.dropout(Fn.relu(self.fc4(x)), .35, t)
            return Fn.relu(self.fc5(x))

    class Dec(nn.Module):
        def __init__(self):
            super().__init__()
            self.fc1, self.fc2, self.fc3 = nn.Linear(16, 128), nn.Linear(128, 256), nn.Linear(256, 512)
            self.fc4, self.fc5 = nn.Linear(512, 1024), nn.Linear(1024, d)
            self.bn1, self.bn2 = nn.BatchNorm1d(512), nn.BatchNorm1d(1024)

        def forward(self, x):
            t = self.training
            x = Fn.dropout(Fn.relu(self.fc1(x)), .35, t)
            x = Fn.dropout(Fn.relu(self.fc2(x)), .3, t)
            x = Fn.dropout(Fn.relu(self.bn1(self.fc3(x))), .25, t)
            x = Fn.dropout(Fn.relu(self.bn2(self.fc4(x))), .2, t)
            return torch.sigmoid(self.fc5(x))

    return Enc(), Dec()


def _batches(n, bs, rng):
    order = rng.permutation(n)
    out = [order[i:i + bs] for i in range(0, n, bs)]
    if len(out) > 1 and len(out[-1]) == 1:  # BatchNorm cannot train on a single sample
        out[-2] = np.concatenate([out[-2], out[-1]])
        out.pop()
    return out


def evans(bug: Bug, k: float = 0.2, return_prob: bool = False):
    X, fail = _matrix(bug)
    n = len(fail)
    pred = np.zeros(n, bool)
    pas = np.flatnonzero(~fail)
    fi = np.flatnonzero(fail)
    if len(pas) == 0 or len(fi) == 0 or n < 3:
        return (pred, np.zeros(n)) if return_prob else pred
    torch = _torch()
    import torch.nn as nn
    torch.manual_seed(SEED)
    rng = np.random.default_rng(SEED)
    d = X.shape[1]
    enc, dec = _evans_models(torch, d)
    # pre-training on masked coverage
    Xm = X.copy()
    m = int(d * 0.05)
    if m:
        for i in range(n):
            Xm[i, rng.choice(d, m, replace=False)] = -1
    Xt, Xmt = torch.tensor(X), torch.tensor(Xm)
    params = list(enc.parameters()) + list(dec.parameters())
    for _ in range(30):
        enc.train(); dec.train()
        for b in _batches(n, 64, rng):
            out = dec(enc(Xmt[b]))
            loss = torch.nn.functional.mse_loss(out, Xt[b])
            opt = torch.optim.Adam(params, lr=1e-3)  # re-created every step, as released
            opt.zero_grad()
            loss.backward()
            opt.step()
    # high-confidence negatives (released code: lowest minimum cosine similarity to the failing tests)
    enc.eval()
    with torch.no_grad():
        Z = enc(Xt).numpy()
    Zn = Z / np.maximum(np.linalg.norm(Z, axis=1, keepdims=True), 1e-12)
    sim = Zn[pas] @ Zn[fi].T
    dist = sim.min(1)  # released code keeps the minimum cosine similarity to any failing test
    order = np.argsort(dist, kind="stable")
    hp_num = int(len(pas) * k)
    hp, unl = pas[order[:hp_num]], pas[order[hp_num:]]
    if hp_num == 0 or len(unl) == 0:
        return (pred, np.zeros(n)) if return_prob else pred
    # weakly supervised pair classifier
    clf = nn.Sequential(nn.Linear(32, 32), nn.ReLU(), nn.Dropout(0.3), nn.Linear(32, 2))
    a_, b_, y_ = [], [], []
    for h in hp:
        for f in fi:
            a_.append(h); b_.append(f); y_.append(1)
    if len(fi) > 1:
        for f in fi:
            a_.append(f); b_.append(fi[rng.integers(len(fi))]); y_.append(0)
    for h in hp:
        a_.append(h); b_.append(hp[rng.integers(len(hp))]); y_.append(0)
    A, B, Y = np.array(a_), np.array(b_), torch.tensor(y_)
    opt = torch.optim.Adam(list(enc.parameters()) + list(clf.parameters()), lr=1e-3)
    ce = nn.CrossEntropyLoss()
    for _ in range(100):
        enc.train(); clf.train()
        for b in _batches(len(A), 32, rng):
            logits = clf(torch.cat([enc(Xt[A[b]]), enc(Xt[B[b]])], 1))
            loss = ce(logits, Y[b])
            opt.zero_grad()
            loss.backward()
            opt.step()
    enc.eval(); clf.eval()
    with torch.no_grad():
        Zu = enc(Xt[unl])
        Zf = enc(Xt[fi])
        same = np.zeros(len(unl))
        for j in range(len(fi)):
            p = torch.softmax(clf(torch.cat([Zu, Zf[j].expand(len(unl), -1)], 1)), 1)[:, 0].numpy()
            same = np.maximum(same, p)
    pred[unl[same > 0.5]] = True  # [completion]
    if return_prob:
        prob = np.zeros(n)
        prob[unl] = same
        return pred, prob
    return pred


SOTA = {"TriCoCo": tricoco, "EVANS": evans}
