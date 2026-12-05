#!/usr/bin/env bash
# Regenerate the 7 Siemens programs (132 versions) natively in efl-dataset-v3 with the Siemens instrumenter,
# using the same instrumented binaries and inputs as the v2 data that was converted to v3 (work/v3/siemens).
# replace runs with the toolwrap gcc/clang (hides POSIX-2008 getline), as in the v2 run.
set -euo pipefail
R=/home/meysam/workspace/codes/personal/entropy_paper
W=$R/work/siemens
S=$R/benchmarks_datasets/siemens_instrumenter
OUT=$R/work/siemens_v3/results
LOG=$R/work/siemens_v3/logs
mkdir -p $OUT $LOG
cd $S
/usr/bin/time -v -o $LOG/time-6programs.txt python3 run_test_scenarios.py \
  --repo printtokens,printtokens2,schedule,schedule2,tcas,totinfo --version all \
  --input-dir $W/input --siemens-dir $W/01-instrumentation/siemens --out-results $OUT -j 4 --skip-existing
PATH=$W/toolwrap:$PATH /usr/bin/time -v -o $LOG/time-replace.txt python3 run_test_scenarios.py --repo replace --version all \
  --input-dir $W/input --siemens-dir $W/01-instrumentation/siemens --out-results $OUT -j 4 --skip-existing
echo DONE
