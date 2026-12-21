"""BugsInPy -> efl-dataset-v3, one bug at a time. Protocol: paper/preregistration_bugsinpy.md.

usage: pipeline.py run PROJECT-ID ... | pipeline.py all [WORKERS] | pipeline.py status
Steps per bug (each resumable): trees, environment (Docker, network), oracle run of the buggy and the fixed version and traced run of the buggy
version (Docker, no network), dataset (work/bugsinpy/results/PROJECT/vID/relevant). No fault localization or CC method is used here.
"""
from __future__ import annotations

import ast
import json
import os
import re
import shutil
import subprocess
import sys
import tokenize
import io
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
EP = HERE.parents[1]
W = EP / "work" / "bugsinpy"
SRC = W / "src" / "projects"
sys.path.insert(0, str(EP / "benchmarks_datasets" / "defects4j_instrumenter" / "defects4j_efl_instrumenter"))
import dataset_v3 as V3  # noqa: E402

PROJECTS = ["ansible", "black", "cookiecutter", "fastapi", "httpie", "luigi", "sanic", "scrapy", "thefuck", "tornado", "tqdm", "youtube-dl"]
TEST_ROOT = {"ansible": "test/units", "luigi": "test", "tornado": "tornado/test", "tqdm": "tqdm/tests", "youtube-dl": "test"}
TEST_FILE = re.compile(r"(^|/)(tests?_[^/]*|[^/]*_test)\.py$")
# tests that need the internet, as in the project's own offline test target
OFFLINE = {"youtube-dl": {f"test/test_{x}.py" for x in ("age_restriction", "download", "iqiyi_sdk_interpreter", "socks", "subtitles",
                                                         "write_annotations", "youtube_lists", "youtube_signature")}}
PRETEND = {"black": "19.10b0"}
OPT = {"sanic": "[test]"}
CPUS, MEM = "1.5", "3g"
TEST_TIMEOUT, TRACE_TIMEOUT, BUDGET, CAP = 60, 180, 3600, 20_000_000


def bugs():
    return [f"{p}-{i}" for p in PROJECTS for i in sorted(int(x.name) for x in (SRC / p / "bugs").iterdir() if x.name.isdigit())]


def info(p, i):
    t = (SRC / p / "bugs" / i / "bug.info").read_text(errors="replace")
    return {k: v for k, v in re.findall(r'(\w+)\s*=\s*"([^"]*)"', t)}


def sh(cmd, log=None, **k):
    with open(log, "ab") if log else open(os.devnull, "wb") as fh:
        return subprocess.run([str(c) for c in cmd], stdout=fh, stderr=subprocess.STDOUT, **k).returncode


def docker(ver, args, cmd, net, log, timeout, name):
    base = ["docker", "run", "--rm", "--name", name, "--cpus", CPUS, "--memory", MEM, "--memory-swap", MEM, "--pids-limit", "600", "--user",
            f"{os.getuid()}:{os.getgid()}", "-v", f"{W}/passwd:/etc/passwd:ro", "--cap-drop", "ALL", "--security-opt", "no-new-privileges", "-e", "HOME=/tmp", "-e", "TZ=America/Los_Angeles",
            "-e", "LANG=C.UTF-8", "-e", "PYTHONDONTWRITEBYTECODE=1", "-e", "PYTHONHASHSEED=0"] + ([] if net else ["--network", "none"])
    if not (W / "passwd").exists():
        (W / "passwd").write_text(f"root:x:0:0:root:/root:/bin/bash\ntester:x:{os.getuid()}:{os.getgid()}:tester:/tmp:/bin/bash\n")
    sh(["docker", "rm", "-f", name])                     # left over from an interrupted run
    try:
        return sh(base + args + [f"python:{ver}"] + cmd, log, timeout=timeout)
    except subprocess.TimeoutExpired:
        sh(["docker", "kill", name])
        return 124


# ------------------------------------------------------------------ trees and environment

