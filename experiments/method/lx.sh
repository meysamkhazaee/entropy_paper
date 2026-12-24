#!/bin/bash
# lx.sh SCRIPT JOBS NAME...: queue development variants in one background unit of the capped slice; output: work/method/lfpx/log_NAME.txt
s=$1; j=$2; shift 2; cd "$(dirname "$0")"; O=$PWD/../../work/method/lfpx
rm -f "${@/#/$O/log_}" ; for n in "$@"; do rm -f "$O/log_$n.txt"; done
systemd-run --user -q --unit="lxq-$(date +%s%N)" --slice=efl_method.slice -p MemoryMax=14G -p WorkingDirectory="$PWD" -E OMP_NUM_THREADS=2 -E OPENBLAS_NUM_THREADS=2 \
  bash -c 'j=$1; s=$2; O=$3; shift 3; printf "%s\n" "$@" | xargs -P $j -I{} sh -c "../../work/method/.venv/bin/python $s \"{}\" > \"$O/.{}\" 2>&1; mv \"$O/.{}\" \"$O/log_{}.txt\""' _ "$j" "$s" "$O" "$@"
