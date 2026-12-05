#!/usr/bin/env python3
"""Resumable driver: one instrumenter process per Defects4J bug, N bugs in parallel.

Equivalent to `instrument --profile d4j-v1.2 --jobs N`, but every bug is its own process, so a crash or an
OOM kill only loses that bug, wall time is measured per bug, and the run resumes from done.tsv.

  run_d4j.py [--jobs 3] [--retry-failed] [--only P-B,...]

State (in --work): logs/done.tsv (bug, rc, seconds, start, end), logs/run.<P>-<B>.log, progress.md.
A bug is skipped when done.tsv has rc=0 for it; the instrumenter's own cache (code hash + options) makes a
re-run of a finished bug a fast cache hit anyway.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

R = Path("/home/meysam/workspace/codes/personal/entropy_paper")
INSTR = R / "benchmarks_datasets/defects4j_instrumenter"
D4J = R / "work/d4j_fix/framework/defects4j-3.0.1-0008a40ed495/framework/bin/defects4j"
JAVA_HOME = "/usr/lib/jvm/java-11-openjdk-amd64"
HEAVY_FIRST = ["Math-15", "Math-59", "Math-3", "Closure-110"]  # long bugs first (better makespan)
MIN_AVAIL_GB = 4.0
MIN_DISK_GB = 50.0


def mem_avail_gb() -> float:
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) / 2**20
    return 0.0


def disk_free_gb(path: Path) -> float:
    return shutil.disk_usage(path).free / 2**30


def env() -> dict[str, str]:
    e = dict(os.environ)
    e["JAVA_HOME"] = JAVA_HOME
    e["PATH"] = f"{JAVA_HOME}/bin:" + e.get("PATH", "")
    return e


def population(work: Path) -> list[str]:
    cache = work / "logs" / "population.json"
    if not cache.is_file():
        out = subprocess.run([sys.executable, "-m", "defects4j_efl_instrumenter", "list", "--defects4j", str(D4J),
                              "--defects4j-setup", "never", "--profile", "d4j-v1.2", "--no-progress"],
                             cwd=INSTR, env=env(), check=True, text=True, stdout=subprocess.PIPE).stdout
        cache.write_text(out)
    return json.loads(cache.read_text())["bugs"]


def read_done(work: Path) -> dict[str, list[str]]:
    done: dict[str, list[str]] = {}
    path = work / "logs" / "done.tsv"
    if path.is_file():
        for line in path.read_text().splitlines():
            parts = line.split("\t")
            if len(parts) >= 3:
                done[parts[0]] = parts  # last entry wins
    return done


def write_progress(work: Path, bugs: list[str], running: dict[str, float], t0: float, jobs: int) -> None:
    done = read_done(work)
    ok = [b for b in bugs if b in done and done[b][1] == "0"]
    failed = [b for b in bugs if b in done and done[b][1] != "0"]
    secs = [float(done[b][2]) for b in ok if float(done[b][2]) > 15]  # cache hits excluded
    remaining = len(bugs) - len(ok) - len(failed)
    per = sum(secs) / len(secs) if secs else 0
    eta_h = remaining * per / max(jobs, 1) / 3600
    now = time.time()
    lines = [
        "# Defects4J v1.2 full run (efl-dataset-v3, relevant tests, lossless)", "",
        f"Updated: {time.strftime('%Y-%m-%d %H:%M:%S')}  driver pid {os.getpid()} (process group {os.getpgrp()})", "",
        f"- Population: {len(bugs)} bugs (`list --profile d4j-v1.2`, 7 deprecated excluded)",
        f"- Finished ok: {len(ok)}; failed: {len(failed)}; running: {len(running)}; not started: {remaining - len(running)}",
        f"- Elapsed this session: {(now - t0) / 3600:.2f} h; mean bug wall time {per:.0f} s; rough ETA {eta_h:.1f} h at {jobs} jobs",
        f"- MemAvailable {mem_avail_gb():.1f} GB; free disk {disk_free_gb(work):.0f} GB",
        f"- Running: {', '.join(f'{b} ({now - s:.0f} s)' for b, s in running.items()) or '-'}",
        f"- Failed: {', '.join(f'{b} (rc {done[b][1]})' for b in failed) or '-'}", "",
        "## Resume", "",
        "Re-run `scripts/phase2_defects4j/start_d4j.sh` (same command). Bugs with rc=0 in logs/done.tsv are skipped;",
        "an interrupted bug restarts from its checkout. `--retry-failed` re-runs the failed ones.",
        "Per-bug logs: logs/run.<P>-<B>.log; instrumenter timing logs: logs/<P>-<B>.relevant.json.",
    ]
    tmp = work / "progress.md.tmp"
    tmp.write_text("\n".join(lines) + "\n")
    tmp.replace(work / "progress.md")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", type=Path, default=R / "work/d4j")
    ap.add_argument("--jobs", type=int, default=3)
    ap.add_argument("--retry-failed", action="store_true")
    ap.add_argument("--only")
    args = ap.parse_args()
    work = args.work
    (work / "logs").mkdir(parents=True, exist_ok=True)
    bugs = population(work)
    if args.only:
        bugs = [b for b in bugs if b in set(args.only.split(","))]
    have = {f"{d.parent.name}-{d.name[1:]}" for d in (work / "results/defects4j").glob("*/v*")}
    first = [b for b in bugs if b in have] + [b for b in HEAVY_FIRST if b in bugs and b not in have]
    order = first + [b for b in bugs if b not in first]
    done = read_done(work)
    queue = [b for b in order if b not in done or (done[b][1] != "0" and args.retry_failed)]
    t0 = time.time()
    running: dict[str, tuple[subprocess.Popen, float]] = {}

    def launch(bug: str) -> None:
        project, number = bug.rsplit("-", 1)
        log = open(work / "logs" / f"run.{bug}.log", "a")
        log.write(f"=== start {time.strftime('%F %T')}\n")
        log.flush()
        cmd = [sys.executable, "-m", "defects4j_efl_instrumenter", "instrument", "--defects4j", str(D4J),
               "--defects4j-setup", "never", "--work", str(work), "--projects", project, "--bugs", number,
               "--jobs", "1", "--no-progress"]
        running[bug] = (subprocess.Popen(cmd, cwd=INSTR, env=env(), stdout=log, stderr=subprocess.STDOUT), time.time())

    def reap() -> None:
        for bug, (proc, start) in list(running.items()):
            if proc.poll() is not None:
                end = time.time()
                with open(work / "logs" / "done.tsv", "a") as fh:
                    fh.write(f"{bug}\t{proc.returncode}\t{end - start:.1f}\t{time.strftime('%F %T', time.localtime(start))}"
                             f"\t{time.strftime('%F %T', time.localtime(end))}\n")
                del running[bug]

    while queue or running:
        reap()
        while queue and len(running) < args.jobs:
            if mem_avail_gb() < MIN_AVAIL_GB or disk_free_gb(work) < MIN_DISK_GB:
                break
            first_ever = not (work / "agent").exists()
            launch(queue.pop(0))
            if first_ever:  # let the first process build the agent before others start
                next(iter(running.values()))[0].wait()
                break
        write_progress(work, bugs, {b: s for b, (_, s) in running.items()}, t0, args.jobs)
        time.sleep(10)
    write_progress(work, bugs, {}, t0, args.jobs)
    (work / "logs" / "ALL_DONE").write_text(time.strftime("%F %T") + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
