"""Public GZoltar coverage of Defects4J v1.2 (Pearson et al., fault-localization.cs.washington.edu) -> our feature files.

Same .npz layout as extract.py, so that sota.py, FPCC and the baselines run unchanged. Differences to our own traces:
coverage is binary and statement-level (point = matrix column), there are no counts and no order.
Fault = labelled changed lines, omission lines and their candidate lines of fault-localization-data that occur in the
spectra. CC = passing test covering a fault column.
usage: uw_build.py   reads work/method/uw/gz/<Project>-<id>.tar.gz, writes work/method/features_uw/d4juw/<Project>/v<id>.npz
"""
import io
import json
import sys
import tarfile
from concurrent.futures import ProcessPoolExecutor

import numpy as np

import harness as H

sys.path.insert(0, str(H.EP / "benchmarks_datasets" / "defects4j_instrumenter"))
from defects4j_efl_instrumenter.labels import load_labels  # noqa: E402

GZ = H.EP / "work" / "method" / "uw" / "gz"
OUT = H.EP / "work" / "method" / "features_uw" / "d4juw"


def build(path):
    pr, bug = path.name[:-len(".tar.gz")].rsplit("-", 1)
    out = OUT / pr / f"v{bug}.npz"
    if out.exists():
        return f"{pr}-{bug} cached"
    with tarfile.open(path) as tf:
        mem = {m.name.rsplit("/", 1)[-1]: m for m in tf.getmembers() if m.isfile()}
        if not {"matrix", "spectra"} <= set(mem):
            return f"{pr}-{bug} SKIP no matrix or spectra"
        spec = tf.extractfile(mem["spectra"]).read().decode("latin-1").split()
        n = len(spec)
        seen, ptr, idx, trace, ok = {}, [0], [], [], []
        for ln in io.BufferedReader(tf.extractfile(mem["matrix"]), 1 << 20):
            ln = ln.rstrip()
            if not ln:
                continue
            assert ln[-1:] in b"+-" and len(ln) == 2 * n + 1, (pr, bug, len(ln), n)
            on = np.flatnonzero(np.frombuffer(ln[:-1:2], np.uint8) == ord("1")).astype(np.int32) + 1
            k = on.tobytes()
            if k not in seen:
                seen[k] = len(seen)
                idx.append(on)
                ptr.append(ptr[-1] + len(on))
            trace.append(seen[k])
            ok.append(ln[-1:] == b"+")
    cls, line = zip(*(s.rsplit("#", 1) for s in spec))
    fkey = [c.split("$")[0].replace(".", "/") + ".java" for c in cls]
    files, pf = np.unique(fkey, return_inverse=True)
    pl = np.array([int(x) for x in line], np.int32)
    lab = load_labels().get((pr, int(bug)))
    want = (set(lab.changed) | set(lab.omissions) | {c for v in lab.candidates.values() for c in v}) if lab else set()
    fault = np.array([i + 1 for i, k in enumerate(zip(fkey, pl.tolist())) if k in want], np.int64)
    ok, trace = np.array(ok), np.array(trace, np.int64)
    hit = np.array([bool(np.isin(a, fault).any()) for a in idx])[trace] if len(idx) else np.zeros(0, bool)
    cc = (hit & ok).astype(np.int64)
    meta = dict(dataset="fault-localization.cs.washington.edu", benchmark=dict(name="d4juw", project=pr, bug=bug),
                manifest_status="ok", label_status="ok" if fault.size else "unmapped", fault_kind="",
                counts=dict(tests=len(ok), fail=int((~ok).sum()), cc=int(cc.sum()), points=n))
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".tmp.npz")
    ix = np.concatenate(idx) if idx else np.zeros(0, np.int32)
    np.savez_compressed(tmp, n_points=np.int64(n), uni_idx=ix, uni_cnt=np.ones(len(ix), np.int64), uni_ptr=np.array(ptr, np.int64),
                        test_status=np.where(ok, "T", "F"), test_cc=cc, test_trace=trace, test_name=np.array([f"t{i}" for i in range(len(ok))]),
                        pt_file=np.concatenate([[0], pf]).astype(np.int32), pt_line=np.concatenate([[0], pl]),
                        pt_function=np.array(["", *cls]), files=files, fault_points=fault, meta=json.dumps(meta))
    tmp.rename(out)
    c = meta["counts"]
    return f"{pr}-{bug} tests {c['tests']} fail {c['fail']} cc {c['cc']} points {n} fault {fault.size} of {len(want)}"


if __name__ == "__main__":
    ps = sorted(GZ.glob("*.tar.gz"), key=lambda p: p.stat().st_size)
    with ProcessPoolExecutor(3) as ex:
        for r in ex.map(build, ps):
            print(r, flush=True)
