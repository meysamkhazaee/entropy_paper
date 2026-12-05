"""Stream an efl-dataset-v3 directory into a compact per-bug feature file (npz).

Never holds a whole trace file in memory: traces.bin.zst is decoded as a stream in chunks, and
per unique trace we keep only
  * unigram counts (point -> count),
  * bigram and trigram counts (code -> count), codes remapped to a per-bug vocabulary.
Test metadata (status, cc label, trace index), the source map (point -> (file, line)) and the fault
points are stored too. Output: <out>/<benchmark>/<project>/v<bug>.npz

usage: extract.py OUT DATASET_DIR [DATASET_DIR ...]
env EFL_ORDERS: n-gram orders to extract, comma separated (default "" = unigram coverage/counts only; "2,3" for the
n-gram ablations). Unigram-only extraction keeps O(points) memory per trace whatever the trace length.
"""
from __future__ import annotations

import io
import os
import json
import struct
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import zstandard

HEADER = struct.Struct("<4sIIQQ")
CHUNK_IDS = int(os.environ.get("EFL_CHUNK_IDS", 1 << 24))  # ids per read


def _zst_text(path: Path) -> str:
    with path.open("rb") as fh:
        return zstandard.ZstdDecompressor(max_window_size=1 << 27).stream_reader(fh).read().decode()


def read_tsv(path: Path) -> list[dict[str, str]]:
    lines = _zst_text(path).split("\n")
    head = lines[0].split("\t")
    return [dict(zip(head, ln.split("\t"))) for ln in lines[1:] if ln]


class _Acc:
    """Accumulates value counts of int64 codes over chunks."""

    def __init__(self):
        self.parts: list[tuple[np.ndarray, np.ndarray]] = []
        self.size = 0

    def add(self, codes: np.ndarray) -> None:
        if codes.size == 0:
            return
        vc = pd.Series(codes, copy=False).value_counts(sort=False)
        self.parts.append((vc.index.to_numpy(np.int64), vc.to_numpy(np.int64)))
        self.size += len(vc)
        if len(self.parts) > 64:
            self._merge()

    def _merge(self) -> None:
        k = np.concatenate([p[0] for p in self.parts])
        v = np.concatenate([p[1] for p in self.parts])
        s = pd.Series(v).groupby(k).sum()
        self.parts = [(s.index.to_numpy(np.int64), s.to_numpy(np.int64))]

    def result(self) -> tuple[np.ndarray, np.ndarray]:
        if not self.parts:
            return np.zeros(0, np.int64), np.zeros(0, np.int64)
        self._merge()
        return self.parts[0]


