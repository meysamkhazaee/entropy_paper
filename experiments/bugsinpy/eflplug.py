"""pytest plugin: status and ordered trace of every test. Runs in the container with the bug's own Python (3.6+) and pytest (3+).
One window per test: set-up, call and tear-down. Import-time code has no points (points.py)."""
import array
import gzip
import hashlib
import json
import os
import re
import sys
import threading
import time

import pytest

LOG = open(os.environ["EFL_LOG"], "a")
RAW = os.environ.get("EFL_RAW")                       # traced run when set
CAP = int(os.environ.get("EFL_CAP", "20000000"))
SKIP = set(json.loads(os.environ.get("EFL_SKIP", "[]")))
ROOT = os.environ.get("EFL_ROOT", "/src") + "/"
status = {}


def log(**k):
    LOG.write(json.dumps(k) + "\n")
    LOG.flush()


if RAW:
    import efltrace
    MAP = json.load(open(os.environ["EFL_MAP"]))      # {"width": 2|4, "tables": {file: {line: id}}}

    def resolve(name):
        p = os.path.realpath(name)
        t = MAP["tables"].get(p[len(ROOT):]) if p.startswith(ROOT) else None
        if not t:
            return None
        a = array.array("I", [0]) * (max(map(int, t)) + 1)
        for k, v in t.items():
            a[int(k)] = v
        return a.tobytes()

    efltrace.install(resolve)

    def thread_hook(frame, event, arg):
        efltrace.attach()
    threading.settrace(thread_hook)
    OUT = open(RAW, "ab")


def modules():
    r = set()
    for m in list(sys.modules.values()):
        f = getattr(m, "__file__", None)
        if isinstance(f, str):
            f = os.path.realpath(f)
            if f.startswith(ROOT) and f.endswith(".py"):
                r.add(f[len(ROOT):])
    log(modules=sorted(r))


@pytest.hookimpl(trylast=True)
def pytest_collection_modifyitems(items):
    seen = {}
    for i in items:                                   # a stable unique name, also for repeated parameter ids
        k = seen[i.nodeid] = seen.get(i.nodeid, -1) + 1
        i._efl = i.nodeid + ("" if not k else "#%d" % k)
    log(collected=[i._efl for i in items])
    modules()
    items[:] = [i for i in items if i._efl not in SKIP]


@pytest.hookimpl(hookwrapper=True, tryfirst=True)
def pytest_runtest_protocol(item):
    status.clear()
    log(start=item._efl)
    t = time.time()
    if RAW:
        efltrace.start(CAP)
    yield
    rec = {}
    if RAW:
        data, cut = efltrace.stop()
        a = array.array("I")
        a.frombytes(data)
        if MAP["width"] == 2:
            a = array.array("H", a)
        data = a.tobytes()
        off = OUT.tell()
        with gzip.GzipFile(fileobj=OUT, mode="wb", compresslevel=1, mtime=0) as z:
            z.write(data)
        OUT.flush()
        rec = dict(off=off, size=OUT.tell() - off, len=len(a), sha=hashlib.sha256(data).hexdigest(), cut=cut)
    log(end=item._efl, status=status.get("s", "U"), why=status.get("why", ""), sec=round(time.time() - t, 3), **rec)


def pytest_runtest_logreport(report):
    if report.outcome == "failed":
        status["s"] = "F"
        status.setdefault("why", re.sub(r"\s+", " ", str(report.longrepr))[-300:])
    elif status.get("s") != "F":
        if report.outcome == "skipped":
            status["s"] = "S"
        elif report.when == "call":
            status["s"] = "T"


def pytest_sessionfinish(session):
    modules()
    log(finished=True)
