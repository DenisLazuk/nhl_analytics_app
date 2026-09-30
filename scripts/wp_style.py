"""Washington Post–inspired style for channel posts and Sports.ru charts.

Matches the last Sports.ru piece (Texas expansion): cream paper, serif
headline, one blue, black for emphasis, source + «НХЛ в цифрах».
Canon for both Telegram and articles — not Economist red, not WSJ as a
separate system.
"""

from __future__ import annotations

import textwrap

import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import Rectangle

# Sampled from content/articles/figures/01_five_prices_three_types.png
WP_PAPER = "#F2EFE8"
WP_INK = "#1A1B19"
WP_BODY = "#3D3D3D"
WP_MUTED = "#6B6B6B"
WP_RULE = "#D4D0C8"
WP_GRID = "#E4E0D8"
WP_BLUE = "#0068B0"
WP_BLUE_SOFT = "#A8C0D8"
WP_BLACK = "#181818"


def apply_rc() -> None:
    plt.style.use("default")
    plt.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
            "font.serif": ["Georgia", "Times New Roman", "DejaVu Serif"],
            "text.color": WP_INK,
            "axes.labelcolor": WP_BODY,
            "xtick.color": WP_MUTED,
            "ytick.color": WP_MUTED,
            "axes.unicode_minus": False,
            "text.parse_math": False,
        }
    )


def ru_num(value: float, digits: int = 2) -> str:
    formatted = f"{value:,.{digits}f}"
    return formatted.replace(",", "\u00a0").replace(".", ",")


def ru_pct(value: float, digits: int = 1) -> str:
    return f"{ru_num(value, digits)}%"


def _serif_prop(size: float, weight: str = "normal"):
    return font_manager.FontProperties(family="serif", size=size, weight=weight)


def _sans_prop(size: float, weight: str = "normal"):
    return font_manager.FontProperties(family="sans-serif", size=size, weight=weight)


def draw_hairline(
    fig,
    y: float = 0.965,
    *,
    color: str = WP_RULE,
    height: float = 0.002,
    x0: float = 0.07,
    width: float = 0.86,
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
        0.93,
        0.035,
        text,
        fontproperties=_sans_prop(8),
        color=WP_MUTED,
        ha="right",
        va="bottom",
    )


def restyle_axes(ax, *, value_axis: str = "y") -> None:
    ax.set_facecolor(WP_PAPER)
    for spine in ("top", "right", "left"):
        ax.spines[spine].set_visible(False)
    ax.spines["bottom"].set_color(WP_RULE)
    ax.spines["bottom"].set_linewidth(0.7)
    ax.grid(
        axis=value_axis,
        linestyle="-",
        linewidth=0.6,
        color=WP_GRID,
        zorder=0,
    )
    other = "y" if value_axis == "x" else "x"
    ax.grid(axis=other, visible=False)
    ax.set_axisbelow(True)
    ax.tick_params(axis="x", labelsize=9, length=0, pad=6)
    ax.tick_params(axis="y", labelsize=9, length=0, pad=4)


def finish_figure(
    fig,
    *,
    title: str,
    subtitle: str | None = None,
    source: str,
    note: str | None = None,
    top: float = 0.78,
    bottom: float = 0.14,
    subtitle_y: float = 0.82,
    subtitle_size: float = 11,
    subtitle_weight: str = "normal",
    subtitle_color: str | None = None,
    subtitle_wrap: int = 78,
    note_width: int = 92,
) -> None:
    fig.patch.set_facecolor(WP_PAPER)
    draw_hairline(fig, y=0.97, color=WP_INK, height=0.0022, x0=0.07, width=0.86)
    fig.text(
        0.07,
        0.93,
        title,
        fontproperties=_serif_prop(26, "bold"),
        color=WP_INK,
        ha="left",
        va="top",
        linespacing=1.12,
    )
    if subtitle:
        fig.text(
            0.07,
            subtitle_y,
            textwrap.fill(subtitle, width=subtitle_wrap),
            fontproperties=_sans_prop(subtitle_size, subtitle_weight),
            color=subtitle_color or WP_MUTED,
            ha="left",
            va="top",
            linespacing=1.35,
        )
    if note:
        fig.text(
            0.07,
            0.075,
            textwrap.fill(note, width=note_width),
            fontproperties=_sans_prop(8.5),
            color=WP_BODY,
            ha="left",
            va="bottom",
        )
    fig.text(
        0.07,
        0.035,
        textwrap.fill(source, width=100),
        fontproperties=_sans_prop(8),
        color=WP_MUTED,
        ha="left",
        va="bottom",
    )
    draw_watermark(fig)
    fig.tight_layout(rect=[0.07, bottom, 0.94, top])
