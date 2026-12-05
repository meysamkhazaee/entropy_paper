#!/usr/bin/env python3
"""Per-bug statistics and independent checks of the Defects4J v1.2 efl-dataset-v3 run.

Reads the datasets with its own code (zstd CLI + tracehits.c, not dataset_v3.py) and checks, for every bug:
  1. failing set (status F) == official trigger set (framework/projects/<P>/trigger_tests/<id>);
  2. cc == (included, status T, trace hits any fault_point_id); cc = -1 everywhere if fault status unavailable;
  3. the `locations` column == locations whose points occur in the trace (included rows);
  4. manifest counts (fail, pass, cc, events, unique traces) and file sizes / sha256 of the uncompressed content.
Writes reports/data/d4j_dataset_stats.csv and prints mismatches.

  verify_stats.py [--work work/d4j] [--jobs 3] [--out reports/data/d4j_dataset_stats.csv]
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import csv
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

R = Path("/home/meysam/workspace/codes/personal/entropy_paper")
FRAMEWORK = R / "work/d4j_fix/framework/defects4j-3.0.1-0008a40ed495/framework"
HERE = Path(__file__).resolve().parent
TRACEHITS = Path(tempfile.gettempdir()) / "efl_tracehits"


def zcat(path: Path) -> bytes:
    return subprocess.run(["zstd", "-dc", "--long=27", str(path)], check=True, stdout=subprocess.PIPE).stdout


def stream_sha(path: Path) -> tuple[str, int]:
    h, n = hashlib.sha256(), 0
    with subprocess.Popen(["zstd", "-dc", "--long=27", str(path)], stdout=subprocess.PIPE) as p:
        while chunk := p.stdout.read(1 << 22):
            h.update(chunk)
            n += len(chunk)
    return h.hexdigest(), n


def triggers(project: str, bug: str) -> set[str]:
    path = FRAMEWORK / "projects" / project / "trigger_tests" / bug
    return {l[4:].strip() for l in path.read_text(errors="replace").splitlines() if l.startswith("--- ")}


def base(name: str) -> str:
    return re.sub(r"\[\d+\]$", "", name)


def check(work: Path, bug: str, done: dict[str, list[str]]) -> dict:
    project, number = bug.rsplit("-", 1)
    d = work / "results/defects4j" / project / f"v{number}" / "relevant"
    row: dict = {"bug": bug, "project": project, "id": int(number)}
    rc = done.get(bug, ["", "-"])[1]
    run_log = work / "logs" / f"run.{bug}.log"
    errors = [l.strip() for l in run_log.read_text(errors="replace").splitlines() if l.startswith(("[ERROR]", "error:"))] \
        if run_log.is_file() else []
    row["run_rc"] = rc
    if not (d / "manifest.json").is_file():
        row.update(dataset="missing", error=(errors[-1] if errors else "no dataset")[:300])
        return row
    problems: list[str] = []
    m = json.loads((d / "manifest.json").read_text())
    fault = json.loads((d / "fault.json").read_text())
    for name, entry in m["files"].items():
        if name == "fault.json":
            raw = (d / name).read_bytes()
            sha, n = hashlib.sha256(raw).hexdigest(), len(raw)
        else:
            sha, n = stream_sha(d / name) if name == "traces.bin.zst" else (hashlib.sha256(x := zcat(d / name)).hexdigest(), len(x))
        if sha != entry["sha256"] or n != entry["raw_bytes"] or (d / name).stat().st_size != entry["bytes"]:
            problems.append(f"file {name} hash/size")
    lines = zcat(d / "tests.tsv.zst").decode().split("\n")
    header = lines[0].split("\t")
    tests = [dict(zip(header, l.split("\t"))) for l in lines[1:] if l]
    n_points = m["counts"]["points"]
    # trace -> location bitmask (independent streaming reader)
    locs = fault["locations"]
    lut = [(p, l["index"]) for l in locs for p in l["points"]]
    union = sorted({p for p, _ in lut})
    if union != sorted(fault["fault_point_ids"]):
        problems.append("fault_point_ids != union of location points")
    with tempfile.NamedTemporaryFile("w", suffix=".lut", delete=False) as fh:
        fh.write("".join(f"{p} {i}\n" for p, i in lut))
        lut_path = fh.name
    z = subprocess.Popen(["zstd", "-dc", "--long=27", str(d / "traces.bin.zst")], stdout=subprocess.PIPE)
    out = subprocess.run([str(TRACEHITS), str(n_points), lut_path], stdin=z.stdout, stdout=subprocess.PIPE,
                         text=True).stdout.splitlines()
    z.wait()
    Path(lut_path).unlink()
    if not out or not out[-1].startswith("OK"):
        problems.append(f"traces: {out[-1] if out else 'no output'}")
        masks, lens = {}, {}
    else:
        masks = {int(a): int(c) for a, b, c in (l.split("\t") for l in out[:-1])}
        lens = {int(a): int(b) for a, b, c in (l.split("\t") for l in out[:-1])}
    unavailable = fault["status"] == "unavailable"
    cc_bad = loc_bad = 0
    events = 0
    for t in tests:
        inc = t["included"] == "1"
        ti = int(t["trace_index"])
        if inc:
            mask = masks.get(ti, 0)
            events += lens.get(ti, 0)
            hit = mask != 0
            expect = -1 if unavailable else int(t["status"] == "T" and hit)
            want_locs = ",".join(str(i) for i in range(64) if mask >> i & 1)
            if t["locations"] != want_locs:
                loc_bad += 1
        else:
            expect = -1 if unavailable else 0
        if int(t["cc"]) != expect:
            cc_bad += 1
    failing = {t["name"] for t in tests if t["status"] == "F"}
    failing_inc = {t["name"] for t in tests if t["status"] == "F" and t["included"] == "1"}
    trig = triggers(project, number)
    flagged = {t["name"] for t in tests if t["official_trigger"] == "1"}
    f_eq = failing == trig or {base(x) for x in failing} == trig
    finc_eq = failing_inc == trig or {base(x) for x in failing_inc} == trig
    cc = sum(1 for t in tests if t["included"] == "1" and t["cc"] == "1")
    c = m["counts"]
    if c["fail"] != len(failing_inc):
        problems.append("counts.fail")
    if c["cc"] != (None if unavailable else cc):
        problems.append("counts.cc")
    if masks and c["events"] != events:
        problems.append("counts.events")
    if masks and c["unique_traces"] != len(masks):
        problems.append("counts.unique_traces")
    if flagged != {t["name"] for t in tests if t["name"] in trig or base(t["name"]) in trig}:
        problems.append("official_trigger column")
    log = work / "logs" / f"{project}-{number}.relevant.json"
    wall = json.loads(log.read_text())["seconds"] if log.is_file() else ""
    excluded = m["completeness"]["excluded_by_reason"]
    row.update(
        dataset="ok", manifest_status=m["status"], tests=c["tests"], included=c["included"], failing=len(failing),
        failing_included=len(failing_inc), trigger=len(trig), f_eq_trigger=int(f_eq), f_included_eq_trigger=int(finc_eq),
        failing_not_trigger=";".join(sorted(failing - trig))[:300], trigger_not_failing=";".join(sorted(trig - {base(x) for x in failing}))[:300],
        fault_status=fault["status"], fault_kind=fault["fault_kind"], locations=len(locs),
        locations_mapped=sum(1 for l in locs if l["status"] == "mapped"), fault_points=len(fault["fault_point_ids"]),
        failing_locations_executed=len(m["execution"]["fault_locations_executed_by_failing_tests"]),
        passing=c["pass"], cc=("" if unavailable else cc), cc_mismatch=cc_bad, locations_mismatch=loc_bad,
        events=c["events"], max_len=c["max_len"], unique_traces=c["unique_traces"], points=n_points,
        size_bytes=sum(e["bytes"] for e in m["files"].values()), wall_s=wall,
        excluded=";".join(f"{k}:{v}" for k, v in excluded.items()), test_classes=m["execution"]["test_classes"],
        fault_points_outside_tests=len(m["execution"]["fault_points_executed_outside_tests"]),
        problems=";".join(problems), error=(errors[-1][:300] if errors and rc != "0" else ""),
    )
    return row


COLUMNS = ["bug", "project", "id", "run_rc", "dataset", "manifest_status", "tests", "included", "test_classes", "failing",
           "failing_included", "trigger", "f_eq_trigger", "f_included_eq_trigger", "failing_not_trigger",
           "trigger_not_failing", "fault_status", "fault_kind", "locations", "locations_mapped", "fault_points",
           "failing_locations_executed", "fault_points_outside_tests", "passing", "cc", "cc_mismatch",
           "locations_mismatch", "events", "max_len", "unique_traces", "points", "size_bytes", "wall_s", "excluded",
           "problems", "error"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", type=Path, default=R / "work/d4j")
    ap.add_argument("--jobs", type=int, default=3)
    ap.add_argument("--out", type=Path, default=R / "reports/data/d4j_dataset_stats.csv")
    args = ap.parse_args()
    subprocess.run(["gcc", "-O2", "-o", str(TRACEHITS), str(HERE / "tracehits.c")], check=True)
    bugs = json.loads((args.work / "logs/population.json").read_text())["bugs"]
    done: dict[str, list[str]] = {}
    for line in (args.work / "logs/done.tsv").read_text().splitlines():
        parts = line.split("\t")
        done[parts[0]] = parts
    with cf.ThreadPoolExecutor(args.jobs) as ex:
        rows = list(ex.map(lambda b: check(args.work, b, done), bugs))
    rows.sort(key=lambda r: (r["project"], r["id"]))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", newline="") as fh:
        w = csv.DictWriter(fh, COLUMNS, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        flags = [k for k in ("problems", "error") if r.get(k)]
        if r["dataset"] != "ok" or not r.get("f_eq_trigger") or r.get("cc_mismatch") or r.get("locations_mismatch") or flags:
            print(r["bug"], {k: r.get(k) for k in ("dataset", "f_eq_trigger", "failing_not_trigger", "trigger_not_failing",
                                                    "cc_mismatch", "locations_mismatch", "problems", "error")})
    print(f"{len(rows)} bugs, {sum(r['dataset'] == 'ok' for r in rows)} datasets")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