def trees(p, i, d):
    if (d / "trees.ok").exists():
        return
    inf, git = info(p, i), ["git", "--git-dir", W / "repos" / f"{p}.git"]
    for n, c in (("buggy", inf["buggy_commit_id"]), ("fixed", inf["fixed_commit_id"])):
        shutil.rmtree(d / n, ignore_errors=True)
        (d / n).mkdir(parents=True)
        if sh(git + ["cat-file", "-e", c + "^{commit}"]):
            sh(git + ["fetch", "-q", "origin", c], d / "log.txt")
        a = subprocess.Popen([str(x) for x in git + ["archive", c]], stdout=subprocess.PIPE)
        if subprocess.run(["tar", "x", "-C", str(d / n)], stdin=a.stdout).returncode or a.wait():
            raise RuntimeError("commit not available")
    for f in filter(None, inf["test_file"].replace("\r", "").split(";")):      # the tests of the fix, as in bugsinpy-checkout
        if (d / "fixed" / f).is_file():
            (d / "buggy" / f).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(d / "fixed" / f, d / "buggy" / f)
    root = d / "fixed" / TEST_ROOT.get(p, "tests")                             # data files that the fix added for its tests
    for f in root.rglob("*") if root.is_dir() else ():
        g = d / "buggy" / f.relative_to(d / "fixed")
        if f.is_file() and not TEST_FILE.search(str(f.relative_to(d / "fixed"))) and not g.exists():
            g.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(f, g)
    if p == "black":
        for n in ("buggy", "fixed"):
            (d / n / "tests" / "__init__.py").touch()
    (d / "trees.ok").touch()


def text(b):
    return b.decode("utf-16") if b[:2] in (b"\xff\xfe", b"\xfe\xff") else b.decode("utf-8", "replace").lstrip("\ufeff")


def environment(p, i, d, ver):
    if (d / "env" / "ok").exists():
        return
    b = SRC / p / "bugs" / i
    req = []
    for l in text((b / "requirements.txt").read_bytes()).splitlines() if (b / "requirements.txt").exists() else []:
        l = re.sub(r"\s@\s*file://.*", "", l.strip())
        if l and l[0] not in "#-" and "://" not in l and re.split(r"[=<>~!\[ ]", l)[0].lower().replace("_", "-") not in (p, "pkg-resources", "youtube-dl"):
            req.append(l)
    s = text((b / "setup.sh").read_bytes()) if (b / "setup.sh").exists() else ""
    extra = [x for x in re.findall(r"pip3? install ([A-Za-z][\w.\-]*(?:==[\d.]+)?)", s)]
    extra = [re.sub(r"(python|pip3?)$", "", x) for x in extra]
    extra = [x for x in extra if x and x not in ("unittest", "utils", p)]
    (d / "req.txt").write_text("\n".join(req) + "\n")
    shutil.rmtree(d / "env", ignore_errors=True)
    (d / "env").mkdir()
    (W / "pipcache").mkdir(exist_ok=True)
    before = d / "tree_before.json"
    if not before.exists():
        before.write_text(json.dumps([str(f.relative_to(d / "buggy")) for f in (d / "buggy").rglob("*")]))
    docker(ver, ["-v", f"{d}/buggy:/src", "-v", f"{d}/env:/env", "-v", f"{d}/req.txt:/req.txt:ro", "-v", f"{HERE}:/efl:ro", "-v", f"{W}/pipcache:/pip",
                 "-e", "PIP_CACHE_DIR=/pip", "-e", f"EXTRA={' '.join(extra)}", "-e", f"PRETEND={PRETEND.get(p, '1.0.0')}", "-e", f"OPT={OPT.get(p, '')}",
                 "-e", f"V={ver}"], ["bash", "/efl/build_env.sh"], True, d / "env.log", 2400, f"bip-env-{p}-{i}")
    if not (d / "env" / "ok").exists():
        raise RuntimeError("environment could not be built")
    # files that the build put into the tree (egg-info, version files, compiled modules) are also needed by the fixed version
    old = set(json.loads(before.read_text()))
    for f in (d / "buggy").rglob("*"):
        r = f.relative_to(d / "buggy")
        if f.is_file() and str(r) not in old and r.parts[0] != "build" and not (d / "fixed" / r).exists():
            (d / "fixed" / r).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(f, d / "fixed" / r)


