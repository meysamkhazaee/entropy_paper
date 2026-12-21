"""Runs in the container: every listed test file in its own pytest process, with a limit per test and per phase.
usage: run_tests.py CONFIG.json   {files, out, trace, map, test_timeout, budget}"""
import json
import os
import signal
import subprocess
import sys
import time

C = json.load(open(sys.argv[1]))
os.makedirs(C["out"], exist_ok=True)
t_end = time.time() + C["budget"]


def read(p):
    r = []
    if os.path.exists(p):
        for l in open(p):
            try:
                r.append(json.loads(l))
            except ValueError:
                pass
    return r


for i, f in enumerate(C["files"]):
    base = "%s/%04d" % (C["out"], i)
    log = base + ".log"
    with open(base + ".file", "w") as fh:
        fh.write(f)
    for attempt in range(40):
        R = read(log)
        done = [r["end"] for r in R if "end" in r]
        if any("finished" in r for r in R) or time.time() > t_end:
            break
        env = dict(os.environ, EFL_LOG=log, EFL_SKIP=json.dumps(done))
        if C["trace"]:
            env.update(EFL_RAW=base + ".raw", EFL_MAP=C["map"])
        tail = open(base + ".txt", "ab")
        p = subprocess.Popen([sys.executable, "-m", "pytest", "-p", "eflplug", "-p", "no:cacheprovider", "-o", "addopts=-q", "-q", "--tb=line", f],
                             env=env, stdout=tail, stderr=tail, stdin=subprocess.DEVNULL, preexec_fn=os.setsid)
        why, size, t0 = "exit", -1, time.time()
        while p.poll() is None:
            time.sleep(0.1)
            s = os.path.getsize(log) if os.path.exists(log) else 0
            if s != size:
                size, t0 = s, time.time()
            if time.time() - t0 > C["test_timeout"] or time.time() > t_end:
                why = "timeout"
                break
        try:
            os.killpg(p.pid, signal.SIGKILL)          # also stray child processes
        except OSError:
            pass
        p.wait()
        tail.close()
        R = read(log)
        if any("finished" in r for r in R):
            break
        open_ = [r["start"] for r in R if "start" in r][-1:]
        ended = {r["end"] for r in R if "end" in r}
        if open_ and open_[0] not in ended:           # the test that hung or killed the process
            with open(log, "a") as fh:
                fh.write("\n" + json.dumps(dict(end=open_[0], status="U", why=why)) + "\n")
        else:                                         # failed before or between tests: no point in trying again
            with open(log, "a") as fh:
                fh.write("\n" + json.dumps(dict(broken=why, code=p.returncode)) + "\n")
            break
