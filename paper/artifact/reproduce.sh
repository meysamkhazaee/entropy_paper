#!/usr/bin/env bash
# usage: ./reproduce.sh quick | fresh | v12 | python | v3new | omission | train
#   quick  hypothesis tests from the stored per-bug results (seconds, no data archive needed)
#   fresh  LFP on V2-fresh from the trace features (Tables 4, 5, 8, 9)
#   v12    LFP on V1-test from the trace features (Tables 4-6, 8, 9)
#   python LFP on BugsInPy from the trace features (Tables 4, 5, 8, 9)
#   v3new  LFP-R on V3-new from the trace features (Tables 4, 5, 8, 9); needs D4J_PROJECTS=<Defects4J 3.0.1>/framework/projects
#   omission  the same for the bugs whose fix only adds code
#   train  learn LFP again on Dev and compare with the frozen weights
# Set PYTHON to choose the interpreter. fresh, v12, python and train overwrite files in experiments/method/results and compare them with
# the shipped versions in expected/ at the end.
set -euo pipefail
cd "$(dirname "$0")/experiments/method"
PY=${PYTHON:-python3}
export OMP_NUM_THREADS=${OMP_NUM_THREADS:-2} OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
need() { [ -d "../../work/$1" ] || { echo "Extract lfp-data.zip and lfp-traces.zip next to lfp-artifact.zip first (missing work/$1)"; exit 1; }; }
case "${1:-quick}" in
  quick) $PY lfp_primary.py; $PY lfp_withcc.py; $PY lfp_bugsinpy_stats.py; $PY lfpx_repro.py quick; $PY om_repro.py quick ;;
  fresh) need method/features_fresh; need traces; [ -f ../../work/method/lfp/fresh.pkl ] || $PY lfp_eval.py feats fresh
         $PY lfp_eval.py run fresh > /dev/null; $PY lfp_eval.py run fresh --sota > /dev/null; $PY lfp_primary.py
         $PY ../../compare.py lfp_fresh lfp_fresh_sota ;;
  v12)   need method/features_full; need traces; $PY lfp_build_test.py; $PY lfp_test_eval.py test > /dev/null; $PY ../../compare.py lfp_test_v12 ;;
  python) need method/features_bugsinpy; need traces; [ -f ../../work/method/lfp/bugsinpy.pkl ] || $PY lfp_bugsinpy.py
         $PY lfp_eval.py run bugsinpy > /dev/null; $PY lfp_eval.py run bugsinpy --sota > /dev/null; $PY lfp_bugsinpy_stats.py
         $PY ../../compare.py lfp_bugsinpy lfp_bugsinpy_sota ;;
  v3new) need method/features_v3new; need traces; $PY lfpx_repro.py check ;;
  omission) need method/features_v3new; need method/features_fresh; need traces; $PY om_repro.py check ;;
  train) need method/features_full; need traces; [ -f ../../work/method/lfp/dev.pkl ] || $PY lfp_eval.py feats dev
         cp lfp_frozen.json ../../work/method/lfp/lfp_frozen_shipped.json; $PY lfp_freeze.py
         mv lfp_frozen.json ../../work/method/lfp/lfp_frozen_new.json; cp ../../work/method/lfp/lfp_frozen_shipped.json lfp_frozen.json
         $PY ../../compare.py --weights ;;
  *) sed -n 2,9p ../../reproduce.sh; exit 2 ;;
esac