# ------------------------------------------------------------------ patch and points

def patch(p, i):
    """[(file, [(buggy line number, text)], [fixed text], position)] per maximal run of changed lines"""
    out, f, run, n = [], None, None, 0
    for l in text((SRC / p / "bugs" / i / "bug_patch.txt").read_bytes()).split("\n"):
        l = l.rstrip("\r")
        if l.startswith("diff --git"):
            f = run = None
        elif l.startswith("--- "):
            f, run = (l[6:] if l[4:6] == "a/" else None), None
        elif l.startswith("+++ "):
            f = f or (l[6:] if l[4:6] == "b/" else None)
        elif (m := re.match(r"@@ -(\d+)(?:,(\d+))? \+", l)):
            n, run = int(m[1]) + (m[2] == "0"), None
        elif f and l[:1] in "+-" and l:
            if run is None:
                run = [f, [], [], n]
                out.append(run)
            if l[0] == "-":
                run[1].append((n, l[1:]))
                n += 1
            else:
                run[2].append(l[1:])
        elif f and not l.startswith("\\"):
            run = None
            if l[:1] == " " or l == "":
                n += 1
    return out


def is_test(f):
    return bool(TEST_FILE.search(f)) or any(x in ("test", "tests", "testing") for x in f.split("/")[:-1])


def code_lines(src):
    """lines that carry something else than comments, docstrings and imports"""
    r = set()
    try:
        for t in tokenize.generate_tokens(io.StringIO(src).readline):
            if t.type not in (tokenize.COMMENT, tokenize.NL, tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT, tokenize.ENDMARKER):
                r.update(range(t.start[0], t.end[0] + 1))
    except (tokenize.TokenError, IndentationError):
        r = {n for n, l in enumerate(src.split("\n"), 1) if l.strip() and not l.strip().startswith("#")}
    try:
        for s in ast.walk(ast.parse(src)):
            if isinstance(s, (ast.Import, ast.ImportFrom)) or isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant) and isinstance(s.value.value, str):
                r -= set(range(s.lineno, s.end_lineno + 1))
    except SyntaxError:
        pass
    return r


def map_line(info_, lines, n):
    """rules of the Defects4J instrumenter: exact, statement, method_entry, block_entry, unmapped"""
    pts, table = {int(k) for k in info_["points"]}, {int(k): v for k, v in info_["table"].items()}
    if n in pts:
        return "exact", n
    if re.match(r"\s*(else|finally|try)\s*:\s*(#.*)?$", lines[n - 1]):
        k = n + 1
        while k <= len(lines) and (not lines[k - 1].strip() or lines[k - 1].strip().startswith("#")):
            k += 1
        return ("block_entry", table[k]) if k in table else ("unmapped", None)
    heads = [h for h in info_["functions"] if h[0] <= n <= h[1]]
    if heads:
        h = max(heads)
        return ("method_entry", h[2]) if h[2] else ("unmapped", None)
    return ("statement", table[n]) if n in table else ("unmapped", None)


