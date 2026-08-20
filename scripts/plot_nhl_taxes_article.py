"""Render article graphics for ``content/articles/nhl-taxes/``.

The images use the Economist-inspired palette from ``econ_style.py`` but are
laid out specifically for an article feed: 1600 px wide, large Cyrillic text,
one point per image, and no paragraph-sized annotations inside the chart.

Run:
    python scripts/plot_nhl_taxes_article.py
"""

from __future__ import annotations

import sys
import textwrap
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import FancyBboxPatch, Rectangle

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_DIR = SCRIPT_DIR.parent
OUT_DIR = PROJECT_DIR / "content" / "articles" / "nhl-taxes" / "figures"
sys.path.insert(0, str(SCRIPT_DIR))

from econ_style import (  # noqa: E402
    ECON_AMBER,
    ECON_BLUE,
    ECON_DARK,
    ECON_GRAY,
    ECON_GRID,
    ECON_LIGHT_BLUE,
    ECON_RED,
    apply_rc,
    ru_num,
)

DPI = 200
LIGHT_FILL = "#EEEEEE"
LIGHT_BLUE_FILL = "#DCEBF3"


def _wrap(text: str, width: int) -> str:
    return textwrap.fill(text, width=width, break_long_words=False)


def _base_figure(
    *,
    height: float,
    title: str,
    subtitle: str,
    source: str,
    takeaway: str | None = None,
    subtitle_y: float = 0.885,
    takeaway_y: float = 0.066,
    source_y: float = 0.024,
) -> plt.Figure:
    fig = plt.figure(figsize=(8, height), facecolor="white")
    fig.add_artist(
        Rectangle(
            (0, 0.976),
            1,
            0.024,
            transform=fig.transFigure,
            facecolor=ECON_RED,
            edgecolor="none",
            clip_on=False,
            zorder=20,
        )
    )
    fig.text(
        0.055,
        0.935,
        title,
        ha="left",
        va="top",
        fontsize=19,
        fontweight="bold",
        color=ECON_DARK,
    )
    fig.text(
        0.055,
        subtitle_y,
        _wrap(subtitle, 88),
        ha="left",
        va="top",
        fontsize=11,
        color=ECON_GRAY,
        linespacing=1.25,
    )
    if takeaway:
        fig.text(
            0.055,
            takeaway_y,
            _wrap(takeaway, 88),
            ha="left",
            va="bottom",
            fontsize=10,
            fontweight="bold",
            color=ECON_BLUE,
            linespacing=1.25,
        )
    fig.text(
        0.055,
        source_y,
        _wrap(source, 125),
        ha="left",
        va="bottom",
        fontsize=7.5,
        color=ECON_GRAY,
        linespacing=1.2,
    )
    return fig


def _save(fig: plt.Figure, filename: str) -> Path:
    path = OUT_DIR / filename
    fig.savefig(
        path,
        dpi=DPI,
        facecolor="white",
        bbox_inches=None,
        pil_kwargs={"quality": 95, "optimize": True},
    )
    plt.close(fig)
    return path


