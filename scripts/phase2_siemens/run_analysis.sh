#!/bin/bash
set -u
# Optional: CPP_BINARY=$R/scripts/phase2_siemens/efl_cpp_timed to log wall time / peak RSS per efl_cpp call.
# Umbrella repo root and experiment work dir (override with W=/abs/path).
R="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
W="${W:-$R/work/siemens}"
source "$R/efl/.venv/bin/activate"
cd "$R/efl"
for ALG in legacy enhanced; do
  if [ $ALG = legacy ]; then ROOT=$W/02-efl-basic; else ROOT=$W/02-efl-enhanced; fi
  for N in 1 2 3 4 5; do
    LOG=$W/logs/02-analyze-$ALG-cpp-ngram-$N.log
    /usr/bin/time -f "WALL=%e s MAXRSS=%M KB" efl-benchmark analyze \
      --instrumenter-work $W/01-instrumentation \
      --analysis-root $ROOT \
      --backends cpp --algorithm $ALG --max-ngram $N \
      --analysis-jobs 4 --cpp-threads 2 \
      ${CPP_BINARY:+--cpp-binary "$CPP_BINARY"} \
      --no-progress --log-level INFO > $LOG 2>&1
    echo "EXIT=$?" >> $LOG
    cp $ROOT/validation/analysis_cache.json $W/logs/analysis_cache-$ALG-ngram-$N.json 2>/dev/null
    echo "$(date +%T) done $ALG N=$N" >> $W/logs/02-progress.txt
  done
done
echo ALLDONE >> $W/logs/02-progress.txt
