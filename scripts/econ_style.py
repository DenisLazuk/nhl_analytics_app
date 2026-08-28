"""The Economist-like matplotlib style, matching Denis's telecom notebooks.

Palette and chrome (red top rule, left-aligned title, gray subtitle, blue
source line, no top/right spines, pale horizontal/value-axis grid) follow
78_all_opers_random_period_tier.ipynb. Helvetica is not on this Windows
machine; Arial is the stand-in and covers Cyrillic.
"""

from __future__ import annotations

import textwrap

import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

ECON_RED = "#E3120B"
ECON_DARK = "#333333"
ECON_GRAY = "#76797B"
ECON_GRID = "#DADADA"
ECON_BLUE = "#0D4F8B"
ECON_LIGHT_BLUE = "#7AB8D4"
ECON_AMBER = "#F0A22E"
ECON_MUTED = "#9AA0A6"


def apply_rc() -> None:
    plt.style.use("default")
    plt.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.sans-serif": ["Arial", "DejaVu Sans", "Helvetica"],
            "text.color": ECON_DARK,
            "axes.labelcolor": ECON_DARK,
            "xtick.color": ECON_GRAY,
            "ytick.color": ECON_GRAY,
            "axes.unicode_minus": False,
            "text.parse_math": False,
        }
    )


def ru_num(value: float, digits: int = 2) -> str:
    formatted = f"{value:,.{digits}f}"
    return formatted.replace(",", " ").replace(".", ",")


def ru_pct(value: float, digits: int = 2) -> str:
    return f"{ru_num(value, digits)}%"


def restyle_axes(ax, *, value_axis: str = "x") -> None:
    ax.set_facecolor("white")
    for spine in ("top", "right", "left"):
        ax.spines[spine].set_visible(False)
    ax.spines["bottom"].set_color(ECON_GRID)
    ax.spines["bottom"].set_linewidth(0.8)
    ax.grid(
        axis=value_axis,
        linestyle="-",
        linewidth=0.6,
        color=ECON_GRID,
        zorder=0,
    )
    other = "y" if value_axis == "x" else "x"
    ax.grid(axis=other, visible=False)
    ax.set_axisbelow(True)
    ax.tick_params(axis="x", labelsize=9, length=0)
    ax.tick_params(axis="y", labelsize=9, length=0)


def finish_figure(
    fig,
    *,
    title: str,
    subtitle: str,
    source: str,
    insight: str | None = None,
    subtitle_color: str | None = None,
    title_color: str | None = None,
    top: float = 0.86,
    bottom: float = 0.10,
) -> None:
    fig.patch.set_facecolor("white")
    fig.patches.append(
        Rectangle(
            (0, 0.97),
            1,
            0.03,
            transform=fig.transFigure,
            facecolor=ECON_RED,
            edgecolor="none",
            zorder=10,
            clip_on=False,
        )
    )
    fig.suptitle(
        title,
        x=0.02,
        y=0.95,
        fontsize=15,
        fontweight="bold",
        color=title_color or ECON_DARK,
        ha="left",
        va="top",
    )
    fig.text(
        0.02,
        0.905,
        textwrap.fill(subtitle, width=108),
        fontsize=11,
        color=subtitle_color or ECON_GRAY,
        ha="left",
        va="top",
    )
    if insight:
        fig.text(
            0.02,
            0.048,
            textwrap.fill(insight, width=118),
            fontsize=10,
            color=ECON_BLUE,
            ha="left",
            va="bottom",
        )
    if source:
        wrapped_source = textwrap.fill(source, width=118)
        source_y = 0.012 if insight else 0.02
        fig.text(0.02, source_y, wrapped_source, fontsize=8, color=ECON_BLUE, ha="left", va="bottom")
    fig.tight_layout(rect=[0, bottom, 1, top])
