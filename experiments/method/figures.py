"""Figures for reports/phase5_method.md from results/<set>/cc_project.csv. usage: figures.py [set]"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

from final import PUBLISHED, PROJECTS  # noqa: E402

which = sys.argv[1] if len(sys.argv) > 1 else "test"
res = Path(__file__).resolve().parent / "results" / which
cp = pd.read_csv(res / "cc_project.csv")
methods = ["all_pass", "tech2", "cov_sim", "FPCC-F1"]
fig, axes = plt.subplots(1, 2, figsize=(11, 3.6), sharey=True)
for ax, metric, idx in ((axes[0], "F1", 2), (axes[1], "P", 0)):
    w = 0.13
    series = [(m, [cp[(cp.method == m) & (cp.project == p)][metric].iloc[0] for p in PROJECTS]) for m in methods]
    series += [(k, [v[p][idx] for p in PROJECTS]) for k, v in PUBLISHED.items()]
    for i, (m, ys) in enumerate(series):
        ax.bar([j + (i - len(series) / 2) * w for j in range(len(PROJECTS))], ys, w, label=m,
               hatch="//" if "published" in m else None, color=f"C{i}")
    ax.set_xticks(range(len(PROJECTS)), PROJECTS)
    ax.set_title(f"CC {metric}, pooled per project ({which} split)")
    ax.set_ylim(0, 1)
axes[0].legend(fontsize=7, ncol=2)
fig.tight_layout()
fig.savefig(res / "cc_project.png", dpi=150)
print(res / "cc_project.png")
