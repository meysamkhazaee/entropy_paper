#!/bin/bash
set -u
# Phase 2 originally ran replace with a clang/gcc wrapper adding -D_POSIX_C_SOURCE=200112L;
# siemens_instrumenter now falls back to that flag itself, so no wrapper is needed.
# Umbrella repo root and experiment work dir (override with W=/abs/path).
R="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
W="${W:-$R/work/siemens}"
cd "$R/benchmarks_datasets/siemens_instrumenter"
source "$R/efl/.venv/bin/activate"
/usr/bin/time -f "WALL=%e s MAXRSS=%M KB" python run_test_scenarios.py --repo printtokens,printtokens2,schedule,schedule2,tcas,totinfo --version all --input-dir $W/input --siemens-dir $W/01-instrumentation/siemens --out-results $W/01-instrumentation/results -j 12 > $W/logs/01c-run_tests_6programs.log 2>&1
echo EXIT=$? >> $W/logs/01c-run_tests_6programs.log
cp $W/01-instrumentation/results/execution_summary.json $W/logs/execution_summary_6programs.json
/usr/bin/time -f "WALL=%e s MAXRSS=%M KB" python run_test_scenarios.py --repo replace --version all --input-dir $W/input --siemens-dir $W/01-instrumentation/siemens --out-results $W/01-instrumentation/results -j 12 > $W/logs/01d-run_tests_replace.log 2>&1
echo EXIT=$? >> $W/logs/01d-run_tests_replace.log
cp $W/01-instrumentation/results/execution_summary.json $W/logs/execution_summary_replace.json
echo ALLDONE > $W/logs/01-tests.done