def extract(dataset: Path, out_root: Path, orders=None) -> Path:
    if orders is None:
        orders = tuple(int(x) for x in os.environ.get("EFL_ORDERS", "").split(",") if x)
    t0 = time.time()
    man = json.loads((dataset / "manifest.json").read_text())
    bm = man["benchmark"]
    out = out_root / bm["name"] / bm["project"] / f"v{bm['bug']}.npz"
    if out.exists():
        return out
    out.parent.mkdir(parents=True, exist_ok=True)
    tests = read_tsv(dataset / "tests.tsv.zst")
    smap = read_tsv(dataset / "source_map.tsv.zst")
    fault = json.loads((dataset / "fault.json").read_text())
    npts = len(smap)
    base = np.int64(npts + 1)

    with (dataset / "traces.bin.zst").open("rb") as fh:
        rd = zstandard.ZstdDecompressor(max_window_size=1 << 27).stream_reader(fh, read_size=1 << 22)

        def readn(n: int) -> bytes:
            buf = io.BytesIO()
            while n > 0:
                b = rd.read(min(n, 1 << 26))
                if not b:
                    raise EOFError("truncated traces.bin")
                buf.write(b)
                n -= len(b)
            return buf.getvalue()

        magic, ver, width, U, I = HEADER.unpack(readn(HEADER.size))
        assert magic == b"EFLT" and ver == 3 and width in (2, 4)
        lengths = np.frombuffer(readn(8 * U), dtype="<u8").astype(np.int64)
        assert int(lengths.sum()) == I
        dt = "<u2" if width == 2 else "<u4"
        uni_idx, uni_cnt, uni_ptr = [], [], [0]
        ng_codes = {n: [] for n in orders}
        ng_cnt = {n: [] for n in orders}
        ng_ptr = {n: [0] for n in orders}
        for ti in range(U):
            remaining = int(lengths[ti])
            uc = np.zeros(npts + 1, np.int64)
            accs = {n: _Acc() for n in orders}
            tail = np.zeros(0, np.int64)
            while remaining > 0:
                take = min(remaining, CHUNK_IDS)
                ids = np.frombuffer(readn(take * width), dtype=dt).astype(np.int64)
                remaining -= take
                uc += np.bincount(ids, minlength=npts + 1)
                seq = np.concatenate([tail, ids]) if tail.size else ids
                for n in orders:
                    sub = seq[max(0, tail.size - (n - 1)):]
                    if sub.size >= n:
                        code = sub[: sub.size - n + 1].copy()
                        for j in range(1, n):
                            code = code * base + sub[j: sub.size - n + 1 + j]
                        accs[n].add(code)
                keep = max(orders) - 1 if orders else 0
                tail = seq[-keep:].copy() if keep else np.zeros(0, np.int64)
                del seq, ids
            nz = np.flatnonzero(uc)
            uni_idx.append(nz.astype(np.int32))
            uni_cnt.append(uc[nz])
            uni_ptr.append(uni_ptr[-1] + nz.size)
            for n in orders:
                k, v = accs[n].result()
                ng_codes[n].append(k)
                ng_cnt[n].append(v)
                ng_ptr[n].append(ng_ptr[n][-1] + k.size)
        assert rd.read(1) == b""

    data = {
        "n_points": np.int64(npts),
        "uni_idx": np.concatenate(uni_idx) if uni_idx else np.zeros(0, np.int32),
        "uni_cnt": np.concatenate(uni_cnt) if uni_cnt else np.zeros(0, np.int64),
        "uni_ptr": np.asarray(uni_ptr, np.int64),
    }
    for n in orders:
        allc = np.concatenate(ng_codes[n]) if ng_codes[n] else np.zeros(0, np.int64)
        vocab, inv = np.unique(allc, return_inverse=True)
        data[f"ng{n}_vocab"] = vocab
        data[f"ng{n}_idx"] = inv.astype(np.int32)
        data[f"ng{n}_cnt"] = np.concatenate(ng_cnt[n]) if ng_cnt[n] else np.zeros(0, np.int64)
        data[f"ng{n}_ptr"] = np.asarray(ng_ptr[n], np.int64)
    inc = [t for t in tests if t["included"] == "1"]
    data["test_status"] = np.array([t["status"] for t in inc])
    data["test_cc"] = np.array([int(t["cc"]) for t in inc], np.int8)
    data["test_trace"] = np.array([int(t["trace_index"]) for t in inc], np.int64)
    data["test_trigger"] = np.array([int(t["official_trigger"]) for t in inc], np.int8)
    data["test_name"] = np.array([t["name"] for t in inc])
    files = sorted({r["file"] for r in smap})
    fidx = {f: i for i, f in enumerate(files)}
    data["pt_file"] = np.array([0] + [fidx[r["file"]] for r in smap], np.int32)
    data["pt_line"] = np.array([0] + [int(r["line"]) for r in smap], np.int32)
    data["pt_function"] = np.array([""] + [r["function"] for r in smap])
    data["files"] = np.array(files)
    data["fault_points"] = np.asarray(fault.get("fault_point_ids", []), np.int64)
    meta = {
        "dataset": str(dataset), "benchmark": bm, "manifest_status": man["status"],
        "label_status": fault["status"], "fault_kind": fault.get("fault_kind"), "counts": man["counts"],
        "orders": list(orders), "seconds": round(time.time() - t0, 1),
    }
    data["meta"] = np.array(json.dumps(meta))
    tmp = out.with_suffix(".tmp.npz")
    np.savez_compressed(tmp, **data)
    tmp.rename(out)
    return out


def main(argv: list[str]) -> int:
    out_root = Path(argv[0])
    for d in argv[1:]:
        t0 = time.time()
        p = extract(Path(d), out_root)
        import resource
        rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6
        print(f"{d} -> {p} {time.time() - t0:.1f}s peak_rss={rss:.2f}GB", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
