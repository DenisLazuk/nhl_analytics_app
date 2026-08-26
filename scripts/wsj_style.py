"""WSJ-inspired matplotlib style for Telegram channel graphics (CH-11).

Editorial newspaper look: serif headlines, hairline rules, newsprint background,
restrained palette. Georgia + Arial on Windows; no proprietary WSJ fonts.
"""

from __future__ import annotations

import textwrap

import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import Rectangle

# Palette — ink on newsprint, one accent
WSJ_INK = "#1D1D1B"
WSJ_BODY = "#3D3D3D"
WSJ_MUTED = "#6E6E6E"
WSJ_RULE = "#C8C4BC"
WSJ_NEWSPRINT = "#F4F1EA"
WSJ_PAPER = "#FAF9F7"
WSJ_ACCENT = "#0274B6"
WSJ_ACCENT_SOFT = "#D6E8F5"
WSJ_GRID = "#E2DED6"

# Optional brand nod (watermark / thin rule only — not dominant)
CHANNEL_NAVY = "#0C2238"


def apply_rc() -> None:
    plt.style.use("default")
    plt.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
            "font.serif": ["Georgia", "Times New Roman", "DejaVu Serif"],
            "text.color": WSJ_INK,
            "axes.labelcolor": WSJ_BODY,
            "xtick.color": WSJ_MUTED,
            "ytick.color": WSJ_MUTED,
            "axes.unicode_minus": False,
            "text.parse_math": False,
        }
    )


def ru_num(value: float, digits: int = 2) -> str:
    formatted = f"{value:,.{digits}f}"
    return formatted.replace(",", "\u00a0").replace(".", ",")


def ru_pct(value: float, digits: int = 1) -> str:
    return f"{ru_num(value, digits)}%"


def restyle_axes(ax, *, value_axis: str = "x") -> None:
    ax.set_facecolor(WSJ_PAPER)
    for spine in ("top", "right", "left"):
        ax.spines[spine].set_visible(False)
    ax.spines["bottom"].set_color(WSJ_RULE)
    ax.spines["bottom"].set_linewidth(0.6)
    ax.grid(
        axis=value_axis,
        linestyle="-",
        linewidth=0.5,
        color=WSJ_GRID,
        zorder=0,
    )
    other = "y" if value_axis == "x" else "x"
    ax.grid(axis=other, visible=False)
    ax.set_axisbelow(True)
    ax.tick_params(axis="x", labelsize=9, length=0, pad=6)
    ax.tick_params(axis="y", labelsize=9, length=0, pad=4)


def _serif_prop(size: float, weight: str = "normal"):
    return font_manager.FontProperties(family="serif", size=size, weight=weight)


def _sans_prop(size: float, weight: str = "normal"):
    return font_manager.FontProperties(family="sans-serif", size=size, weight=weight)


def draw_hairline(
    fig,
    y: float = 0.965,
    *,
    color: str = WSJ_INK,
    height: float = 0.0015,
    x0: float = 0.04,
    width: float = 0.92,
) -> None:
    fig.patches.append(
        Rectangle(
            (x0, y),
            width,
            height,
            transform=fig.transFigure,
            facecolor=color,
            edgecolor="none",
            zorder=10,
            clip_on=False,
        )
    )


def draw_watermark(fig, text: str = "НХЛ в цифрах") -> None:
    fig.text(
        0.96,
        0.028,
        text,
        fontproperties=_sans_prop(7.5, "bold"),
        color=WSJ_MUTED,
        ha="right",
        va="bottom",
        alpha=0.85,
    )


def finish_figure(
    fig,
    *,
    kicker: str | None = None,
    title: str,
    subtitle: str | None = None,
    source: str,
    insight: str | None = None,
    top: float = 0.88,
    bottom: float = 0.12,
    watermark: bool = True,
) -> None:
    fig.patch.set_facecolor(WSJ_NEWSPRINT)
    draw_hairline(fig)

    y = 0.945
    if kicker:
        fig.text(
            0.04,
            y,
            kicker.upper(),
            fontproperties=_sans_prop(8, "bold"),
            color=WSJ_MUTED,
            ha="left",
            va="top",
            alpha=0.95,
        )
        y -= 0.028

    fig.text(
        0.04,
        y,
        title,
        fontproperties=_serif_prop(20, "bold"),
        color=WSJ_INK,
        ha="left",
        va="top",
        linespacing=1.15,
    )
    y -= 0.055

    if subtitle:
        fig.text(
            0.04,
            y,
            textwrap.fill(subtitle, width=72),
            fontproperties=_sans_prop(10.5),
            color=WSJ_BODY,
            ha="left",
            va="top",
            linespacing=1.35,
        )

    if insight:
        fig.text(
            0.04,
            0.058,
            textwrap.fill(insight, width=95),
            fontproperties=_sans_prop(9.5),
            color=WSJ_ACCENT,
            ha="left",
            va="bottom",
        )
        fig.text(
            0.04,
            0.028,
            textwrap.fill(source, width=105),
            fontproperties=_sans_prop(7.5),
            color=WSJ_MUTED,
            ha="left",
            va="bottom",
        )
    else:
        fig.text(
            0.04,
            0.032,
            textwrap.fill(source, width=105),
            fontproperties=_sans_prop(7.5),
            color=WSJ_MUTED,
            ha="left",
            va="bottom",
        )

    if watermark:
        draw_watermark(fig)

    fig.tight_layout(rect=[0.04, bottom, 0.96, top])
