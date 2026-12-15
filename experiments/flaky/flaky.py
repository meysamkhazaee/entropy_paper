"""Pilot: root-cause localization of implementation-dependent (ID) flaky tests from ordered traces.

For each flaky test (IDoFT, category ID, accepted fix PR), the test is run under NonDex with seeds 1..N,
each run traced by the EFL Java agent (one JVM per run, FlakyRunner). Passing and failing runs of the
SAME test are then compared. Ground truth = lines touched by the fix PR in src/main (pure insertions:
the old lines right before and after the insertion point), mapped to agent points.

Localization methods (line level, tie-averaged rank of the best ground-truth line):
  sffl        Ochiai over runs (failing runs = failing; coverage-based, Gruber et al. 2023 style)
  diverge     first divergence: for each failing run, the passing run with the longest common prefix;
              the last common event and the first differing events get the highest score (RootFinder-like)
  ngram       EFL-style: n-gram (n=3, add-k) model of passing runs; per-point mean surprisal in failing
              runs minus that in passing runs
  tlm         same with the small transformer of experiments/method/tlm.py

usage: flaky.py run   --project commons-lang --seeds 40 --jobs 8      (collect traces)
       flaky.py eval  --project commons-lang                           (localize + summarize)
"""
from __future__ import annotations

import argparse
import csv
import gzip
import json
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

R = Path(__file__).resolve().parents[2]
W = R / "work" / "flaky"
JAVA = "/usr/lib/jvm/java-11-openjdk-amd64/bin/java"
AGENT = W / "agent" / "defects4j-efl-agent.jar"
LAUNCHER = W / "m2/org/junit/platform/junit-platform-launcher/1.5.1/junit-platform-launcher-1.5.1.jar"
NDX = W / "m2/edu/illinois"
PROJECTS = json.loads((Path(__file__).resolve().parent / "projects.json").read_text())
SKIP = "-Drat.skip -Danimal.sniffer.skip -Djacoco.skip -Dcheckstyle.skip -Dspotbugs.skip -Dpmd.skip -Denforcer.skip " \
       "-Dlicense.skip -Dmaven.javadoc.skip -Dspotless.check.skip -Dspotless.apply.skip -Dformatter.skip -Dimpsort.skip " \
       "-Dsortpom.skip -Drevapi.skip -Djapicmp.skip -Dmaven.source.skip -Dgpg.skip -Dbnd.skip -Dmoditect.skip " \
       "-Dcobertura.skip -Dfindbugs.skip -Dbasepom.check.skip-all -Dmaven.gitcommitid.skip -Dlicense.skipCheckLicense".split()


def repo(project):
    return W / "repos" / PROJECTS[project].get("dir", project)


def mod(project):
    return repo(project) / PROJECTS[project].get("module", ".")


CFG = dict(cat=lambda c: c == "ID", load=None, res="results", sur="surprisal")  # od.py switches these to OD


def tests_of(project: str):
    P = PROJECTS[project]
    rows = [x for x in csv.DictReader(open(W / "data" / "idoft_pr-data.csv"))
            if x["Status"] in CFG.get("status", ("Accepted",)) and CFG["cat"](x["Category"])
            and x["Project URL"].rstrip("/").split("/")[-1] == P.get("name", project)
            and x["SHA Detected"].startswith(P["sha"])
            and x["Module Path"].strip().strip("/") in (P.get("module", "."), "")]
    out, seen = [], set()
    for x in rows:
        name = x["Fully-Qualified Test Name (packageName.ClassName.methodName)"]
        cls, meth = name.rsplit(".", 1)
        pr = x["PR Link"].rstrip("/").split("/")[-1]
        if not meth or (cls, meth) in seen or pr in P.get("skip_prs", []):
            continue
        seen.add((cls, meth))
        out.append(dict(test=f"{cls}#{meth}", pr=pr, url=x["PR Link"].rstrip("/")))
    return out


def classpath(project):
    O = W / "out" / project
    M = mod(project)
    return ":".join([str(O / "runner"), str(M / "target/test-classes"), str(M / "target/classes"),
                     (M / "cp.txt").read_text().strip(), (O / "extra_cp.txt").read_text().strip()]).replace("::", ":")