def chart_viral_table() -> Path:
    """Show only the two parts of the viral table discussed in the article."""
    rows = [
        ("Торонто / Оттава", 53.09, ECON_RED),
        ("Монреаль", 52.99, ECON_RED),
        ("Виннипег", 52.95, ECON_RED),
        ("Ванкувер", 50.07, ECON_RED),
        ("Эдмонтон / Калгари", 47.60, ECON_RED),
        ("Сиэтл", 36.57, ECON_BLUE),
        ("Нэшвилл", 36.57, ECON_BLUE),
        ("Даллас", 36.57, ECON_BLUE),
        ("Вегас", 36.57, ECON_BLUE),
        ("Тампа-Бэй", 36.57, ECON_BLUE),
        ("Флорида", 36.57, ECON_BLUE),
    ]
    positions = np.array([11, 10, 9, 8, 7, 5, 4, 3, 2, 1, 0], dtype=float)

    fig = _base_figure(
        height=7.0,
        title="У «Торонто» — 53%, у «Тампы» — 37%?",
        subtitle="Ставка подоходного налога с $10 млн, % · промежуточные строки не показаны",
        takeaway="Шесть разных клубов получили ровно 36,57%, хотя их выездные календари различаются.",
        source="Источник значений: инфографика Cardinal Point.",
    )
    ax = fig.add_axes([0.25, 0.17, 0.69, 0.62])

    values = [value for _, value, _ in rows]
    colors = [color for _, _, color in rows]
    bars = ax.barh(positions, values, height=0.62, color=colors, zorder=3)

    ax.set_yticks(positions)
    ax.set_yticklabels([label for label, _, _ in rows], fontsize=10, color=ECON_DARK)
    ax.set_xlim(0, 58)
    ax.set_ylim(-0.8, 12.25)
    ax.set_xticks(np.arange(0, 51, 10))
    ax.set_xlabel("Эффективная ставка, %", fontsize=10, color=ECON_GRAY, labelpad=9)
    ax.grid(axis="x", color=ECON_GRID, linewidth=0.7, zorder=0)
    ax.set_axisbelow(True)
    for spine in ("top", "right", "left"):
        ax.spines[spine].set_visible(False)
    ax.spines["bottom"].set_color(ECON_GRID)
    ax.tick_params(axis="both", length=0, colors=ECON_GRAY, labelsize=9)

    ax.text(
        0,
        11.82,
        "КАНАДСКИЕ КЛУБЫ",
        fontsize=8.5,
        fontweight="bold",
        color=ECON_RED,
        va="bottom",
    )
    ax.text(
        0,
        5.82,
        "ШЕСТЬ ОДИНАКОВЫХ ЗНАЧЕНИЙ",
        fontsize=8.5,
        fontweight="bold",
        color=ECON_BLUE,
        va="bottom",
    )
    for bar, value in zip(bars, values):
        ax.text(
            value + 0.45,
            bar.get_y() + bar.get_height() / 2,
            f"{ru_num(value, 2)}%",
            ha="left",
            va="center",
            fontsize=9,
            fontweight="bold",
            color=ECON_DARK,
        )

    for tick in ax.get_yticklabels():
        if tick.get_text() in {"Торонто / Оттава", "Тампа-Бэй", "Флорида"}:
            tick.set_fontweight("bold")

    return _save(fig, "01_effective_rate_by_club_revised.jpeg")


def chart_irs_fingerprint() -> Path:
    """Explain the 36.57% match as a readable equation, not fake precision bars."""
    fig = _base_figure(
        height=4.6,
        title="36,57% почти точно повторяет расчёт IRS",
        subtitle="Федеральный налог США, 2025 · один человек · налогооблагаемый доход $10 млн",
        takeaway="После округления результаты совпадают: 36,57% похожи на федеральный расчёт, а не на полную декларацию.",
        source="Источник: налоговые ступени IRS за 2025 год. Расчёт: 3 657 020,25 / 10 000 000.",
        subtitle_y=0.860,
    )
    ax = fig.add_axes([0.055, 0.16, 0.89, 0.61])
    ax.set_axis_off()

    ax.text(
        0.205,
        0.77,
        "3 657 020,25 $",
        transform=ax.transAxes,
        ha="center",
        va="center",
        fontsize=24,
        fontweight="bold",
        color=ECON_DARK,
    )
    ax.plot(
        [0.05, 0.36],
        [0.62, 0.62],
        transform=ax.transAxes,
        color=ECON_DARK,
        linewidth=1.4,
        clip_on=False,
    )
    ax.text(
        0.205,
        0.47,
        "10 000 000 $",
        transform=ax.transAxes,
        ha="center",
        va="center",
        fontsize=17,
        color=ECON_GRAY,
    )
    ax.text(
        0.43,
        0.62,
        "=",
        transform=ax.transAxes,
        ha="center",
        va="center",
        fontsize=27,
        color=ECON_GRAY,
    )
    ax.text(
        0.62,
        0.62,
        "36,5702%",
        transform=ax.transAxes,
        ha="center",
        va="center",
        fontsize=31,
        fontweight="bold",
        color=ECON_BLUE,
    )

    badge = FancyBboxPatch(
        (0.76, 0.42),
        0.22,
        0.38,
        boxstyle="round,pad=0.012,rounding_size=0.018",
        transform=ax.transAxes,
        facecolor=LIGHT_BLUE_FILL,
        edgecolor="none",
    )
    ax.add_patch(badge)
    ax.text(
        0.87,
        0.68,
        "В ИНФОГРАФИКЕ",
        transform=ax.transAxes,
        ha="center",
        va="center",
        fontsize=8.5,
        fontweight="bold",
        color=ECON_BLUE,
    )
    ax.text(
        0.87,
        0.54,
        "36,57%",
        transform=ax.transAxes,
        ha="center",
        va="center",
        fontsize=23,
        fontweight="bold",
        color=ECON_BLUE,
    )
    ax.text(
        0.50,
        0.19,
        "федеральный налог ÷ налогооблагаемый доход",
        transform=ax.transAxes,
        ha="center",
        va="center",
        fontsize=10,
        color=ECON_GRAY,
    )

    return _save(fig, "03_what_3657_means.jpeg")


