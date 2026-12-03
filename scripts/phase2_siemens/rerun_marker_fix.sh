#!/bin/bash
# Re-run of Phase 2 after the siemens_instrumenter marker-placement fix (v1.4.0) and the
# deterministic test execution (ASLR off, fixed env): Stage 1 (instrument + run all tests),
# C++ EFL legacy/enhanced N=1..5 (summary-only, i.e. efl_cpp --no-intermediate), strict evaluation into
# 03-eval-{basic,enhanced}/ngram-N, plus determinism reruns (Stage 1 twice; enhanced N=1 and
# legacy N=3 analysed and evaluated twice with different --cpp-threads).
# Logs go to $W/logs/marker_fix/.
# Usage: scripts/phase2_siemens/rerun_marker_fix.sh [stage1|stage1-repeat|analyze|evaluate|repeat|all]
set -u
R="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
W="${W:-$R/work/siemens}"
D="${D:-$W/determinism}"
L=$W/logs/marker_fix
mkdir -p "$L" "$D"
source "$R/efl/.venv/bin/activate"
STEP="${1:-all}"
T() { /usr/bin/time -f "WALL=%e s MAXRSS=%M KB" "$@"; }

stage1() {  # $1 = siemens dir, $2 = results dir, $3 = log suffix
  cd "$R/benchmarks_datasets/siemens_instrumenter"
  T python batch_instrument.py -i $W/input -o $1 --repos all -j 12 > $L/01a-instrument$3.log 2>&1
  echo "EXIT=$?" >> $L/01a-instrument$3.log
  T python run_test_scenarios.py --repo all --version all --input-dir $W/input \
    --siemens-dir $1 --out-results $2 -j 12 > $L/01b-run_tests$3.log 2>&1
  echo "EXIT=$?" >> $L/01b-run_tests$3.log
}

analyze() {  # $1 = alg, $2 = N, $3 = analysis root, $4 = cpp threads, $5 = log suffix
  cd "$R/efl"
  LOG=$L/02-analyze-$1-ngram-$2$5.log
  T efl-benchmark analyze --instrumenter-work $W/01-instrumentation --analysis-root $3 \
    --backends cpp --algorithm $1 --max-ngram $2 --analysis-jobs 6 --cpp-threads $4 \
    --no-progress --log-level INFO > $LOG 2>&1  # summary-only = efl_cpp --no-intermediate (default)
  echo "EXIT=$?" >> $LOG
}

evaluate() {  # $1 = alg, $2 = N, $3 = analysis root, $4 = evaluation dir, $5 = log suffix
  cd "$R/efl"
  LOG=$L/03-evaluate-$1-ngram-$2$5.log
  T efl-benchmark evaluate --instrumenter-work $W/01-instrumentation --analysis-root $3 \
    --evaluation-root $4 --backends cpp --algorithm $1 --max-ngram $2 \
    --evaluation-cache refresh --no-progress --log-level INFO > $LOG 2>&1
  echo "EXIT=$?" >> $LOG
}

root_of() { if [ $1 = legacy ]; then echo $W/02-efl-basic; else echo $W/02-efl-enhanced; fi; }
eval_of() { if [ $1 = legacy ]; then echo $W/03-eval-basic; else echo $W/03-eval-enhanced; fi; }

case "$STEP" in stage1|all) stage1 $W/01-instrumentation/siemens $W/01-instrumentation/results "" ;; esac
case "$STEP" in stage1-repeat|all) stage1 $D/01-instrumentation/siemens $D/01-instrumentation/results "-repeat" ;; esac
case "$STEP" in analyze|all)
  for ALG in legacy enhanced; do for N in 1 2 3 4 5; do analyze $ALG $N $(root_of $ALG) 2 ""; done; done ;;
esac
case "$STEP" in evaluate|all)
  for N in 1 2 3 4 5; do
    evaluate legacy $N $(root_of legacy) $(eval_of legacy)/ngram-$N "" &
    evaluate enhanced $N $(root_of enhanced) $(eval_of enhanced)/ngram-$N "" &
    wait
  done ;;
esac
case "$STEP" in repeat|all)
  # same inputs, fresh analysis roots, different thread counts
  analyze enhanced 1 $D/02-efl-enhanced 8 "-repeat"
  analyze legacy 3 $D/02-efl-basic 1 "-repeat"
  evaluate enhanced 1 $D/02-efl-enhanced $D/03-eval-enhanced/ngram-1 "-repeat" &
  evaluate legacy 3 $D/02-efl-basic $D/03-eval-basic/ngram-3 "-repeat" &
  wait ;;
esac