def java_cmd(project: str, test: str, seed: int, outdir: Path, window=None, runner=None) -> list[str]:
    O = W / "out" / project
    runner = runner or (O / "runner_class.txt").read_text().strip()
    cp = classpath(project)
    nd = outdir / "nd"
    start, end = window if window else (0, 9223372036854775807)
    (outdir / "agent.properties").write_text(f"mapping={O / 'mapping.tsv'}\noutput_dir={outdir}\nevent_cap=0\nbyte_limit=0\n")
    patch = ":".join([str(NDX0 / "nondex-instr.jar"), str(NDX / "nondex-common/2.1.7/nondex-common-2.1.7.jar"),
                      str(NDX / "nondex-annotations/2.1.7/nondex-annotations-2.1.7.jar")])
    agent = [JAVA, "--add-exports=java.base/jdk.internal.org.objectweb.asm=ALL-UNNAMED",
             "--add-opens", "java.base/java.lang.reflect=ALL-UNNAMED", "--add-opens", "java.base/java.lang=ALL-UNNAMED",
             "--add-opens", "java.base/java.util=ALL-UNNAMED", "-Xmx768m", "-Djava.awt.headless=true"]
    tail = [f"-javaagent:{AGENT}={outdir / 'agent.properties'}", "-cp", cp, runner, test]
    if seed == 0:  # the ordinary run, without NonDex shuffling
        return [*agent, *tail]
    return [*agent,
            "--add-exports", "java.base/edu.illinois.nondex.common=ALL-UNNAMED",
            "--add-exports", "java.base/edu.illinois.nondex.shuffling=ALL-UNNAMED",
            "--patch-module", f"java.base={patch}",
            f"-DnondexDir={nd}", f"-DnondexJarDir={NDX0}", f"-DnondexEnd={end}", f"-DnondexStart={start}",
            "-DnondexMode=FULL", "-DnondexLogging=SEVERE", "-DnondexPrintstack=false", f"-DnondexExecid=s{seed}",
            f"-DnondexSeed={seed}", *tail]


NDX0 = W / "repos" / "commons-lang" / ".nondex"  # NonDex-instrumented java.base of the Java 11 used here


def mvn(project, args, jdk):
    env = dict(os.environ, JAVA_HOME=f"/usr/lib/jvm/java-{jdk}-openjdk-amd64",
               PATH=f"/usr/lib/jvm/java-{jdk}-openjdk-amd64/bin:" + os.environ["PATH"],
               MAVEN_OPTS="-Xmx2g")
    P = PROJECTS[project]
    pl = ["-pl", P["module"], "-am"] if P.get("module", ".") != "." else []
    cmd = [str(W / "tools/apache-maven-3.9.9/bin/mvn"), "-B", "-q", f"-Dmaven.repo.local={W / 'm2'}", *SKIP,
           *P.get("mvn_args", []), *pl, *args]
    return subprocess.run(cmd, cwd=repo(project), env=env, capture_output=True, text=True)


