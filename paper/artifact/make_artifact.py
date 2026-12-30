"""Build the Zenodo package in work/zenodo: lfp-artifact.zip (code, results), lfp-data.zip (trace features) and
lfp-traces.zip (raw traces). usage: work/method/.venv/bin/python paper/artifact/make_artifact.py code | data | traces"""
import hashlib
import io
import json
import re
import shutil
import subprocess
import sys
import zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

R = Path(__file__).resolve().parents[2]
HERE = R / "paper" / "artifact"
OUT = R / "work" / "zenodo"
TOP = "lfp-artifact"
PRIVATE = re.compile(rb"/home/\w+|192\.168\.\d|@gmail|@iust|PRIVATE KEY|[Pp]assword *[:=]")


def git(*a, cwd=R):
    return subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True, text=True).stdout


def log_excerpt():
    s = (R / "WORKLOG.md").read_text()
    data = s[s.index("## 2. Data and splits"):s.index("## 3. What was done")]
    body = s[s.index("### 3.4 "):s.index("## 4. Running things")]
    i, j = s.index("### 3.2 "), s.index("### 3.3 ")
    out = data + "## 3. Experiments\n\n" + s[i:j] + body
    out = "\n".join(l for l in out.split("\n") if not re.search(r"Owner's plan|paper/correspondence|^Seen but not in the paper", l))
    out = out.replace("(PDF from the owner, plus the public code)", "(paper and public code)")
    return ("# Experiment log\n\nExcerpt of the working log of the project: data, experiments and results in the order in which they were run, "
            "with the section numbers of\nthe original. Left out are notes on machines, planning and work on another topic. "
            "Some file names refer to working files that are not in this package.\n\n" + out)


