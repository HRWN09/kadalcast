"""Shared plotting style (light mode, colour-blind-validated categorical order, recessive axes)."""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LinearSegmentedColormap, ListedColormap

# Categorical slots in fixed order (validated palette); never cycled.
C = {
    "blue": "#257de0",
    "orange": "#f47230",
    "aqua": "#00b894",
    "yellow": "#f2a600",
    "magenta": "#ee7fac",
    "green": "#008a17",
    "violet": "#6a4ce2",
    "red": "#ec4647",
}
TEXT = "#191919"
TEXT2 = "#666666"
GRID = "#e6e6e6"
LAND = "#d9d6cf"
NEUTRAL = "#9c9c9c"

MODEL_COLORS = {
    "KadalCast U-Net": C["blue"],
    "LightGBM": C["orange"],
    "Damped persistence": C["aqua"],
    "Persistence": C["yellow"],
    "Climatology": NEUTRAL,
}

# Diverging blue <-> red with a neutral grey midpoint (SST anomalies, trends).
DIVERGING = LinearSegmentedColormap.from_list(
    "kadal_div", ["#0e3d7e", "#2370cd", "#84b9f3", "#efefef", "#f5a3a3", "#e04848", "#8f1d1d"]
)
# Sequential single hue (red) for MHW probability / frequency.
SEQ_RED = LinearSegmentedColormap.from_list("kadal_red", ["#fdf0ef", "#f6b8b4", "#ec6f6b", "#c92a2a", "#7a1414"])
# Hobday categories: none, moderate, strong, severe, extreme (ordered ramp, single hue family).
CATEGORY_CMAP = ListedColormap(["#ffffff", "#f6c39b", "#f08a4b", "#c8471c", "#6e1f0b"])


def style():
    plt.rcParams.update(
        {
            "figure.dpi": 110,
            "savefig.dpi": 160,
            "savefig.bbox": "tight",
            "font.size": 10,
            "axes.edgecolor": GRID,
            "axes.labelcolor": TEXT2,
            "axes.titlesize": 12,
            "axes.titleweight": "bold",
            "axes.titlecolor": TEXT,
            "axes.titlelocation": "left",
            "axes.grid": True,
            "grid.color": GRID,
            "grid.linewidth": 0.8,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "xtick.color": TEXT2,
            "ytick.color": TEXT2,
            "lines.linewidth": 2.0,
            "legend.frameon": False,
        }
    )


def map_axes(ax, lons, lats, land):
    """Draw land in a neutral fill and set geographic extent/labels."""
    ax.set_facecolor("white")
    ax.contourf(lons, lats, land.astype(float), levels=[0.5, 1.5], colors=[LAND], zorder=3)
    ax.contour(lons, lats, land.astype(float), levels=[0.5], colors=["#8c887f"], linewidths=0.6, zorder=4)
    ax.set_xlim(lons.min(), lons.max())
    ax.set_ylim(lats.min(), lats.max())
    ax.set_aspect("equal")
    ax.grid(False)
    ax.set_xticks(np.arange(50, 80, 5))
    ax.set_yticks(np.arange(0, 30, 5))
    ax.set_xticklabels([f"{x}°E" for x in np.arange(50, 80, 5)])
    ax.set_yticklabels([f"{y}°N" for y in np.arange(0, 30, 5)])


def end_label(ax, x, y, text, color, dy=0.0):
    ax.annotate(text, (x, y), xytext=(6, dy), textcoords="offset points", color=TEXT, fontsize=9, va="center",
                ha="left")
    ax.plot([x], [y], "o", ms=5, color=color, mec="white", mew=1.5, zorder=5)