def cmd_setup(a):
    """clone + build + classpath + runner + instrumentation map + fix diffs for one project."""
    P = PROJECTS[a.project]
    R_ = repo(a.project)
    O = W / "out" / a.project
    O.mkdir(parents=True, exist_ok=True)
    if not R_.exists():
        src = W / "repos" / (P.get("name", a.project) + ".git")
        if not src.exists():
            subprocess.run(["git", "clone", "-q", "--bare", "--filter=blob:none", P["url"], str(src)], check=True)
        wt = ["git", "--git-dir", str(src), "worktree", "add", "-f", "--detach", str(R_), P["sha"]]
        if subprocess.run(wt, capture_output=True).returncode:  # commit not on a branch: fetch it by full id
            full = next(x["SHA Detected"] for x in csv.DictReader(open(W / "data" / "idoft_pr-data.csv"))
                        if x["SHA Detected"].startswith(P["sha"]))
            subprocess.run(["git", "--git-dir", str(src), "fetch", "-q", "origin", full], check=True, capture_output=True)
            subprocess.run(wt, check=True, capture_output=True)
    M = mod(a.project)
    if not (M / "cp.txt").exists():
        for jdk in P.get("jdks", [8, 11, 17]):
            r = mvn(a.project, ["-DskipTests", "test-compile", "dependency:build-classpath",
                                "-Dmdep.outputFile=cp.txt", "-Dmdep.includeScope=test"], jdk)
            if r.returncode == 0 and (M / "cp.txt").exists():
                print(f"built with java {jdk}", flush=True)
                break
            print(f"java {jdk} build failed:\n" + (r.stdout + r.stderr)[-1500:], flush=True)
        else:
            raise SystemExit("build failed")
    cp = (M / "cp.txt").read_text()
    jars = cp.split(":")
    extra = []
    j5 = [j for j in jars if "junit-jupiter-engine" in j or "junit-vintage-engine" in j]
    if j5 and P.get("junit", "auto") != "4":
        runner = "FlakyRunner"
        pe = [j for j in jars if "junit-platform-engine-" in j]
        ver = re.search(r"junit-platform-engine-([0-9.]+(?:-M\d+|-RC\d+)?)\.jar", pe[0]).group(1)
        if not any("junit-platform-launcher" in j for j in jars):
            mvn(a.project, ["dependency:get", f"-Dartifact=org.junit.platform:junit-platform-launcher:{ver}"], 11)
            extra.append(str(W / f"m2/org/junit/platform/junit-platform-launcher/{ver}/junit-platform-launcher-{ver}.jar"))
    else:
        runner = "FlakyRunner4"
    (O / "extra_cp.txt").write_text(":".join(extra))
    (O / "runner_class.txt").write_text(runner)
    (O / "runner").mkdir(exist_ok=True)
    # the runner needs only the test framework (a full test classpath can carry annotation processors)
    jcp = ":".join([j for j in jars if re.search(r"junit|platform|opentest4j|apiguardian|hamcrest", j.rsplit("/", 1)[-1])] + extra)
    both = [runner] + (["FlakyRunner4"] if runner == "FlakyRunner" and any(re.search(r"/junit-4[^/]*\.jar$", j) for j in jars) else [])
    for rn in both:
        r = subprocess.run(["/usr/lib/jvm/java-11-openjdk-amd64/bin/javac", "-nowarn", "-proc:none", "-d", str(O / "runner"),
                            "-cp", jcp, str(R / "experiments" / "flaky" / f"{rn}.java")], capture_output=True, text=True)
        if r.returncode:
            raise SystemExit("runner compile failed: " + r.stdout[-2000:] + r.stderr[-2000:])
    (O / "bins.txt").write_text(f"{M / 'target/classes'}\n{M / 'target/test-classes'}\n")
    pre = "" if P.get("module", ".") == "." else P["module"].strip("/") + "/"
    (O / "sources.txt").write_text(f"{M / 'src/main/java'}\t{pre}src/main/java\n"
                                   f"{M / 'src/test/java'}\t{pre}src/test/java\n")
    subprocess.run([JAVA, "--add-exports=java.base/jdk.internal.org.objectweb.asm=ALL-UNNAMED", "-cp", str(AGENT),
                    "org.efl.defects4j.tools.ClassScanner", str(O / "bins.txt"), "-", str(O / "sources.txt"),
                    str(O / "mapping.tsv"), str(O / "source_map.tsv")], check=True, capture_output=True)
    n = sum(1 for _ in open(O / "source_map.tsv")) - 1
    (O / "width.txt").write_text("2" if n < 65536 else "4")
    (O / ".nondex").mkdir(exist_ok=True)
    tests = tests_of(a.project)
    for t in tests:
        f = W / "data" / "prs" / f"{P.get('name', a.project)}_pull_{t['pr']}.diff"
        if not f.exists():
            r = subprocess.run(["curl", "-sSL", "-f", t["url"] + ".diff"], capture_output=True)
            if r.returncode == 0:
                f.write_bytes(r.stdout)
    print(f"{a.project}: runner={runner} points={n} tests={len(tests)} prs={len({t['pr'] for t in tests})}")


def read_trace(d: Path) -> np.ndarray:
    idx = (d / "index.tsv").read_text().split("\n")[0].split("\t")
    off, ln = int(idx[1]), int(idx[2])
    with open(d / "trace.bin.gz", "rb") as f:
        f.seek(off)
        raw = gzip.decompress(f.read(ln))
    return np.frombuffer(raw, dtype="<u2" if WIDTH[0] == 2 else "<u4").astype(np.int64)


WIDTH = [2]  # the agent writes u16 ids when there are < 65536 points; set per project from width.txt


FULL_SEEDS = 10  # seeds 1..FULL_SEEDS shuffle every call; larger seeds shuffle one random window of calls


