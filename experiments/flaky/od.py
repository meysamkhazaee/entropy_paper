"""Root-cause localization of order-dependent (OD) flaky tests from ordered traces.

For each OD test of IDoFT (category OD / OD-Vic / OD-Brit, accepted fix PR) at a project snapshot set up by
flaky.py setup (same build, runner, instrumentation map):

  discover  run the test alone (3x, untraced) and after each candidate test (same class's methods, then test classes
            ordered by package distance from the test; one JVM per pair; untraced). A victim passes alone and fails
            after a polluter; a brittle test fails alone and passes after a state-setter. Candidates whose pair
            outcome differs from the alone outcome are "flippers".
  trace     traced runs (EFL agent, no NonDex): alone, [flipper, test] for up to MAXFLIP flippers, and
            [non-flipper, test] for up to MAXSAME non-flippers (nearest first). Failing runs = those where the test
            fails; passing runs = the rest. One traced segment covers the whole pair.
  eval      the localization of flaky.py (same scores, same ground-truth rule, same metrics).

usage: od.py discover|trace|eval --project fastjson [--jobs 8] [--tlm]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

import flaky as FL

W, R = FL.W, FL.R
MAXCAND, MAXFLIP, MAXSAME, GROUP = 3000, 10, 30, 25
ODCATS = {"OD", "OD-Vic", "OD-Brit"}
FL.CFG.update(status=("Accepted", "Opened"), cat=lambda c: bool(set(c.split(";")) & ODCATS) and "NDOD" not in c, res="results_od", sur="surprisal_od")
PJ = Path(__file__).resolve().parent / "projects_od.json"
if PJ.exists():
    FL.PROJECTS.update(json.loads(PJ.read_text()))


def safe(test):
    return re.sub(r"[^A-Za-z0-9_.#-]", "_", test).replace("#", "__")


def base(project, test):
    return W / "out" / project / "odruns" / safe(test)


def runners(project):
    O = W / "out" / project
    rs = [(O / "runner_class.txt").read_text().strip()]
    return rs + [r for r in ("FlakyRunner", "FlakyRunner4") if r not in rs and (O / "runner" / f"{r}.class").exists()]


def run(project, args, outdir=None, rn=None):
    """run tests in order in one JVM; traced iff outdir is given. returns (P/F/U, runner used)."""
    for r in ([rn] if rn else runners(project)):
        if outdir is not None:
            outdir.mkdir(parents=True, exist_ok=True)
            cmd = FL.java_cmd(project, "X", 0, outdir, None, r)[:-1] + list(args)
        else:
            cmd = [FL.JAVA, "--add-opens", "java.base/java.lang=ALL-UNNAMED", "--add-opens",
                   "java.base/java.util=ALL-UNNAMED", "--add-opens", "java.base/java.lang.reflect=ALL-UNNAMED",
                   "-Xmx768m", "-Djava.awt.headless=true", "-cp", FL.classpath(project), r, *args]
        try:
            p = subprocess.run(cmd, cwd=FL.mod(project), capture_output=True, text=True, timeout=300)
        except subprocess.TimeoutExpired:
            return "U", r
        res = [l for l in p.stdout.splitlines() if l.startswith("RESULT")]
        st = res[0].split("\t")[1] if res else "U"
        if res and "not_found" in res[0]:
            continue
        return st, r
    return "U", None


def test_methods(src: Path):
    """@Test methods of a test source file (textual)."""
    try:
        t = src.read_text(errors="ignore")
    except FileNotFoundError:
        return []
    ms = re.findall(r"@Test\b[^;{]*?(?:public\s+|protected\s+|private\s+)?(?:static\s+)?void\s+(\w+)\s*\(", t, re.S)
    ms += re.findall(r"public\s+void\s+(test\w*)\s*\(\s*\)", t)  # JUnit 3
    return list(dict.fromkeys(ms))


def candidates(project, test):
    cls, meth = test.split("#")
    M = FL.mod(project)
    tc = M / "target" / "test-classes"
    out = [f"{cls}#{m}" for m in dict.fromkeys(test_methods(M / "src/test/java" / (cls.replace(".", "/") + ".java")))
           if m != meth]
    names = []
    for f in tc.rglob("*.class"):
        n = f.relative_to(tc).as_posix()[:-6].replace("/", ".")
        if "$" in n or n == cls:
            continue
        s = n.rsplit(".", 1)[-1]
        if re.match(r"(Test\w*|\w+Tests?|\w+TestCase)$", s):
            names.append(n)
    vp = cls.split(".")[:-1]

    def dist(n):
        p = n.split(".")[:-1]
        k = 0
        while k < min(len(p), len(vp)) and p[k] == vp[k]:
            k += 1
        return (len(vp) - k) + (len(p) - k), n
    for n in sorted(names, key=dist):  # method-level candidates (a polluter is one test method); class if none parsed
        ms = test_methods(M / "src/test/java" / (n.replace(".", "/") + ".java"))
        out += [f"{n}#{m}" for m in ms] if ms else [n]
    return out[:MAXCAND]


def discover_one(project, test, jobs):
    """alone x3; then group testing: groups of GROUP candidates run before the test in one JVM; a group whose
    outcome differs from the alone outcome is bisected down to single flippers. Single candidates whose pair
    outcome equals the alone outcome are recorded as non-flippers (for the passing/failing contrast runs)."""
    b = base(project, test)
    f = b / "discover.json"
    if f.exists():
        return json.loads(f.read_text())
    b.mkdir(parents=True, exist_ok=True)
    alone = [run(project, [test])[0] for _ in range(3)]
    info = dict(test=test, alone=alone, pairs={})
    if len(set(alone)) != 1 or alone[0] == "U":
        info["status"] = "alone_unstable_or_U"
        f.write_text(json.dumps(info)); return info
    a0 = alone[0]
    cands = candidates(project, test)
    flips, ncalls = [], [0]

    def outcome(grp):
        ncalls[0] += 1
        return run(project, grp + [test])[0]

    def bisect(grp):
        if len(grp) == 1:
            flips.append(grp[0]); return
        h = len(grp) // 2
        for part in (grp[:h], grp[h:]):
            if outcome(part) not in (a0, "U"):
                bisect(part)
    # no two methods of one class in a group (a class's own setUp often cleans what its sibling polluted):
    # round-robin over classes (nearest class first), then chunk
    byc = {}
    for c in cands:
        byc.setdefault(c.split("#")[0], []).append(c)
    rr, k = [], 0
    while any(len(v) > k for v in byc.values()):
        rr += [v[k] for v in byc.values() if len(v) > k]; k += 1
    groups = []
    for c in rr:
        g = next((g for g in groups[-max(1, len(byc)):] if len(g) < GROUP and all(x.split("#")[0] != c.split("#")[0] for x in g)), None)
        if g is None:
            groups.append([c])
        else:
            g.append(c)
    with ThreadPoolExecutor(jobs) as ex:
        res = list(ex.map(outcome, groups))
    hit = [g for g, r in zip(groups, res) if r not in (a0, "U")]
    with ThreadPoolExecutor(jobs) as ex:
        list(ex.map(bisect, hit))
    # non-flippers: single candidates (nearest first) from groups whose outcome equalled the alone outcome
    same = [c for g, r in zip(groups, res) if r == a0 for c in g][:3 * MAXSAME]
    with ThreadPoolExecutor(jobs) as ex:
        sr = list(ex.map(lambda c: run(project, [c, test])[0], same))
    info["pairs"] = {**dict(zip(same, sr)), **{c: ("F" if a0 == "P" else "P") for c in flips}}
    info["n_cand"], info["n_calls"] = len(cands), ncalls[0]
    info["kind"] = "victim" if a0 == "P" else "brittle"
    info["status"] = "ok" if flips else "no_flipper"
    info["flippers"] = flips
    f.write_text(json.dumps(info, indent=1))
    return info


def cmd_discover(a):
    for t in od_tests(a.project):
        i = discover_one(a.project, t["test"], a.jobs)
        print(t["test"], i["alone"], i.get("kind"), i["status"], len(i.get("flippers", [])), i.get("n_cand"), flush=True)


PER_PR = 5  # at most this many tests per fix PR (CSV order): some PRs fix dozens of tests the same way


def od_tests(project):
    out, n = [], {}
    for t in FL.tests_of(project):
        n[t["pr"]] = n.get(t["pr"], 0) + 1
        if n[t["pr"]] <= PER_PR:
            out.append(t)
    return out


def plan(info):
    """the traced runs of one test: (name, args)."""
    t = info["test"]
    flip = info.get("flippers", [])[:MAXFLIP]
    same = [c for c, r in info["pairs"].items() if r == info["alone"][0]][:MAXSAME]
    return [("alone", [t])] + [(f"f{i}", [c, t]) for i, c in enumerate(flip)] + [(f"s{i}", [c, t]) for i, c in enumerate(same)]


def cmd_trace(a):
    jobs = []
    for t in od_tests(a.project):
        f = base(a.project, t["test"]) / "discover.json"
        if not f.exists():
            continue
        info = json.loads(f.read_text())
        if info["status"] != "ok":
            continue
        for name, args in plan(info):
            jobs.append((t["test"], name, args))

    def go(j):
        test, name, args = j
        d = base(a.project, test) / "traced" / name
        if (d / "result.txt").exists():
            return
        st, _ = run(a.project, args, d)
        (d / "result.txt").write_text(st + "\t" + " ".join(args))
    print(len(jobs), "traced runs", flush=True)
    with ThreadPoolExecutor(a.jobs) as ex:
        list(ex.map(go, jobs))


ROLES = os.environ.get("OD_ROLES", "outcome")  # outcome: failing vs passing runs; effect: flipper vs same-as-alone runs
_ACTUAL_FAILS = [[]]


def load_runs(project, test):
    """runs of one test. ROLES=outcome: (failing runs, passing runs). ROLES=effect: (runs whose predecessor changed the
    outcome, runs whose outcome equals the alone outcome) - identical for victims, swapped for brittle tests; the
    failure-point baseline always uses the actual failing runs."""
    fails, passes, flip, same = [], [], [], []
    a0 = None
    df = base(project, test) / "discover.json"
    if df.exists():
        a0 = json.loads(df.read_text())["alone"][0]
    for d in sorted((base(project, test) / "traced").glob("*")):
        rf = d / "result.txt"
        if not rf.exists() or not (d / "index.tsv").exists():
            continue
        st = rf.read_text().split("\t")[0]
        if st in ("P", "F"):
            t = FL.read_trace(d)
            (fails if st == "F" else passes).append(t)
            (same if st == a0 else flip).append(t)
    _ACTUAL_FAILS[0] = fails
    if ROLES == "effect":
        return safe(test), flip, same
    return safe(test), fails, passes


FL.CFG["fail_runs"] = lambda: _ACTUAL_FAILS[0]
if ROLES == "effect":
    FL.CFG.update(res="results_od_effect", sur="surprisal_od_effect")
FL.CFG["load"] = load_runs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["setup", "discover", "trace", "eval"])
    ap.add_argument("--project", required=True)
    ap.add_argument("--jobs", type=int, default=8)
    ap.add_argument("--tlm", action="store_true")
    a = ap.parse_args()
    wf = W / "out" / a.project / "width.txt"
    if wf.exists():
        FL.WIDTH[0] = int(wf.read_text())
    if a.cmd == "setup":
        O = W / "out" / a.project
        if (O / "mapping.tsv").exists():  # already set up for the ID study: only refresh the (multi-test) runners
            jars = (FL.mod(a.project) / "cp.txt").read_text().split(":") + [x for x in (O / "extra_cp.txt").read_text().split(":") if x]
            jcp = ":".join(j for j in jars if re.search(r"junit|platform|opentest4j|apiguardian|hamcrest", j.rsplit("/", 1)[-1]))
            for f in (O / "runner").glob("*.class"):
                rn = f.stem
                r = subprocess.run(["/usr/lib/jvm/java-11-openjdk-amd64/bin/javac", "-nowarn", "-proc:none", "-d",
                                    str(O / "runner"), "-cp", jcp, str(R / "experiments/flaky" / f"{rn}.java")],
                                   capture_output=True, text=True)
                print(rn, "recompiled" if r.returncode == 0 else r.stderr[-1500:])
        else:
            FL.cmd_setup(a)
        for t in FL.tests_of(a.project):  # OD fix diffs were downloaded to prs_od
            src = W / "data" / "prs_od" / f"{FL.PROJECTS[a.project].get('name', a.project)}_pull_{t['pr']}.diff"
            dst = W / "data" / "prs" / src.name
            if src.exists() and not dst.exists():
                dst.write_bytes(src.read_bytes())
        return
    {"discover": cmd_discover, "trace": cmd_trace, "eval": FL.cmd_eval}[a.cmd](a)


if __name__ == "__main__":
    main()
