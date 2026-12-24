#!/bin/bash
# TriCoCo on V3-new: one process per bug, 4 h limit, small bugs first; resumable (finished bugs are skipped)
cd "$(dirname "$0")"
export SOTA_ONLY=tricoco
find "$PWD/../../work/method/features_v3new" -name 'v*.npz' -printf '%s %p\n' | sort -n | cut -d' ' -f2- |
 xargs -P "${1:-3}" -I{} sh -c 'timeout 14400 ../../work/method/.venv/bin/python sota_run.py one "{}" || echo "{} FAILED rc=$?"'
echo ALLDONE