def _exec(project, test, seed, d, window=None):
    O = W / "out" / project
    runners = [(O / "runner_class.txt").read_text().strip()]
    runners += [r for r in ("FlakyRunner", "FlakyRunner4") if r not in runners and (O / "runner" / f"{r}.class").exists()]
    for rn in runners:
        try:
            p = subprocess.run(java_cmd(project, test, seed, d, window, rn), cwd=mod(project), capture_output=True,
                               text=True, timeout=300)
        except subprocess.TimeoutExpired:
            return "RESULT\tU\ttimeout", ""
        res = [l for l in p.stdout.splitlines() if l.startswith("RESULT")]
        r = res[0] if res else f"RESULT\tU\trc={p.returncode}"
        if "No tests found" in r or "not_found" in r:
            r = "RESULT\tU\tnot_found"
            continue
        return r, p.stderr
    return r, ""


def _count(project, test, base):
    """number of NonDex-shuffled invocations in a full run of this test (probe)."""
    d = base / "probe"
    f = d / "nd" / "s1" / "invocations"
    if not f.exists():
        d.mkdir(parents=True, exist_ok=True)
        _exec(project, test, 1, d)
    try:
        return max(int(l.split(":")[1]) for l in f.read_text().splitlines() if l.startswith("COUNT"))
    except (FileNotFoundError, ValueError):
        return 0


def run_one(project, test, seed):
    safe = re.sub(r"[^A-Za-z0-9_.#-]", "_", test).replace("#", "__")
    base = W / "out" / project / "runs" / safe
    d = base / f"s{seed}"
    if (d / "result.txt").exists():
        return
    window = None
    if seed > FULL_SEEDS:
        n = _count(project, test, base)
        if n == 0:
            return
        rng = np.random.default_rng(seed)
        w = int(2 ** rng.integers(0, max(1, int(np.log2(n)) + 1))) - 1
        st = int(rng.integers(0, n))
        window = (st, st + w)
    d.mkdir(parents=True, exist_ok=True)
    r, err = _exec(project, test, seed, d, window)
    (d / "result.txt").write_text(r + ("" if window is None else f"\twindow={window[0]}-{window[1]}"))
    if r.startswith("RESULT\tU"):
        (d / "stderr.txt").write_text(err[-5000:])


def cmd_run(a):
    tests = tests_of(a.project)
    jobs = [(a.project, t["test"], s) for t in tests for s in range(0, a.seeds + 1)]
    print(f"{len(tests)} tests x {a.seeds} seeds = {len(jobs)} runs", flush=True)
    with ThreadPoolExecutor(a.jobs) as ex:  # probes first (one per test), so that windowed runs never race on them
        list(ex.map(lambda t: _count(a.project, t["test"], W / "out" / a.project / "runs" /
                                     re.sub(r"[^A-Za-z0-9_.#-]", "_", t["test"]).replace("#", "__")), tests))
    with ThreadPoolExecutor(a.jobs) as ex:
        for i, _ in enumerate(ex.map(lambda j: run_one(*j), jobs)):
            if (i + 1) % 100 == 0:
                print(f"{i + 1}/{len(jobs)}", flush=True)


# ------------------------------------------------------------------ ground truth and points

def points(project):
    """point id -> (file, line); and (file, line) -> line id."""
    rows = [l.split("\t") for l in (W / "out" / project / "source_map.tsv").read_text().splitlines()[1:] if l]
    n = max(int(r[0]) for r in rows)
    pf = [""] * (n + 1)
    pl = np.zeros(n + 1, np.int64)
    for r in rows:
        pf[int(r[0])], pl[int(r[0])] = r[1], int(r[2])
    fn = [""] * (n + 1)
    for r in rows:
        fn[int(r[0])] = r[4]
    keys, meths, files = {}, {}, {}
    pt_line = np.zeros(n + 1, np.int64)
    line_meth, line_file = [0], [0]
    for i in range(1, n + 1):
        k = (pf[i], pl[i])
        if k not in keys:
            keys[k] = len(keys) + 1
            line_meth.append(meths.setdefault(fn[i], len(meths) + 1))
            line_file.append(files.setdefault(pf[i], len(files) + 1))
        pt_line[i] = keys[k]
    LINE_FILE[0] = np.asarray(line_file, np.int64)
    NFILES[0] = len(files) + 1
    return pt_line, keys, np.asarray(line_meth, np.int64), len(meths) + 1