def code():
    d = OUT / TOP
    if d.exists():
        sys.exit(f"{d} exists; move it away first")
    d.mkdir(parents=True)
    skip = {"cap.sh", "ndev.sh", "watch_extract.sh", "extract_sched.sh", "extract_all.sh"}
    for f in git("ls-files", "experiments/method", "experiments/bugsinpy").split("\n"):
        if f and Path(f).name not in skip:
            (d / f).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(R / f, d / f)
    for n in ("lfp_fresh", "lfp_fresh_sota", "lfp_test_v12", "lfp_bugsinpy", "lfp_bugsinpy_sota"):
        shutil.copytree(R / "experiments/method/results" / n, d / "expected" / n)
    (d / "paper").mkdir()
    for f in ("preregistration.md", "preregistration_fresh.md", "preregistration_bugsinpy.md", "preregistration_v3new.md", "preregistration_omission.md", "fresh_population.json", "v3new_population.json"):
        shutil.copy(R / "paper" / f, d / "paper" / f)
    sub = R / "benchmarks_datasets" / "defects4j_instrumenter"
    for f in git("ls-files", cwd=sub).split("\n"):
        if f and not f.endswith("labels/fld.tsv"):
            t = d / "tools/defects4j_instrumenter" / f
            t.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(sub / f, t)
    for p in [q for b in ("defects4j", "bugsinpy") for q in (R / "work/method/sota" / b).rglob("*.npz")]:
        t = d / p.relative_to(R)
        t.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(p, t)
    for f in ("README.md", "LICENSE", "LICENSE-DATA", "requirements.txt", "reproduce.sh", "compare.py"):
        shutil.copy(HERE / f, d / f)
    (d / "EXPERIMENT_LOG.md").write_text(log_excerpt())
    (d / "PROVENANCE.txt").write_text(
        f"Built from commit {git('rev-parse', 'HEAD').strip()}; instrumenter at commit {git('rev-parse', 'HEAD', cwd=sub).strip()}.\n\n"
        "Commits that changed hypotheses, frozen models or held-out results (newest first):\n\n"
        + git("log", "--format=%H  %ad  %s", "--date=iso", "--", "paper/preregistration.md", "paper/preregistration_fresh.md", "paper/preregistration_bugsinpy.md", "paper/preregistration_v3new.md", "paper/preregistration_omission.md",
              *[f"experiments/method/{x}" for x in ("frozen.json", "lfp_frozen.json", "lfp_learned_frozen.json", "lfp_bayes_frozen.json",
                                                    "lfp_rq3_frozen.json", "results/lfp_fresh", "results/lfp_test_v12", "results/lfp_bugsinpy", "results/bugsinpy_excluded.csv",
                                                    "lfpx_frozen.json", "results/lfpx_v3new", "results/v3new_excluded.csv", "results/omission", "results/omission_labels.txt")]))
    bad = [(str(p.relative_to(d)), m.group(0)) for p in d.rglob("*") if p.is_file() and (m := PRIVATE.search(content(p)))]
    print("private strings:", bad or "none")
    files = sorted(p for p in d.rglob("*") if p.is_file())
    (d / "SHA256SUMS").write_text("".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(d)}\n" for p in files))
    with zipfile.ZipFile(OUT / "lfp-artifact.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(x for x in d.rglob("*") if x.is_file()):
            z.write(p, p.relative_to(OUT))
    print(len(files), "files,", round((OUT / "lfp-artifact.zip").stat().st_size / 1e6, 1), "MB")


def content(p):
    if p.suffix == ".npz":
        with np.load(p) as z:
            return b"\n".join(str(z[k]).encode() for k in z.files if z[k].dtype.kind in "US" and z[k].ndim == 0)
    if p.suffix == ".gz":
        import gzip
        return gzip.decompress(p.read_bytes())
    return p.read_bytes()


def trace_dir(meta):
    return "/".join(("work", "traces", *Path(meta["dataset"]).parts[-3:]))


def clean(p):
    """Copy one feature file; the local path in its metadata becomes work/traces/project/version/scope. Arrays stay byte-identical."""
    t = OUT / "data" / TOP / p.relative_to(R)
    t.parent.mkdir(parents=True, exist_ok=True)
    tmp = t.with_suffix(".part")
    with zipfile.ZipFile(p) as a, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as b:
        for n in a.namelist():
            raw = a.read(n)
            if n == "meta.npy":
                m = json.loads(str(np.load(io.BytesIO(raw))))
                m["dataset"] = trace_dir(m)
                buf = io.BytesIO()
                np.save(buf, np.array(json.dumps(m)))
                raw = buf.getvalue()
            b.writestr(n, raw)
    tmp.rename(t)
    with zipfile.ZipFile(t) as b:
        bad = [n for n in b.namelist() if n.endswith(("meta.npy", "files.npy", "test_name.npy"))
               and (b"/home/" in b.read(n).replace(b"\0", b""))]
    return str(t.relative_to(OUT / "data")), hashlib.sha256(t.read_bytes()).hexdigest(), bad


def features():
    """854 Java and 231 Python bugs; the pilot trace of Cli-12 in features_full is left out (the bug belongs to V2-fresh)."""
    return sorted(p for k in ("features_full", "features_fresh", "features_v3new", "features_bugsinpy") for p in (R / "work/method" / k).glob("[bd]*/*/v*.npz")
                  if p.parent.parent.name in ("defects4j", "bugsinpy")
                  and not (k == "features_full" and p.parent.name == "Cli"))


def data():
    P = features()
    with ProcessPoolExecutor(5) as ex:
        X = list(ex.map(clean, P, chunksize=4))
    print(len(X), "files; private paths left:", [x[0] for x in X if x[2]] or "none")
    with zipfile.ZipFile(OUT / "lfp-data.zip", "w", zipfile.ZIP_STORED) as z:
        for n, _, _ in X:
            z.write(OUT / "data" / n, n)
        z.writestr(f"{TOP}/SHA256SUMS-data", "".join(f"{h}  {n.split('/', 1)[1]}\n" for n, h, _ in X))
        z.write(HERE / "LICENSE-DATA", f"{TOP}/LICENSE-DATA")
    print(round((OUT / "lfp-data.zip").stat().st_size / 1e9, 2), "GB")


def check_trace(p):
    """decompressed traces hold point ids only; look for text such as local paths anyway"""
    import zstandard
    tail, bad = b"", False
    with open(p, "rb") as fh, zstandard.ZstdDecompressor().stream_reader(fh, read_across_frames=True) as z:
        while ch := z.read(1 << 24):
            bad |= PRIVATE.search(tail + ch) is not None
            tail = ch[-64:]
    return bad, hashlib.sha256(p.read_bytes()).hexdigest()


def traces():
    T = []
    for p in features():
        m = json.loads(str(np.load(p)["meta"]))
        T.append((R / m["dataset"] / "traces.bin.zst", f"{trace_dir(m)}/traces.bin.zst"))
    with ProcessPoolExecutor(6) as ex:
        C = list(ex.map(check_trace, [t[0] for t in T], chunksize=4))
    print(len(T), "traces; private strings in:", [t[1] for t, c in zip(T, C) if c[0]] or "none")
    with zipfile.ZipFile(OUT / "lfp-traces.zip", "w", zipfile.ZIP_STORED) as z:
        for src, dst in T:
            z.write(src, f"{TOP}/{dst}")
        z.writestr(f"{TOP}/SHA256SUMS-traces", "".join(f"{c[1]}  {t[1]}\n" for t, c in zip(T, C)))
        z.write(HERE / "LICENSE-DATA", f"{TOP}/LICENSE-DATA")
    print(round((OUT / "lfp-traces.zip").stat().st_size / 1e9, 2), "GB")


{"code": code, "data": data, "traces": traces}[sys.argv[1]]()
