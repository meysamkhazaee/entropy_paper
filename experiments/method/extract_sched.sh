#!/usr/bin/env bash
# Resume-safe Defects4J extraction scheduled by size (reports/data/d4j_dataset_stats.csv): bugs below 5e9 events with
# JOBS_SMALL workers, the huge ones afterwards with JOBS_BIG workers. Unigram coverage only unless EFL_ORDERS is set.
# Skips bugs that already have a valid npz. Log lines carry per-bug wall time and peak RSS.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd); EP=$(cd "$HERE/../.." && pwd)
OUT=${1:-$EP/work/method/features_full}; JOBS_SMALL=${JOBS_SMALL:-8}; JOBS_BIG=${JOBS_BIG:-2}
PY=$EP/work/method/.venv/bin/python
LIST=$(mktemp)
"$PY" - "$EP" "$OUT" > "$LIST" <<'PYEOF'
import csv, sys, zipfile
from pathlib import Path
ep, out = Path(sys.argv[1]), Path(sys.argv[2])
rows = list(csv.DictReader(open(ep / "reports/data/d4j_dataset_stats.csv")))
def valid(p):
    try:
        with zipfile.ZipFile(p) as z:
            return "meta.npy" in z.namelist()
    except Exception:
        return False
todo = []
for r in rows:
    npz = out / "defects4j" / r["project"] / f"v{r['id']}.npz"
    if npz.exists() and valid(npz):
        continue
    ds = ep / "work/d4j/results/defects4j" / r["project"] / f"v{r['id']}" / "relevant"
    todo.append((float(r["events"] or 0), str(ds)))
for ev, ds in sorted(todo):
    print(("BIG" if ev > 5e9 else "SMALL") + "\t" + ds)
PYEOF
echo "todo: $(grep -c SMALL "$LIST" || true) small, $(grep -c BIG "$LIST" || true) big"
grep SMALL "$LIST" | cut -f2 | "$HERE/cap.sh" xargs -r -P "$JOBS_SMALL" -n 1 "$PY" "$HERE/extract.py" "$OUT" || echo "small batch rc=$?"
grep BIG "$LIST" | cut -f2 | "$HERE/cap.sh" xargs -r -P "$JOBS_BIG" -n 1 "$PY" "$HERE/extract.py" "$OUT" || echo "big batch rc=$?"
rm -f "$LIST"