def chart_cardinal_point_case() -> Path:
    """Compare take-home and tax in Cardinal Point's more complete $5M case."""
    teams = ["«Флорида Пантерз»", "«Торонто Мэйпл Лифс»"]
    take_home = np.array([3.1, 2.4])
    taxes = np.array([1.9, 2.6])
    colors = [ECON_BLUE, ECON_RED]
    y = np.array([1, 0])

    fig = _base_figure(
        height=4.8,
        title="В более полном примере Флорида всё равно впереди",
        subtitle="Зарплата $5 млн: оценка Cardinal Point, млн долларов США",
        takeaway="По этой модели игрок во Флориде платит примерно на $700 тысяч меньше налогов за сезон.",
        source=(
            "Источник: Cardinal Point, «How NHL Players Are Taxed, and Why Florida Beats Toronto on Take-Home Pay» (2025). "
            "Значения приблизительные и зависят от допущений."
        ),
        subtitle_y=0.860,
        takeaway_y=0.082,
        source_y=0.014,
    )
    ax = fig.add_axes([0.25, 0.20, 0.68, 0.55])

    ax.barh(y, take_home, height=0.54, color=colors, zorder=3)
    ax.barh(
        y,
        taxes,
        left=take_home,
        height=0.54,
        color=LIGHT_FILL,
        edgecolor=ECON_GRID,
        linewidth=0.8,
        zorder=3,
    )
    ax.set_yticks(y)
    ax.set_yticklabels(teams, fontsize=10, color=ECON_DARK)
    ax.set_xlim(0, 5.35)
    ax.set_xticks(np.arange(0, 6, 1))
    ax.set_xticklabels([f"${value} млн" if value else "$0" for value in range(6)])
    ax.grid(axis="x", color=ECON_GRID, linewidth=0.7, zorder=0)
    ax.set_axisbelow(True)
    for spine in ("top", "right", "left"):
        ax.spines[spine].set_visible(False)
    ax.spines["bottom"].set_color(ECON_GRID)
    ax.tick_params(axis="both", length=0, labelsize=9, colors=ECON_GRAY)

    for index, (cash, tax) in enumerate(zip(take_home, taxes)):
        ypos = y[index]
        ax.text(
            cash / 2,
            ypos,
            f"игроку\n${ru_num(cash, 1)} млн",
            ha="center",
            va="center",
            fontsize=10,
            fontweight="bold",
            color="white",
            linespacing=1.2,
        )
        ax.text(
            cash + tax / 2,
            ypos,
            f"налог\n${ru_num(tax, 1)} млн",
            ha="center",
            va="center",
            fontsize=10,
            fontweight="bold",
            color=ECON_DARK,
            linespacing=1.2,
        )

    return _save(fig, "02_cardinalpoint_case_5m.jpeg")


