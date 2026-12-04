#!/usr/bin/env bash
# usage: extract_all.sh RESULTS_ROOT [JOBS] [OUT]  -> OUT/<benchmark>/<project>/v<bug>.npz (OUT default work/method/features)
# Runs inside efl_method.slice (cap.sh). Skips datasets already extracted (extract.py checks).
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
EP=$(cd "$HERE/../.." && pwd)
ROOT=$1; JOBS=${2:-4}
PY=$EP/work/method/.venv/bin/python
OUT=${3:-$EP/work/method/features}
mkdir -p "$OUT" "$EP/work/method/logs"
find "$ROOT" -name manifest.json -not -path '*.tmp/*' -printf '%h\n' | sort | \
  "$HERE/cap.sh" xargs -P "$JOBS" -n 1 "$PY" "$HERE/extract.py" "$OUT"
