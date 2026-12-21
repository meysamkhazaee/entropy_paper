#!/bin/bash
# TriCoCo and EVANS on BugsInPy: one process per bug, 4 h limit, small bugs first
cd /home/meysam/workspace/codes/personal/entropy_paper/experiments/method
find "$PWD/../../work/method/features_bugsinpy" -name 'v*.npz' -printf '%s %p\n' | sort -n | cut -d' ' -f2- |
 xargs -P 5 -I{} sh -c 'timeout 14400 ../../work/method/.venv/bin/python sota_run.py one "{}" || echo "{} FAILED rc=$?"'
echo ALLDONE
