#!/bin/bash
set -u
# Optional: CPP_BINARY=$R/scripts/phase2_siemens/efl_cpp_timed to log wall time / peak RSS per efl_cpp call.
# Umbrella repo root and experiment work dir (override with W=/abs/path).
R="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
W="${W:-$R/work/siemens}"
source "$R/efl/.venv/bin/activate"
cd "$R/efl"
LOG=$W/logs/02-analyze-legacy-python+cpp-ngram-3-tcas-schedule.log
/usr/bin/time -f "WALL=%e s MAXRSS=%M KB" efl-benchmark analyze \
  --instrumenter-work $W/01-instrumentation --analysis-root $W/02-efl-basic \
  --programs tcas,schedule --backends python,cpp --algorithm legacy --max-ngram 3 \
  --analysis-jobs 4 --cpp-threads 2 ${CPP_BINARY:+--cpp-binary "$CPP_BINARY"} \
  --no-progress --log-level INFO > $LOG 2>&1
echo "EXIT=$?" >> $LOG
cp $W/02-efl-basic/validation/python_cpp_parity.json $W/logs/python_cpp_parity_tcas_schedule.json
echo DONE > $W/logs/02-python.done
