#!/usr/bin/env python3
"""Per-program dataset statistics for the efl-dataset-v2 Siemens results tree."""
import csv, json, sys
from pathlib import Path
from statistics import mean
from collections import defaultdict

root = Path(sys.argv[1])  # .../01-instrumentation/results
per_prog = defaultdict(list)
for summ in sorted(root.glob("*/v*/full/summary.json")):
    d = json.loads(summ.read_text())
    vdir = summ.parent
    lens = []
    statuses = defaultdict(int)
    with open(vdir / "tests.tsv", newline="") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            statuses[row["status"]] += 1
            if row["included"] == "1":
                lens.append(int(row["trace_len"]))
    c = d["counts"]
    per_prog[d["program"]].append(dict(
        version=d["version"], included=d["tests_included"], excluded=d["tests_excluded"],
        passed=c["pass_clean"] + c["coincidental_correct"], failed=c["fail"], cc=c["coincidental_correct"],
        trace_avg=mean(lens) if lens else 0, trace_max=d["max_trace_events"], nfault=len(d["fault_predicate_ids"]),
        status_U=statuses.get("U", 0),
        size=sum(p.stat().st_size for p in vdir.iterdir()),
    ))
out = {}
print("| Program | Versions | Tests/version (incl.) | Pass avg | Fail avg | CC (GT) avg | CC/pass % | Trace len avg | Trace len max | Zero-fail versions | Excluded tests total | Fault predicates avg | Size (MB) |")
print("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
allrows = []
for prog in sorted(per_prog):
    rows = per_prog[prog]; allrows += rows
    zero = [r["version"] for r in rows if r["failed"] == 0]
    out[prog] = dict(versions=len(rows), zero_fail=zero, nofault=[r["version"] for r in rows if r["nfault"] == 0])
    def line(name, rows, zero):
        pa = mean(r["passed"] for r in rows)
        print(f"| {name} | {len(rows)} | {mean(r['included'] for r in rows):.0f} | {pa:.1f} | {mean(r['failed'] for r in rows):.1f} | "
              f"{mean(r['cc'] for r in rows):.1f} | {100*sum(r['cc'] for r in rows)/max(1,sum(r['passed'] for r in rows)):.1f} | "
              f"{mean(r['trace_avg'] for r in rows):.1f} | {max(r['trace_max'] for r in rows)} | {len(zero)} | "
              f"{sum(r['excluded'] for r in rows)} | {mean(r['nfault'] for r in rows):.2f} | {sum(r['size'] for r in rows)/1e6:.1f} |")
    line(prog, rows, zero)
zero_all = [r for r in allrows if r["failed"] == 0]
line = None
pa = mean(r["passed"] for r in allrows)
print(f"| **all** | {len(allrows)} | {mean(r['included'] for r in allrows):.0f} | {pa:.1f} | {mean(r['failed'] for r in allrows):.1f} | "
      f"{mean(r['cc'] for r in allrows):.1f} | {100*sum(r['cc'] for r in allrows)/max(1,sum(r['passed'] for r in allrows)):.1f} | "
      f"{mean(r['trace_avg'] for r in allrows):.1f} | {max(r['trace_max'] for r in allrows)} | {len(zero_all)} | "
      f"{sum(r['excluded'] for r in allrows)} | {mean(r['nfault'] for r in allrows):.2f} | {sum(r['size'] for r in allrows)/1e6:.1f} |")
print()
print(json.dumps(out, indent=1))