LINE_FILE, NFILES = [None], [0]


def fault_lines(project, pr, keys):
    diff = (W / "data" / "prs" / f"{PROJECTS[project].get('name', project)}_pull_{pr}.diff").read_text().splitlines()
    gt, f, old = set(), None, 0
    in_main = any(l.startswith("diff --git") and "src/main/" in l for l in diff) and not CFG.get("gt_all", False)
    pending_insert = False
    for l in diff:
        if l.startswith("diff --git"):
            f = l.split(" b/")[-1]
            continue
        if l.startswith("@@"):
            old = int(re.match(r"@@ -(\d+)", l).group(1))
            prev = None
            continue
        if f is None or not f.endswith(".java") or (in_main and "src/main/" not in f) or l.startswith(("---", "+++")):
            continue
        if l.startswith("-"):
            gt.add((f, old)); old += 1; pending_insert = False
        elif l.startswith("+"):
            if prev is not None:
                gt.add((f, prev))
            pending_insert = True
        else:
            if pending_insert:
                gt.add((f, old)); pending_insert = False
            prev = old
            old += 1
    return sorted({keys[k] for k in gt if k in keys})


# ------------------------------------------------------------------ localization

def rank_of(score: np.ndarray, cand: np.ndarray, gt: list[int]) -> float:
    idx = np.flatnonzero(cand)
    gt = [g for g in gt if cand[g]]
    if not gt:
        return np.nan
    neg = -np.sort(score[idx])[::-1]
    fs = score[gt]
    lo = np.searchsorted(neg, -fs, "left")
    hi = np.searchsorted(neg, -fs, "right")
    return float((lo + (hi - lo + 1) / 2).min())


def to_lines(pt_score, pt_line, L, agg=np.maximum, init=-np.inf):
    s = np.full(L, init)
    agg.at(s, pt_line[1:len(pt_score)], pt_score[1:])
    return s


def sffl(fails, passes, pt_line, L):
    def cov(t):
        c = np.zeros(L, bool); c[pt_line[np.unique(t)]] = True; return c
    F = np.array([cov(t) for t in fails]); P = np.array([cov(t) for t in passes]) if passes else np.zeros((0, L), bool)
    ef, ep = F.sum(0), P.sum(0)
    with np.errstate(divide="ignore", invalid="ignore"):
        s = np.nan_to_num(ef / np.sqrt(len(fails) * (ef + ep)))
    return s


def diverge(fails, passes, pt_line, L):
    s = np.zeros(L)
    for f in fails:
        best, bk = -1, None
        for p in passes:
            m = min(len(f), len(p))
            neq = np.flatnonzero(f[:m] != p[:m])
            k = int(neq[0]) if neq.size else m
            if k > best:
                best, bk = k, p
        if bk is None:
            continue
        cands = []
        if best > 0:
            cands.append(f[best - 1])
        if best < len(f):
            cands.append(f[best])
        if best < len(bk):
            cands.append(bk[best])
        for c in cands:
            s[pt_line[c]] += 1.0
    return s


def ngram_surprisal(fails, passes, n=3, k=0.1):
    from collections import Counter
    ctx, full = Counter(), Counter()
    vocab = set()
    for p in passes:
        q = np.concatenate([np.zeros(n - 1, np.int64), p])
        vocab.update(p.tolist())
        for i in range(n - 1, len(q)):
            c = tuple(q[i - n + 1:i]); full[c + (q[i],)] += 1; ctx[c] += 1
    V = len(vocab) + 1

    def surpr(t):
        q = np.concatenate([np.zeros(n - 1, np.int64), t])
        return np.array([-np.log((full[tuple(q[i - n + 1:i + 1])] + k) / (ctx[tuple(q[i - n + 1:i])] + k * V))
                         for i in range(n - 1, len(q))])
    return surpr


def tlm_surprisal(passes, npts, steps=300):
    sys.path.insert(0, str(R / "experiments" / "method"))
    import tlm
    import torch
    torch.set_num_threads(4)
    # local vocabulary: the points this test's runs execute (+ unknown, BOS)
    seen = np.unique(np.concatenate(passes))
    lut = np.full(npts + 2, len(seen), np.int64); lut[seen] = np.arange(len(seen))
    vocab, bos = len(seen) + 2, len(seen) + 1
    m = tlm.train([lut[t] for t in passes], np.ones(len(passes)), vocab, bos, steps, 1)
    rng = np.random.default_rng(0)

    def surpr(t):
        pos, v = tlm.surprisal(m, lut[t], vocab, bos, rng)
        out = np.zeros(len(t)); out[pos] = v  # traces here are far below MAX_SCORE_TOKENS: every event scored
        return out
    return surpr


