#!/usr/bin/env bash
# Phase 5 prototype: single entry point.
#   ./run_all.sh            # everything (EFL cache -> ceiling -> LM-CE -> analysis -> thesis metric -> CC baselines -> selective)
#   JOBS=8 ./run_all.sh     # worker processes (default 8)
# Needs python3 with numpy, scipy, pandas, matplotlib. By default it uses (and creates)
# the venv at $EP_ROOT/work/phase5/.venv.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export EP_ROOT="${EP_ROOT:-$(cd "$HERE/../.." && pwd)}"
export JOBS="${JOBS:-8}"
VENV="$EP_ROOT/work/phase5/.venv"
if [ ! -x "$VENV/bin/python" ]; then
  python3 -m venv "$VENV"
  "$VENV/bin/pip" install -q numpy scipy pandas matplotlib
fi
PY="$VENV/bin/python"
cd "$HERE"
echo "[1/8] cache existing EFL outputs";       "$PY" extract_efl.py
echo "[2/8] PART 1 ceiling / noise study";     "$PY" ceiling.py
echo "[3/8] PART 2 LM-CE per-version runs";    "$PY" lmce.py
echo "[4/8] PART 2 LOPO analysis";             "$PY" lmce_analyse.py
echo "[5/8] PART 2b top-q (precision-first)"; "$PY" lmce_topk.py
echo "[6/8] PART 3 thesis metric";             "$PY" thesis_metric.py
echo "[7/8] PART 2c CC baselines / ablation"; "$PY" cc_baselines.py; "$PY" core_all_fl.py
echo "[8/8] PART 4 selective CC treatment";    "$PY" selective.py
echo "done: results in $HERE/results"
