#!/bin/bash
# lxr.sh SECONDS NAME...: wait up to SECONDS for the logs, then print them
cd "$(dirname "$0")/../../work/method/lfpx"; t=$1; shift; e=$((SECONDS+t))
for n in "$@"; do while [ ! -f "log_$n.txt" ] && [ $SECONDS -lt $e ]; do sleep 1; done; [ -f "log_$n.txt" ] && tail -4 "log_$n.txt" || echo "$n running"; done
