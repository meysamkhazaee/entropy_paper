#!/bin/bash
# Re-run of Phase 2 after the siemens_instrumenter fault-mapping fix (v1.3.0):
# Stage 1 (instrument + run all tests), C++ EFL legacy/enhanced N=1..5 (summary-only, the default),
# strict evaluation into 03-eval-{basic,enhanced}/ngram-N. Logs go to $W/logs/fix/.
# Usage: scripts/phase2_siemens/rerun_fault_mapping_fix.sh [stage1|analyze|evaluate|all]
set -u
R="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
W="${W:-$R/work/siemens}"
L=$W/logs/fix
mkdir -p "$L"
source "$R/efl/.venv/bin/activate"
STEP="${1:-all}"
T() { /usr/bin/time -f "WALL=%e s MAXRSS=%M KB" "$@"; }

if [ "$STEP" = stage1 ] || [ "$STEP" = all ]; then
  cd "$R/benchmarks_datasets/siemens_instrumenter"
  T python batch_instrument.py -i $W/input -o $W/01-instrumentation/siemens --repos all -j 12 > $L/01a-instrument.log 2>&1
  echo "EXIT=$?" >> $L/01a-instrument.log
  T python run_test_scenarios.py --repo all --version all --input-dir $W/input \
    --siemens-dir $W/01-instrumentation/siemens --out-results $W/01-instrumentation/results -j 12 > $L/01b-run_tests.log 2>&1
  echo "EXIT=$?" >> $L/01b-run_tests.log
fi

if [ "$STEP" = analyze ] || [ "$STEP" = all ]; then
  cd "$R/efl"
  for ALG in legacy enhanced; do
    if [ $ALG = legacy ]; then ROOT=$W/02-efl-basic; else ROOT=$W/02-efl-enhanced; fi
    for N in 1 2 3 4 5; do
      LOG=$L/02-analyze-$ALG-ngram-$N.log
      T efl-benchmark analyze --instrumenter-work $W/01-instrumentation --analysis-root $ROOT \
        --backends cpp --algorithm $ALG --max-ngram $N --analysis-jobs 6 --cpp-threads 2 \
        --no-progress --log-level INFO > $LOG 2>&1
      echo "EXIT=$?" >> $LOG
    done
  done
fi

if [ "$STEP" = evaluate ] || [ "$STEP" = all ]; then
  cd "$R/efl"
  run_eval() {
    local ALG=$1 N=$2 ROOT EV
    if [ $ALG = legacy ]; then ROOT=$W/02-efl-basic; EV=$W/03-eval-basic; else ROOT=$W/02-efl-enhanced; EV=$W/03-eval-enhanced; fi
    LOG=$L/03-evaluate-$ALG-ngram-$N.log
    T efl-benchmark evaluate --instrumenter-work $W/01-instrumentation --analysis-root $ROOT \
      --evaluation-root $EV/ngram-$N --backends cpp --algorithm $ALG --max-ngram $N \
      --evaluation-cache refresh --no-progress --log-level INFO > $LOG 2>&1
    echo "EXIT=$?" >> $LOG
  }
  for N in 1 2 3 4 5; do
    run_eval legacy $N & run_eval enhanced $N & wait
  done
fi
