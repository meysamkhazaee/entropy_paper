"""Shared matplotlib styling (static PNGs for the report)."""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm  # noqa: E402

SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
TEXT = "#191919"
TEXT2 = "#666666"
# diverging: blue = improvement (negative delta MFR), gray midpoint, red = worse
DIVERGING = LinearSegmentedColormap.from_list("bgr", ["#1757ac", "#84b9f3", "#efefef", "#f4a3a3", "#c62828"])

plt.rcParams.update({
    "font.size": 9,
    "axes.edgecolor": TEXT2,
    "axes.labelcolor": TEXT,
    "xtick.color": TEXT2,
    "ytick.color": TEXT2,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "figure.dpi": 110,
    "savefig.bbox": "tight",
})

__all__ = ["plt", "SERIES", "TEXT", "TEXT2", "DIVERGING", "TwoSlopeNorm"]