def build_fault(d, runs, scan, ids):
    loc = []
    for f, buggy, fixed, pos in runs:
        if not f.endswith(".py") or is_test(f):
            continue
        if not buggy:
            if any(x.strip() and not re.match(r"\s*(#|import |from \S+ import )", x) for x in fixed):
                loc.append(dict(file=f, kind="omission", buggy_lines=None, insertion_line=pos, fixed_lines=None, lines=[], points=[],
                                status="unavailable", reason="unlabelled_insertion"))
            continue
        src = (d / "buggy" / f).read_text(encoding="utf-8", errors="replace") if (d / "buggy" / f).is_file() else ""
        lines, code = src.split("\n"), code_lines(src)
        L = dict(file=f, kind="replacement" if fixed else "deletion", buggy_lines=[buggy[0][0], buggy[-1][0]], fixed_lines=None, lines=[])
        if any(n > len(lines) or lines[n - 1].rstrip() != t.rstrip() for n, t in buggy) or "error" in scan.get(f, {"error": 1}):
            L.update(points=[], status="unavailable", reason="line_mismatch")
            loc.append(L)
            continue
        for n, _ in buggy:
            if n not in code:
                L["lines"].append(dict(line=n, rule="unmapped", reason="no_code", points=[]))
                continue
            rule, pt = map_line(scan[f], lines, n)
            e = dict(line=n, rule=rule, points=[ids[f, pt]] if pt else [])
            L["lines"].append(e if pt else dict(e, reason="import_time_code"))
        L["points"] = sorted({x for e in L["lines"] for x in e["points"]})
        has = any(e.get("reason") != "no_code" for e in L["lines"])
        L["status"] = "mapped" if L["points"] else "unmapped" if has else "no_code"
        if L["status"] == "unmapped":
            L["reason"] = "import_time_code"
        loc.append(L)
    for k, l in enumerate(loc):
        l["index"] = k
    rel = [l for l in loc if l["status"] != "no_code"]
    ok = [l for l in rel if l["status"] == "mapped"]
    kinds = sorted({l["kind"] for l in rel})
    why = ";".join(sorted({l["reason"] for l in rel if l not in ok}))
    return dict(status="unavailable" if not ok else "partial" if len(ok) < len(rel) else "ok", reason=why if len(ok) < len(rel) else "" if ok else "no_fault_location",
                fault_kind=kinds[0] if len(kinds) == 1 else "mixed" if kinds else "none", label_source="patch",
                fault_point_ids=sorted({x for l in ok for x in l["points"]}), label_mismatches=[], locations=loc)


# ------------------------------------------------------------------ test runs

def readlog(f):
    r = []
    for l in open(f, errors="replace"):
        try:
            r.append(json.loads(l))
        except ValueError:
            pass
    return r


def phase(d, p, i, ver, name, tree, files, trace):
    out = d / "runs" / name
    if (out / "ok").exists():
        return out
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    cfg = dict(files=files, out="/runs/" + name, trace=trace, map="/runs/map.json", test_timeout=TRACE_TIMEOUT if trace else TEST_TIMEOUT, budget=BUDGET)
    (d / "runs" / f"{name}.json").write_text(json.dumps(cfg))
    rc = docker(ver, ["-v", f"{d}/{tree}:/src", "-v", f"{d}/env:/env:ro", "-v", f"{d}/runs:/runs", "-v", f"{HERE}:/efl:ro", "-w", "/src", "-e", f"EFL_CAP={CAP}",
                      "-e", "PATH=/env/bin:/usr/local/bin:/usr/bin:/bin"], ["python", "/efl/run_tests.py", f"/runs/{name}.json"], False, d / "log.txt",
                BUDGET + 600, f"bip-{name}-{p}-{i}")
    if rc:
        raise RuntimeError(f"phase {name}: container exit {rc}")
    (out / "ok").touch()
    return out


def results(out):
    """{test: record}, order of the tests, {file: loaded modules}"""
    T, order, mods = {}, [], {}
    for k in sorted(out.glob("*.log")):
        f = k.with_suffix(".file").read_text()
        for r in readlog(k):
            if "modules" in r:
                mods.setdefault(f, set()).update(r["modules"])
            if "end" in r:
                if r["end"] not in T:
                    order.append(r["end"])
                T[r["end"]] = dict(r, file=f, raw=str(k.with_suffix(".raw")))
    return T, order, mods


def pyname(node, seen):
    """tests/test_x.py::TestA::test_b[param] -> tests.test_x::TestA.test_b[k]: the module plays the part of the Java test class"""
    f, _, rest = node.partition("::")
    m = re.match(r"([^\[]*)(\[.*)?$", rest, re.S)
    base = f[:-3].replace("/", ".") + "::" + ".".join(x for x in m[1].split("::") if x != "()")
    k = seen[base] = seen.get(base, -1) + 1
    return re.sub(r"\s+", " ", f"{base}[{k}]" if m[2] or k else base)


