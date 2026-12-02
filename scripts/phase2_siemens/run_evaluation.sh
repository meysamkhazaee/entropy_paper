#!/bin/bash
set -u
# Umbrella repo root and experiment work dir (override with W=/abs/path).
R="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
W="${W:-$R/work/siemens}"
source "$R/efl/.venv/bin/activate"
cd "$R/efl"
for ALG in ${1:-legacy enhanced}; do
  if [ $ALG = legacy ]; then ROOT=$W/02-efl-basic; EV=$W/03-eval-basic; else ROOT=$W/02-efl-enhanced; EV=$W/03-eval-enhanced; fi
  for N in 1 2 3 4 5; do
    LOG=$W/logs/03-evaluate-$ALG-cpp-ngram-$N.log
    /usr/bin/time -f "WALL=%e s MAXRSS=%M KB" efl-benchmark evaluate \
      --instrumenter-work $W/01-instrumentation \
      --analysis-root $ROOT \
      --evaluation-root $EV/ngram-$N \
      --backends cpp --algorithm $ALG --max-ngram $N \
      --evaluation-cache refresh --no-progress --log-level INFO > $LOG 2>&1
    echo "EXIT=$?" >> $LOG
    echo "$(date +%T) eval done $ALG N=$N" >> $W/logs/03-progress.txt
  done
done
echo "ALLDONE ${1:-}" >> $W/logs/03-progress.txt
