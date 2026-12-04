"""Parity: efl.ccd (streaming reader + detector) vs experiments/method on datasets. usage: parity_efl.py DATASET NPZ ..."""
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "efl/efl/python/src"))
from efl import ccd  # noqa: E402
import harness as H  # noqa: E402
import method as M  # noqa: E402

bad = 0
for d, f in zip(sys.argv[1::2], sys.argv[2::2]):
    spec = ccd.read_spectrum(d)
    bug = H.load(Path(f))
    for g, c, dec, tau in ((1.0, 1.0, "tau", 0.5), (1.5, 0.0, "ef1", 0.0), (1.0, 1.0, "tau", 0.8)):
        a_pred, a_p = ccd.detect(spec, ccd.CCDConfig(gamma=g, core=c, decision=dec, tau=tau))
        b_pred, b_p = M.predict(bug, M.Cfg(mode="rank", gamma=g, core=c, decision=dec, tau=tau))
        ok = np.array_equal(a_pred, b_pred) and np.allclose(a_p, b_p, atol=1e-9)
        bad += not ok
        print("OK " if ok else "BAD", d.split("results/")[-1], g, c, dec, tau, int(a_pred.sum()))
sys.exit(1 if bad else 0)