def chart_matthews_case() -> Path:
    """Illustrate why a real player's rate cannot be inferred from the team logo."""
    total = 11.08
    signing_bonus = 10.18
    salary = 0.90

    fig = _base_figure(
        height=4.8,
        title="Почему у Мэттьюса не получается «ставка Торонто»",
        subtitle="Сезон-2026/27 · резидент Аризоны · $10,18 млн из $11,08 млн — подписной бонус",
        takeaway="39,9% — оценка, не настоящая декларация: важны резидентство и структура контракта.",
        source=(
            "Источник: Sound Of Hockey, 12.08.2026; структура выплат — Spotrac. "
            "Выплата $11,08 млн: подписной бонус $10,18 млн + зарплата $0,90 млн."
        ),
        subtitle_y=0.860,
        takeaway_y=0.082,
        source_y=0.014,
    )
    ax = fig.add_axes([0.08, 0.24, 0.60, 0.46])
    ax.barh([0], [signing_bonus], height=0.42, color=ECON_BLUE, zorder=3)
    ax.barh(
        [0],
        [salary],
        left=[signing_bonus],
        height=0.42,
        color=ECON_AMBER,
        zorder=3,
    )
    ax.set_xlim(0, total)
    ax.set_ylim(-0.65, 0.65)
    ax.set_yticks([])
    ax.set_xticks([0, 2, 4, 6, 8, 10, total])
    ax.set_xticklabels(["$0", "$2", "$4", "$6", "$8", "$10", "$11,08 млн"])
    ax.grid(axis="x", color=ECON_GRID, linewidth=0.7, zorder=0)
    ax.set_axisbelow(True)
    for spine in ("top", "right", "left"):
        ax.spines[spine].set_visible(False)
    ax.spines["bottom"].set_color(ECON_GRID)
    ax.tick_params(axis="x", length=0, labelsize=8.5, colors=ECON_GRAY)
    ax.text(
        signing_bonus / 2,
        0,
        "подписной бонус\n$10,18 млн",
        ha="center",
        va="center",
        fontsize=10,
        fontweight="bold",
        color="white",
        linespacing=1.2,
    )
    ax.text(
        signing_bonus + salary / 2,
        0,
        "$0,90",
        ha="center",
        va="center",
        fontsize=8,
        fontweight="bold",
        color=ECON_DARK,
    )
    ax.text(
        signing_bonus + salary / 2,
        -0.38,
        "зарплата",
        ha="center",
        va="center",
        fontsize=8.5,
        color=ECON_AMBER,
    )

    stat = fig.add_axes([0.72, 0.25, 0.22, 0.45])
    stat.set_axis_off()
    stat.add_patch(
        FancyBboxPatch(
            (0, 0.06),
            1,
            0.88,
            boxstyle="round,pad=0.018,rounding_size=0.025",
            transform=stat.transAxes,
            facecolor=LIGHT_BLUE_FILL,
            edgecolor="none",
        )
    )
    stat.text(
        0.5,
        0.67,
        "39,9%",
        ha="center",
        va="center",
        fontsize=30,
        fontweight="bold",
        color=ECON_BLUE,
    )
    stat.text(
        0.5,
        0.43,
        "оценка эффективной\nставки",
        ha="center",
        va="center",
        fontsize=9.5,
        color=ECON_DARK,
        linespacing=1.25,
    )
    stat.text(
        0.5,
        0.20,
        "Онтарио: 53,5% —\nверхняя предельная,\nэто другой показатель",
        ha="center",
        va="center",
        fontsize=7.8,
        color=ECON_GRAY,
        linespacing=1.25,
    )

    return _save(fig, "04_matthews_case_2026_27.jpeg")


def main() -> None:
    apply_rc()
    paths = [
        chart_viral_table(),
        chart_irs_fingerprint(),
        chart_cardinal_point_case(),
        chart_matthews_case(),
    ]
    for path in paths:
        print(path)


if __name__ == "__main__":
    main()