def contrast(surpr, fails, passes, npts, pt_line, L):
    sf, cf, sp, cp = (np.zeros(npts + 2) for _ in range(4))
    for t in fails:
        v = surpr(t); np.add.at(sf, t, v); np.add.at(cf, t, 1)
    for t in passes:
        v = surpr(t); np.add.at(sp, t, v); np.add.at(cp, t, 1)
    with np.errstate(divide="ignore", invalid="ignore"):
        s = np.where(cf > 0, np.nan_to_num(sf / cf) - np.nan_to_num(sp / cp), -np.inf)
    return to_lines(s[:npts + 1], pt_line, L)


def sbfl(fails, passes, pt_line, L, formula):
    def cov(t):
        c = np.zeros(L, bool); c[pt_line[np.unique(t)]] = True; return c
    ef = np.sum([cov(t) for t in fails], 0).astype(float)
    ep = np.sum([cov(t) for t in passes], 0).astype(float)
    nf, np_ = len(fails), len(passes)
    with np.errstate(divide="ignore", invalid="ignore"):
        if formula == "dstar":
            s = ef ** 2 / ((ep + (nf - ef)))
            s = np.where(np.isinf(s), 1e9 + ef, s)
        elif formula == "tarantula":
            s = (ef / nf) / (ef / nf + ep / np_)
        else:
            s = ef / np.sqrt(nf * (ef + ep))
    return np.nan_to_num(s)


def count_spectrum(fails, passes, pt_line, L):
    """Welch-t |mean count in failing runs - in passing runs| per line (execution-frequency spectrum)."""
    def cnt(t):
        return np.bincount(pt_line[t], minlength=L).astype(float)
    F = np.array([cnt(t) for t in fails]); P = np.array([cnt(t) for t in passes])
    d = F.mean(0) - P.mean(0)
    se = np.sqrt(F.var(0, ddof=1 if len(F) > 1 else 0) / len(F) + P.var(0, ddof=1 if len(P) > 1 else 0) / len(P))
    with np.errstate(divide="ignore", invalid="ignore"):
        s = np.abs(d) / (se + 1e-3)
    return np.nan_to_num(s)


def failpoint(fails, passes, pt_line, L):
    """stack-trace proxy: the lines executed last in the failing runs (what a developer sees first)."""
    s = np.zeros(L)
    for t in fails:
        ln = pt_line[t[::-1]]
        _, first = np.unique(ln, return_index=True)
        u = ln[np.sort(first)]  # distinct lines, most recent first
        s[u] += 1.0 / (1.0 + np.arange(len(u)))
    return s / len(fails)


def run_surprisals(name, fails, passes, npts, cache):
    """per-event surprisal of every run under a model of the passing runs (leave-one-out for passing runs is
    not used: the model sees all passing runs, as at deployment); cached."""
    if name in cache:
        return cache[name]
    eos = npts + 1  # end-of-run token: a run that stops early (a failure) is surprising at its last event
    if "noeos" not in name:
        fails = [np.append(t, eos) for t in fails]
        passes = [np.append(t, eos) for t in passes]
    base = "ngram" if name.startswith("ngram") else "tlm"
    build = (lambda ps: ngram_surprisal(fails, ps)) if base == "ngram" else (lambda ps: tlm_surprisal(ps, npts))
    if "cv" in name and len(passes) >= 4:
        # 2-fold cross-fitting: a passing run is scored by the model trained on the other half;
        # failing runs by the mean of both models
        idx = np.arange(len(passes)); fold = idx % 2
        fs = [build([passes[i] for i in idx[fold != k]]) for k in (0, 1)]
        out = [(fs[0](t) + fs[1](t)) / 2 for t in fails] + [fs[fold[i]](passes[i]) for i in idx]
    else:
        f = build(passes)
        out = [f(t) for t in fails] + [f(t) for t in passes]
    cache[name] = out
    return out


