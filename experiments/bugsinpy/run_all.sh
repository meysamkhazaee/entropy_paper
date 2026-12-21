#!/bin/bash
# all bugs, resumable; environments that could not be built (network) get a second try
cd "$(dirname "$0")/../.."
PY=work/method/.venv/bin/python
$PY -u experiments/bugsinpy/pipeline.py all 7
until [ -f work/bugsinpy/repos/ansible.ok ]; do sleep 20; done
grep -l 'environment could not\|commit not' work/bugsinpy/bugs/*/*/failed.txt 2>/dev/null | xargs -r rm --
$PY -u experiments/bugsinpy/pipeline.py all 6
$PY experiments/bugsinpy/pipeline.py status
