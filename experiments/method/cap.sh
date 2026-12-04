#!/usr/bin/env bash
# Run a command inside the shared user slice efl_method.slice (total of all our jobs: 10 GB RAM, 1 GB swap,
# 6 CPUs), nice 10, single-threaded BLAS. Refuses to start while MemAvailable < 4 GB.
set -euo pipefail
systemctl --user set-property --runtime efl_method.slice MemoryMax=10G MemorySwapMax=1G CPUQuota=600%
while [ "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -lt 4194304 ]; do
  echo "cap.sh: MemAvailable < 4 GB, waiting" >&2; sleep 60
done
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMBA_NUM_THREADS=1
exec systemd-run --user --scope -q --slice=efl_method.slice nice -n 10 "$@"