def aggregate(sur, fails, passes, npts, pt_line, L, how):
    nF = len(fails)
    runs = fails + passes
    sf, cf, sp, cp = (np.zeros(npts + 2) for _ in range(4))
    for i, (t, v) in enumerate(zip(runs, sur)):
        if len(v) == len(t) + 1:  # EOS surprisal goes to the last executed event
            v = v[:-1].copy(); v[-1] += sur[i][-1]
        if how == "prev":  # blame the event that led to a surprising event (its predecessor) as well
            v = v + np.append(v[1:], 0.0)
        if i < nF:
            np.add.at(sf, t, v); np.add.at(cf, t, 1)
        else:
            np.add.at(sp, t, v); np.add.at(cp, t, 1)
    with np.errstate(divide="ignore", invalid="ignore"):
        if how == "failonly":
            s = np.where(cf > 0, sf / cf, -np.inf)
        else:
            s = np.where(cf > 0, np.nan_to_num(sf / cf) - np.nan_to_num(sp / cp), -np.inf)
    return to_lines(s[:npts + 1], pt_line, L)


def load_runs(project, test):
    safe = re.sub(r"[^A-Za-z0-9_.#-]", "_", test).replace("#", "__")
    base = W / "out" / project / "runs" / safe
    fails, passes = [], []
    for d in sorted(base.glob("s*"), key=lambda d: int(d.name[1:])):
        st = (d / "result.txt").read_text().split("\t")[1] if (d / "result.txt").exists() else "U"
        if st not in ("P", "F") or not (d / "index.tsv").exists():
            continue
        (fails if st == "F" else passes).append(read_trace(d))
    return safe, fails, passes


def cmd_eval(a):
    import pickle
    pt_line, keys, line_meth, M_ = points(a.project)
    line_file, F_ = LINE_FILE[0], NFILES[0]
    npts, L = len(pt_line) - 1, len(keys) + 1
    cdir = W / "out" / a.project / CFG["sur"]
    cdir.mkdir(exist_ok=True)
    rows = []
    for t in tests_of(a.project):
        safe, fails, passes = (CFG["load"] or load_runs)(a.project, t["test"])
        try:
            gt = fault_lines(a.project, t["pr"], keys)
        except FileNotFoundError:
            gt = []
        row = dict(project=a.project, test=t["test"], pr=t["pr"], n_fail=len(fails), n_pass=len(passes), n_gt=len(gt))
        if not fails or not passes or not gt:
            rows.append(row); continue
        cand = np.zeros(L, bool)
        for x in fails + passes:
            cand[pt_line[np.unique(x)]] = True
        cand[0] = False
        row["n_cand"] = int(cand.sum())
        row["gt_executed"] = bool(cand[gt].any())
        row["same_coverage"] = bool(all(set(np.unique(f)) == set(np.unique(passes[0])) for f in fails + passes))
        row["len"] = float(np.mean([len(x) for x in fails + passes]))
        cf = cdir / f"{safe}.pkl"
        cache = pickle.loads(cf.read_bytes()) if cf.exists() else {}
        sig = [len(x) for x in fails] + [-1] + [len(x) for x in passes]
        if cache.get("_sig") != sig:  # the runs changed since the cache was written (or an unsigned old cache)
            cache = {}
        cache["_sig"] = sig
        n0 = len(cache)
        scores = {"ochiai": sbfl(fails, passes, pt_line, L, "ochiai"),
                  "dstar": sbfl(fails, passes, pt_line, L, "dstar"),
                  "tarantula": sbfl(fails, passes, pt_line, L, "tarantula"),
                  "count": count_spectrum(fails, passes, pt_line, L),
                  "diverge": diverge(fails, passes, pt_line, L),
                  "failpoint": failpoint(CFG["fail_runs"]() if CFG.get("fail_runs") else fails, passes, pt_line, L)}
        models = ["ngram", "ngramcv", "ngramnoeos", "ngramcvnoeos"] + (["tlm", "tlmnoeos"] if a.tlm else [])
        for mname in models:
            sur = run_surprisals(mname, fails, passes, npts, cache)
            for how in ("diff", "prev", "failonly"):
                scores[mname if how == "diff" else f"{mname}_{how}"] = aggregate(sur, fails, passes, npts, pt_line, L, how)
        # reciprocal-rank fusion of the stack-trace proxy with each sequence-model score (k = 10)
        def _rr(x):
            from scipy.stats import rankdata
            o = np.full(L, np.inf)
            idx = np.flatnonzero(cand)
            o[idx] = rankdata(-np.nan_to_num(x[idx], neginf=-1e18), method="average")  # ties share their mean rank
            return 1.0 / (10.0 + o)
        fp = _rr(scores["failpoint"])
        for k_ in [k for k in list(scores) if k.startswith(("ngram", "tlm"))]:
            scores["rrf_" + k_] = fp + _rr(scores[k_])
        cn = _rr(scores["count"])
        scores["rrf_count"] = fp + cn
        for k_ in [k for k in list(scores) if k.startswith(("ngram", "tlm"))]:
            scores["rrf3_" + k_] = fp + cn + _rr(scores[k_])
        if len(cache) != n0:
            cf.write_bytes(pickle.dumps(cache))
        mcand = np.zeros(M_, bool); mcand[line_meth[np.flatnonzero(cand)]] = True; mcand[0] = False
        ccand = np.zeros(F_, bool); ccand[line_file[np.flatnonzero(cand)]] = True; ccand[0] = False
        mgt = sorted(set(line_meth[gt].tolist())); cgt = sorted(set(line_file[gt].tolist()))
        for k, sc in scores.items():
            row["l_" + k] = rank_of(sc, cand, gt)
            sc_c = np.where(cand, sc, -np.inf)
            ms = np.full(M_, -np.inf); np.maximum.at(ms, line_meth[1:], sc_c[1:])
            row["m_" + k] = rank_of(ms, mcand, mgt)
            cs = np.full(F_, -np.inf); np.maximum.at(cs, line_file[1:], sc_c[1:])
            row["c_" + k] = rank_of(cs, ccand, cgt)
        row["n_mcand"] = int(mcand.sum()); row["n_ccand"] = int(ccand.sum())
        rows.append(row)
        print({k: (round(v, 1) if isinstance(v, float) else v) for k, v in row.items() if not k.startswith(("l_", "c_"))}, flush=True)
    import pandas as pd
    df = pd.DataFrame(rows)
    out = R / "experiments" / "flaky" / CFG["res"] / a.project
    out.mkdir(parents=True, exist_ok=True)
    df.to_csv(out / "perbug.csv", index=False)
    print(summarize(df, a.project))


