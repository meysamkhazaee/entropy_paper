#!/usr/bin/env bash
# Run a command inside the shared user slice efl_method.slice (total of all our jobs: EFL_MEM, default 20 GB RAM (coordinator allowed 20 GB after the D4J run), 1 GB swap,
# EFL_CPU default 12 CPUs), nice 10, single-threaded BLAS. Refuses to start while MemAvailable < 4 GB.
set -euo pipefail
systemctl --user set-property --runtime efl_method.slice MemoryMax=${EFL_MEM:-20G} MemorySwapMax=1G CPUQuota=${EFL_CPU:-1200%}
while [ "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -lt 4194304 ]; do
  echo "cap.sh: MemAvailable < 4 GB, waiting" >&2; sleep 60
done
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMBA_NUM_THREADS=1
exec systemd-run --user --scope -q --slice=efl_method.slice nice -n 10 "$@"
