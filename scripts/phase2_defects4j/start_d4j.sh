#!/usr/bin/env bash
# Start (or resume) the full Defects4J v1.2 run in the background, niced, under a 14 GB memory cap.
# Survives the terminal closing. Extra args go to run_d4j.py (e.g. --retry-failed).
R=/home/meysam/workspace/codes/personal/entropy_paper
W=$R/work/d4j
mkdir -p $W/logs
cd $R
setsid nohup systemd-run --user --scope --quiet -p MemoryMax=14G -p MemorySwapMax=2G \
  nice -n 10 python3 $R/scripts/phase2_defects4j/run_d4j.py --work $W --jobs 3 "$@" \
  >> $W/logs/driver.log 2>&1 < /dev/null &
echo "started pid $!"