def one(key):
    p, i = key.rsplit("-", 1)
    dst = W / "results" / p / f"v{i}" / "relevant"
    if (dst / "manifest.json").exists():
        return "done"
    d = W / "bugs" / p / i
    d.mkdir(parents=True, exist_ok=True)
    if (d / "failed.txt").exists():
        return "failed: " + (d / "failed.txt").read_text()
    if not (W / "repos" / f"{p}.ok").exists():
        return "waiting for the repository"
    inf = info(p, i)
    ver = ".".join(inf["python_version"].split(".")[:2])
    trees(p, i, d)
    runs = patch(p, i)
    modified = sorted({f for f, *_ in runs if f.endswith(".py") and not is_test(f)})
    if not modified:
        raise RuntimeError("no Python source file in the patch")
    environment(p, i, d, ver)
    root = TEST_ROOT.get(p, "tests")
    trig = [f for f in inf["test_file"].replace("\r", "").split(";") if TEST_FILE.search(f)] or \
        [f for f in inf["test_file"].replace("\r", "").split(";") if f.endswith(".py")]
    every = sorted(str(f.relative_to(d / "buggy")) for f in (d / "buggy" / root).rglob("*.py"))
    files = trig + [f for f in every if TEST_FILE.search(f) and f not in trig and f not in OFFLINE.get(p, ())]
    (d / "runs").mkdir(exist_ok=True)
    B, _, mods = results(phase(d, p, i, ver, "buggy", "buggy", files, False))
    rel = [f for f in files if f in trig or mods.get(f, set()) & set(modified)]        # test files that load a modified file
    X, _, _ = results(phase(d, p, i, ver, "fixed", "fixed", rel, False))
    if not any(r["status"] == "F" and X.get(t, {}).get("status") == "T" for t, r in B.items()):
        raise RuntimeError("no test fails on the buggy and passes on the fixed version")
    # points of all non-test source files
    srcs = sorted(str(f.relative_to(d / "buggy")) for f in (d / "buggy").rglob("*.py"))
    top = {m.split("/")[0] if p != "ansible" else "lib" for m in modified}
    srcs = [f for f in srcs if f in modified or not is_test(f) and f.split("/")[0] in top]
    (d / "runs" / "files.json").write_text(json.dumps(srcs))
    if docker(ver, ["-v", f"{d}/buggy:/src:ro", "-v", f"{d}/runs:/runs", "-v", f"{HERE}:/efl:ro"],
              ["python", "/efl/points.py", "/src", "/runs/files.json", "/runs/points.json"], False, d / "log.txt", 600, f"bip-pts-{p}-{i}"):
        raise RuntimeError("point scan failed")
    scan = json.loads((d / "runs" / "points.json").read_text())
    ids, smap = {}, []
    for f in srcs:
        for n, fn in sorted((int(a), b) for a, b in scan[f].get("points", {}).items()):
            ids[f, n] = len(smap) + 1
            c, _, m = fn.rpartition(".")
            mod = f[:-3].replace("/", ".") + ("." + c if c else "")
            smap.append([len(smap) + 1, f, n, 0, f"{mod}#{m}()", "line"])
    width = V3.id_width(len(smap))
    (d / "runs" / "map.json").write_text(json.dumps(dict(width=width, tables={
        f: {n: ids[f, t] for n, t in scan[f]["table"].items() if t} for f in srcs if scan[f].get("table")})))
    fault = build_fault(d, runs, scan, ids)
    # the traced run
    out = phase(d, p, i, ver, "traced", "buggy", rel, True)
    T, order, _ = results(out)
    trigger = set(re.findall(r"[\w/]+\.py(?:::\w+)+", (SRC / p / "bugs" / i / "run_test.sh").read_text(errors="replace")))
    for a in re.findall(r"unittest(?: -q)? ([\w.]+)", (SRC / p / "bugs" / i / "run_test.sh").read_text(errors="replace")):
        c = a.split(".")
        trigger.add("/".join(c[:-2]) + ".py::" + "::".join(c[-2:]))
    pts = [set(l["points"]) for l in fault["locations"]]
    rows, refs, seen, why = [], [], {}, {}
    for t in [t for t in B if B[t]["file"] in rel]:
        b, x, r = B[t]["status"], X.get(t, {}).get("status"), T.get(t)
        reason = ("skipped" if b == "S" else "no_verdict" if b == "U" else "fails_on_fixed_version" if b == "F" and x != "T" else "not_traced" if not r else
                  "trace_cap" if r.get("cut") else "trace_status_mismatch" if r["status"] != b or "off" not in r else "")
        ref, flags = None, ()
        if not reason:
            ref = V3.TraceRef(Path(r["raw"]), r["off"], r["size"], r["len"], r["sha"], width)
            z = b"".join(ref.blocks())
            ids_ = set(V3.array.array("H" if width == 2 else "I", z))
            flags = tuple(k for k, l in enumerate(pts) if l & ids_)
        else:
            why[reason] = why.get(reason, 0) + 1
        cc = -1 if fault["status"] == "unavailable" else int(b == "T" and bool(flags))
        rows.append(dict(test_id=f"T{len(rows) + 1}", name=pyname(t, seen), status=b, cc=cc if not reason or cc < 0 else 0, included=int(not reason), reason=reason,
                         oracle=f"{b}/{x}", official_trigger=int(t.replace("::()", "").split("[")[0] in trigger), locations=",".join(map(str, flags))))
        refs.append(ref)
    man = dict(status="ok", instrumenter=dict(name="bugsinpy", version="1"), toolchain=dict(python=ver), selection="relevant", granularity="python_statement_line",
               labels=dict(status=fault["status"]), completeness=dict(excluded=why, test_files=len(files), relevant_files=len(rel)),
               oracle=dict(rule="F = fails on the buggy and passes on the fixed version"),
               benchmark=dict(name="bugsinpy", version="11c5f1e", project=p, bug=i, subproject=""))
    if not any(r["included"] and r["status"] == "F" for r in rows):
        raise RuntimeError("no failing test left after tracing")
    dst.parent.mkdir(parents=True, exist_ok=True)
    m = V3.write_dataset(dst, manifest=man, tests=rows, refs=refs, source_map=smap, fault=fault,
                         verify=(lambda q: V3.Dataset(q)) if sum(r.length for r in refs if r) < 200_000_000 else None)
    (d / "counts.json").write_text(json.dumps(dict(m["counts"], label=fault["status"], reason=fault["reason"], excluded=why)))
    for n in ("env", "runs/traced"):                                    # rebuilt when needed
        shutil.rmtree(d / n, ignore_errors=True)
    return "ok " + (d / "counts.json").read_text()


