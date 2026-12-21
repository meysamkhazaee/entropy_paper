#!/bin/bash
# in the container, with network: virtual environment of one bug in /env; /src is the buggy tree, /req.txt the cleaned requirements
set -x
export SETUPTOOLS_SCM_PRETEND_VERSION=$PRETEND PIP_DISABLE_PIP_VERSION_CHECK=1 PIP_NO_INPUT=1 PIP_DEFAULT_TIMEOUT=60
python -m venv /env && . /env/bin/activate || exit 1
pip install -q -U 'pip<22' 'setuptools<60' wheel
pip install -q --no-deps -r /req.txt || while read -r l; do [ -n "$l" ] && pip install -q --no-deps "$l"; done < /req.txt
for x in $EXTRA; do pip install -q "$x"; done
cd /src
pip install -q -e "/src$OPT" || pip install -q -e /src || pip install -q --no-deps -e /src || echo /src > /env/lib/python$V/site-packages/efl-src.pth
python -c 'import pytest,sys; sys.exit(int(pytest.__version__.split(".")[0]) < 3)' || pip install -q 'pytest<7'
python -c 'import mock' 2>/dev/null || pip install -q 'mock<5'
python -c 'import pytest_mock' 2>/dev/null || { python -c 'import pytest,sys; sys.exit(int(pytest.__version__.split(".")[0]) < 5)' && pip install -q --no-deps 'pytest-mock<3.7' || pip install -q --no-deps 'pytest-mock<2'; }
cd /tmp && cp /efl/efltrace.c . && gcc -O2 -shared -fPIC $(python3-config --includes) efltrace.c -o /env/lib/python$V/site-packages/efltrace.so
cp /efl/eflplug.py /env/lib/python$V/site-packages/
python -c 'import efltrace, eflplug' 2>&1 | grep -v EFL_LOG
python -m pytest --version && pip freeze > /env/freeze.txt && touch /env/ok