def summarize(df, title):
    ok = df.dropna(subset=["m_ochiai"]) if "m_ochiai" in df else df.iloc[:0]
    meths = [c[2:] for c in ok.columns if c.startswith("m_")]
    L_ = [f"# ID flaky root-cause localization: {title} ({len(ok)}/{len(df)} tests with pass+fail runs and ground truth, "
          f"{ok.groupby(['project', 'pr']).ngroups if len(ok) else 0} distinct fixes)\n"]
    for lvl, name in (("l_", "line"), ("m_", "method"), ("c_", "class/file")):
        L_ += [f"\n## {name} level (tie-averaged rank of the best ground-truth element; per test)\n",
               "| method | mean rank | Top-1 | Top-3 | Top-5 | Top-10 | per-fix mean rank |", "|---|---|---|---|---|---|---|"]
        for m in meths:
            v = ok[lvl + m]
            pf = ok.groupby(["project", "pr"])[lvl + m].mean().mean()
            L_.append(f"| {m} | {v.mean():.1f} | {(v <= 1).sum()} | {(v <= 3).sum()} | {(v <= 5).sum()} | {(v <= 10).sum()} | {pf:.1f} |")
    return "\n".join(L_) + "\n"


def cmd_report(a):
    import pandas as pd
    dfs = [pd.read_csv(f) for f in sorted((R / "experiments" / "flaky" / "results").glob("*/perbug.csv"))]
    df = pd.concat(dfs, ignore_index=True)
    txt = summarize(df, "all projects")
    (R / "experiments" / "flaky" / "results" / "summary_all.md").write_text(txt)
    print(txt)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["setup", "run", "eval", "report"])
    ap.add_argument("--project", default="commons-lang")
    ap.add_argument("--seeds", type=int, default=40)
    ap.add_argument("--jobs", type=int, default=8)
    ap.add_argument("--tlm", action="store_true")
    a = ap.parse_args()
    wf = W / "out" / a.project / "width.txt"
    if wf.exists():
        WIDTH[0] = int(wf.read_text())
    {"setup": cmd_setup, "run": cmd_run, "eval": cmd_eval, "report": cmd_report}[a.cmd](a)


if __name__ == "__main__":
    main()