def safe(key):
    if shutil.disk_usage(W).free < 40e9:
        return print(key, "not started: disk", flush=True)
    try:
        r = one(key)
    except Exception as e:  # noqa: BLE001 - every failure is recorded and reported
        p, i = key.rsplit("-", 1)
        r = f"failed: {type(e).__name__}: {e}"
        if isinstance(e, RuntimeError):
            (W / "bugs" / p / i / "failed.txt").write_text(str(e))
            shutil.rmtree(W / "bugs" / p / i / "env", ignore_errors=True)
    print(key, r, flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "run":
        for k_ in sys.argv[2:]:
            safe(k_)
    elif sys.argv[1] == "all":
        K = bugs()
        with ThreadPoolExecutor(int(sys.argv[2]) if len(sys.argv) > 2 else 6) as ex:
            list(ex.map(safe, sorted(K, key=lambda k: (int(k.rsplit("-", 1)[1]), k))))      # projects interleaved
        print("DONE", flush=True)
    else:
        K = bugs()
        ok = [k for k in K if (W / "results" / k.rsplit("-", 1)[0] / f"v{k.rsplit('-', 1)[1]}" / "relevant" / "manifest.json").exists()]
        bad = [k for k in K if (W / "bugs" / k.rsplit("-", 1)[0] / k.rsplit("-", 1)[1] / "failed.txt").exists()]
        print(len(K), "bugs;", len(ok), "datasets;", len(bad), "failed")
