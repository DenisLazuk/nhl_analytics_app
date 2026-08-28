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
    ECON_RED,
    apply_rc,
    restyle_axes,
    ru_num,
)

DPI = 200
LIGHT_FILL = "#EEEEEE"
LIGHT_BLUE_FILL = "#DCEBF3"


def _wrap(text: str, width: int) -> str:
    return textwrap.fill(text, width=width, break_long_words=False)


def _wrap_title(title: str, width: int) -> str:
    parts = title.split("\n")
    return "\n".join(_wrap(part, width) for part in parts)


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
    title_wrap: int = 50,
    title_ha: str = "left",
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
    wrapped_title = _wrap_title(title, title_wrap)
    title_line_count = wrapped_title.count("\n") + 1
    title_line_step = 0.051
    title_bottom = 0.935 - title_line_count * title_line_step
    effective_subtitle_y = min(subtitle_y, title_bottom - 0.030)
    title_x = 0.5 if title_ha == "center" else 0.055
    fig.text(
        title_x,
        0.935,
        wrapped_title,
        ha=title_ha,
        va="top",
        fontsize=19,
        fontweight="bold",
        color=ECON_DARK,
        linespacing=1.12,
    )
    if subtitle:
        fig.text(
            0.055,
            effective_subtitle_y,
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
    if source:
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


def _table_figure(
    *,
    filename: str,
    title: str,
    subtitle: str,
    source: str,
    headers: list[str],
    rows: list[list[str]],
    col_widths: list[float],
    highlight_rows: set[int] | None = None,
    height: float | None = None,
    row_scale: float = 2.2,
    header_fontsize: float = 8.5,
    cell_fontsize: float = 9.0,
) -> Path:
    """Render a Habr-friendly table image in the article style."""
    highlight_rows = highlight_rows or set()
    if height is None:
        height = 2.75 + len(rows) * 0.36

    fig = _base_figure(
        height=height,
        title=title,
        subtitle=subtitle,
        source=source,
        subtitle_y=0.868,
        source_y=0.030,
    )
    table_height = min(0.72, 0.20 + len(rows) * 0.075)
    ax = fig.add_axes([0.04, 0.12, 0.92, table_height])
    ax.axis("off")

    table = ax.table(
        cellText=rows,
        colLabels=headers,
        colWidths=col_widths,
        cellLoc="center",
        loc="center",
    )
    table.auto_set_font_size(False)
    table.set_fontsize(cell_fontsize)
    table.scale(1, row_scale)

    for col in range(len(headers)):
        cell = table[(0, col)]
        cell.set_facecolor(ECON_DARK)
        cell.set_text_props(color="white", fontweight="bold", fontsize=header_fontsize)
        cell.set_edgecolor(ECON_DARK)

    for row_idx in range(1, len(rows) + 1):
        highlight = (row_idx - 1) in highlight_rows
        for col in range(len(headers)):
            cell = table[(row_idx, col)]
            cell.set_facecolor(LIGHT_BLUE_FILL if highlight else "white")
            cell.set_edgecolor(ECON_GRID)
            cell.set_text_props(
                color=ECON_BLUE if highlight else ECON_DARK,
                fontweight="bold" if highlight else "normal",
                fontsize=cell_fontsize + (0.5 if highlight else 0),
            )

    return _save(fig, filename)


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


def chart_irs_years() -> Path:
    """Show how 36.57% fingerprints the 2025 tax year among neighbors."""
    years = ["2024", "2025", "2026"]
    rates = [36.5819, 36.5702, 36.5596]
    rounded = [36.58, 36.57, 36.56]
    colors = [ECON_GRAY, ECON_BLUE, ECON_GRAY]
    x = np.arange(len(years))

    fig = _base_figure(
        height=4.6,
        title="36,57% указывает на налоговый год 2025",
        subtitle="Федеральная эффективная ставка с $10 млн налогооблагаемого дохода, %",
        takeaway="После округления до сотых соседние годы дают 36,58% и 36,56% — не 36,57%.",
        source="Источник: налоговые ступени IRS. Расчёт по тем же допущениям, что и в §2.",
        subtitle_y=0.860,
    )
    ax = fig.add_axes([0.12, 0.18, 0.82, 0.58])
    bars = ax.bar(x, rates, width=0.55, color=colors, zorder=3)
    ax.set_xticks(x)
    ax.set_xticklabels(years, fontsize=10, color=ECON_DARK)
    ax.set_ylabel("Эффективная ставка, %", fontsize=10, color=ECON_GRAY, labelpad=9)
    ax.set_ylim(36.54, 36.60)
    ax.set_yticks(np.arange(36.54, 36.601, 0.02))
    ax.grid(axis="y", color=ECON_GRID, linewidth=0.7, zorder=0)
    ax.set_axisbelow(True)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    ax.spines["left"].set_color(ECON_GRID)
    ax.spines["bottom"].set_color(ECON_GRID)
    ax.tick_params(axis="both", length=0, colors=ECON_GRAY, labelsize=9)

    for index, (bar, exact, rnd) in enumerate(zip(bars, rates, rounded)):
        text_color = ECON_BLUE if colors[index] == ECON_BLUE else ECON_DARK
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 0.0012,
            f"{ru_num(exact, 4)}%\n→ {ru_num(rnd, 2)}%",
            ha="center",
            va="bottom",
            fontsize=9,
            fontweight="bold",
            color=text_color,
            linespacing=1.15,
        )

    ax.text(
        1,
        36.545,
        "год из инфографики",
        ha="center",
        va="bottom",
        fontsize=8.5,
        fontweight="bold",
        color=ECON_BLUE,
    )

    return _save(fig, "01_irs_year_fingerprint.jpeg")


def chart_irs_years_table() -> Path:
    """Tabular federal tax comparison for §3 (Habr-friendly table image)."""
    return _table_figure(
        filename="03_irs_years_table.jpeg",
        title="Федеральный налог по налоговым годам",
        subtitle="Один налогоплательщик · налогооблагаемый доход $10 млн",
        source="Источник: налоговые ступени IRS. Расчёт по тем же допущениям, что и в §2.",
        headers=[
            "Налоговый год",
            "Федеральный налог с $10 млн\nналогооблагаемого дохода",
            "Эффективная ставка",
        ],
        rows=[
            ["2024", "$3 658 187,75", "36,5819%"],
            ["2025", "$3 657 020,25", "36,5702%"],
            ["2026", "$3 655 957,25", "36,5596%"],
        ],
        col_widths=[0.20, 0.52, 0.24],
        highlight_rows={1},
        height=3.9,
        row_scale=2.35,
        header_fontsize=9.5,
        cell_fontsize=9.5,
    )


def chart_residual_by_club_table() -> Path:
    """Residual breakdown table for §4."""
    return _table_figure(
        filename="02_residual_by_club_table.jpeg",
        title="Остаток после федеральной компоненты",
        subtitle="Ставка из инфографики минус федеральная ставка 36,5702% · сезон 2025",
        source="Источник значений: инфографика Cardinal Point.",
        headers=[
            "Клуб / группа",
            "Ставка\nв картинке",
            "Минус федеральная\nставка 2025",
            "Остаток",
        ],
        rows=[
            ["Tampa Bay", "36,57%", "36,5702%", "~0,00 п.п."],
            ["Pittsburgh", "40,64%", "36,5702%", "4,07 п.п."],
            ["Chicago", "41,52%", "36,5702%", "4,95 п.п."],
            ["Washington", "42,32%", "36,5702%", "5,75 п.п."],
            ["Minnesota", "46,30%", "36,5702%", "9,73 п.п."],
            ["Rangers", "50,09%", "36,5702%", "13,52 п.п."],
            ["California ×3", "50,63%", "36,5702%", "14,06 п.п."],
        ],
        col_widths=[0.26, 0.20, 0.28, 0.18],
        highlight_rows={0},
        row_scale=2.05,
        header_fontsize=8.2,
        cell_fontsize=8.8,
    )


def chart_carolina_contracts_table() -> Path:
    """Carolina core extensions vs NC tax rate for §10."""
    return _table_figure(
        filename="03_carolina_contracts_table.jpeg",
        title="Продления ядра «Каролины» и ставка штата",
        subtitle="Значимые длинные контракты · ставка штата в год подписания",
        source="Источник: NC DOR; даты продлений — Spotrac / публичные отчёты.",
        headers=[
            "Игрок",
            "Продление",
            "Срок",
            "Ставка штата\nв год подписания",
        ],
        rows=[
            ["Андрей Свечников", "2021", "8 лет", "5,25%"],
            ["Себастьян Ахо", "2023", "8 лет", "4,75%"],
            ["Джордан Стаал", "2023", "4 года", "4,75%"],
            ["Сет Джарвис", "2024", "8 лет", "4,50%"],
            ["Джейкоб Славин", "2024", "8 лет", "4,50%"],
            ["Джордан Мартинук", "2024", "3 года", "4,50%"],
            ["Николай Элерс", "2025", "6 лет", "4,25%"],
            ["Кей-Андре Миллер", "2025", "8 лет", "4,25%"],
        ],
        col_widths=[0.34, 0.16, 0.18, 0.24],
        row_scale=1.95,
        header_fontsize=8.0,
        cell_fontsize=8.5,
    )


def chart_residual_analysis() -> Path:
    """Residuals after subtracting the federal 36.5702% component."""
    rows = [
        ("Тампа-Бэй", 0.00, ECON_BLUE),
        ("Питтсбург", 4.07, ECON_DARK),
        ("Чикаго", 4.95, ECON_DARK),
        ("Вашингтон", 5.75, ECON_DARK),
        ("Миннесота", 9.73, ECON_DARK),
        ("Рейнджерс", 13.52, ECON_DARK),
        ("Калифорния ×3", 14.06, ECON_RED),
    ]
    positions = np.arange(len(rows), dtype=float)

    fig = _base_figure(
        height=5.2,
        title="Остаток после федеральной ставки 36,5702%",
        subtitle="Ставка из инфографики минус федеральный компонент, п.п. · сезон 2025",
        takeaway="У «Тампы» остаток ≈ 0; у остальных — положительный слой, похожий на локальные налоги.",
        source="Источник значений: инфографика Cardinal Point. Остаток = ставка клуба − 36,5702%.",
    )
    ax = fig.add_axes([0.28, 0.17, 0.66, 0.60])

    values = [value for _, value, _ in rows]
    colors = [color for _, _, color in rows]
    bars = ax.barh(positions, values, height=0.62, color=colors, zorder=3)

    ax.set_yticks(positions)
    ax.set_yticklabels([label for label, _, _ in rows], fontsize=10, color=ECON_DARK)
    ax.set_xlim(0, 16.5)
    ax.set_xticks(np.arange(0, 17, 4))
    ax.set_xlabel("Остаток, п.п.", fontsize=10, color=ECON_GRAY, labelpad=9)
    ax.grid(axis="x", color=ECON_GRID, linewidth=0.7, zorder=0)
    ax.set_axisbelow(True)
    for spine in ("top", "right", "left"):
        ax.spines[spine].set_visible(False)
    ax.spines["bottom"].set_color(ECON_GRID)
    ax.tick_params(axis="both", length=0, colors=ECON_GRAY, labelsize=9)

    for bar, value in zip(bars, values):
        label = f"{ru_num(value, 2)}"
        if value < 0.05:
            label = "≈ 0"
        ax.text(
            value + 0.35,
            bar.get_y() + bar.get_height() / 2,
            label,
            ha="left",
            va="center",
            fontsize=9,
            fontweight="bold",
            color=ECON_DARK,
        )

    return _save(fig, "02_residual_analysis.jpeg")


def chart_carolina_contracts_tax() -> Path:
    """NC individual income tax rate vs long-term Carolina extensions."""
    years = np.array([2021, 2022, 2023, 2024, 2025, 2026], dtype=float)
    rates = np.array([5.25, 4.99, 4.75, 4.50, 4.25, 3.99])
    extensions = [
        (2021, "Свечников"),
        (2023, "Ахо, Стаал"),
        (2024, "Джарвис, Славин,\nМартинук"),
        (2025, "Элерс, Миллер"),
    ]

    fig = _base_figure(
        height=5.1,
        title="«Каролина» фиксировала ядро\nна фоне снижения ставки штата",
        subtitle="Ставка подоходного налога Северной Каролины, % · отметки — крупные продления",
        takeaway="Снижение ставки штата совпало с серией длинных контрактов, но это пока гипотеза, не доказательство.",
        source=(
            "Источник: ставки NC DOR; даты продлений — Spotrac / публичные отчёты. "
            "Кубок «Каролины» — 15.06.2026."
        ),
        subtitle_y=0.870,
        takeaway_y=0.078,
        source_y=0.014,
    )
    ax = fig.add_axes([0.10, 0.19, 0.82, 0.54])

    ax.plot(years, rates, color=ECON_BLUE, linewidth=2.4, marker="o", markersize=7, zorder=4)
    ax.fill_between(years, rates, 3.85, color=LIGHT_BLUE_FILL, zorder=1)
    ax.set_xlim(2020.6, 2026.5)
    ax.set_ylim(3.85, 5.45)
    ax.set_xticks(years)
    ax.set_xticklabels([str(int(year)) for year in years])
    ax.set_ylabel("Ставка NC, %", fontsize=10, color=ECON_GRAY, labelpad=9)
    ax.grid(axis="y", color=ECON_GRID, linewidth=0.7, zorder=0)
    ax.set_axisbelow(True)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    ax.spines["left"].set_color(ECON_GRID)
    ax.spines["bottom"].set_color(ECON_GRID)
    ax.tick_params(axis="both", length=0, colors=ECON_GRAY, labelsize=9)

    for year, rate in zip(years, rates):
        ax.text(
            year,
            rate + 0.06,
            f"{ru_num(rate, 2)}%",
            ha="center",
            va="bottom",
            fontsize=8.5,
            fontweight="bold",
            color=ECON_DARK,
        )

    marker_y = 5.38
    for year, label in extensions:
        ax.axvline(year, color=ECON_RED, linewidth=0.9, linestyle="--", alpha=0.55, zorder=2)
        ax.scatter([year], [marker_y], color=ECON_RED, s=36, zorder=5)
        ax.text(
            year,
            marker_y + 0.05,
            label,
            ha="center",
            va="bottom",
            fontsize=7.8,
            color=ECON_RED,
            linespacing=1.15,
        )

    return _save(fig, "03_carolina_contracts_tax.jpeg")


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


# Корзина Тавареса: Торонто vs Тампа (доллары контракта, курс 1,388).
# Дом и машина — покупка; шеф, дети, восстановление, налог на дом — за год.
# Середины диапазонов из текста статьи.
USD_CAD_BASKET = 1.388
TAVARES_ITEMS = [
    ("Дом", 3_200_000 / USD_CAD_BASKET / 1000, 1_650_000 / 1000),
    ("Шеф", (72 + 115) / 2, (88 + 113) / 2),
    ("Дети, трое", 3 * 36_600 / USD_CAD_BASKET / 1000, 3 * 24_180 / 1000),
    ("Восстановление", (16 + 24) / 2, (14 + 27) / 2),
    ("Mustang GT 5.0", 52_930 * 1.13 / USD_CAD_BASKET / 1000, 46_600 * 1.06 / 1000),
    ("Налог на дом", 3_200_000 * 0.00767311 / USD_CAD_BASKET / 1000, 1_650_000 * 19.8428 / 1_000_000),
]
TAVARES_ITEMS = [(name, int(t + 0.5), int(p + 0.5)) for name, t, p in TAVARES_ITEMS]


def _usd_k_label(thousands: float) -> str:
    if thousands >= 1000:
        return f"{ru_num(thousands / 1000, 2)} млн"
    return f"{ru_num(thousands, 0)} тыс."


def chart_tavares_basket_bars() -> Path:
    """Butterfly: Toronto left, Tampa right, totals at the bottom."""
    labels = [row[0] for row in TAVARES_ITEMS] + ["Итого"]
    tor = np.array([row[1] for row in TAVARES_ITEMS] + [sum(row[1] for row in TAVARES_ITEMS)])
    tamp = np.array([row[2] for row in TAVARES_ITEMS] + [sum(row[2] for row in TAVARES_ITEMS)])
    n = len(labels)
    y = np.arange(n - 1, -1, -1, dtype=float)

    fig = _base_figure(
        height=8.4,
        title="Корзина семьи: Торонто дороже из-за дома",
        subtitle="Доллары контракта, тыс. / млн · дом и машина — покупка, остальное — за год",
        takeaway="Без дома корзины близки. С домом Торонто заметно дороже. Ни то ни другое не съедает $700 тыс. налога.",
        source=(
            "Курс 1,388 (26.08.2026). Дом: 3,2 млн C$ vs $1,65 млн (HouseIndex / Redfin). "
            "Шеф: середина диапазонов вакансий. Дети: 3× Montcrest vs 3× Berkeley. "
            "Восстановление: 3 тренировки + физио/нед. Машина: GT 5.0 с HST 13% / FL ~6%. "
            "Налог на дом: Toronto 0,767311% × 3,2 млн C$; Tampa 19,8428 mill × $1,65 млн. Няня не включена."
        ),
        subtitle_y=0.872,
        takeaway_y=0.070,
        source_y=0.012,
        title_wrap=46,
    )
    ax = fig.add_axes([0.08, 0.16, 0.84, 0.64])
    restyle_axes(ax, value_axis="x")
    ax.grid(axis="x", visible=False)
    ax.axvline(0, color=ECON_DARK, linewidth=0.9, zorder=2)

    for idx, yi in enumerate(y):
        is_total = idx == n - 1
        height = 0.62 if is_total else 0.52
        ax.barh(yi, -tor[idx], height=height, color=ECON_RED, zorder=3)
        ax.barh(yi, tamp[idx], height=height, color=ECON_BLUE, zorder=3)

    xmax = max(float(tor.max()), float(tamp.max())) * 1.38
    ax.set_xlim(-xmax, xmax)
    ax.set_yticks(y)
    ax.set_yticklabels(labels, fontsize=10, color=ECON_DARK)
    ax.tick_params(axis="x", labelbottom=False, length=0)
    ax.spines["bottom"].set_visible(False)

    fig.text(0.29, 0.805, "Торонто", ha="center", va="bottom", fontsize=12, fontweight="bold", color=ECON_RED)
    fig.text(0.71, 0.805, "Тампа", ha="center", va="bottom", fontsize=12, fontweight="bold", color=ECON_BLUE)

    pad = xmax * 0.02
    for idx, yi in enumerate(y):
        t_val = tor[idx]
        p_val = tamp[idx]
        weight = "bold" if idx == n - 1 else "normal"
        ax.text(
            -t_val - pad,
            yi,
            _usd_k_label(t_val),
            ha="right",
            va="center",
            fontsize=8.5,
            fontweight=weight,
            color=ECON_DARK,
        )
        ax.text(
            p_val + pad,
            yi,
            _usd_k_label(p_val),
            ha="left",
            va="center",
            fontsize=8.5,
            fontweight=weight,
            color=ECON_DARK,
        )

    ax.axhline(0.5, color=ECON_GRID, linewidth=1.0, zorder=1)
    return _save(fig, "06_tavares_basket_bars.jpeg")


def chart_tavares_basket_no_house() -> Path:
    """Same basket without the house purchase."""
    items = [row for row in TAVARES_ITEMS if row[0] != "Дом"]
    tor_total = sum(row[1] for row in items)
    tamp_total = sum(row[2] for row in items)
    rows = []
    for name, t_val, p_val in items:
        delta = p_val - t_val
        sign = "+" if delta > 0 else "−"
        rows.append(
            [
                name,
                _usd_k_label(t_val),
                _usd_k_label(p_val),
                f"{sign}{ru_num(abs(delta), 0)} тыс.",
            ]
        )
    delta_total = tamp_total - tor_total
    sign = "+" if delta_total > 0 else "−"
    rows.append(
        [
            "Итого без дома",
            _usd_k_label(tor_total),
            _usd_k_label(tamp_total),
            f"{sign}{ru_num(abs(delta_total), 0)} тыс.",
        ]
    )
    return _table_figure(
        filename="06_tavares_basket_no_house.jpeg",
        title="Без дома корзины почти одинаковые",
        subtitle="Доллары контракта · шеф, дети, восстановление, машина, налог на дом",
        source=(
            "Те же допущения, что на графике с домом. Δ = Тампа − Торонто. "
            "Плюс значит в Тампе дороже. $700 тыс. налоговой дельты здесь нет."
        ),
        headers=["Статья", "Торонто", "Тампа", "Δ"],
        rows=rows,
        col_widths=[0.34, 0.22, 0.22, 0.22],
        highlight_rows={len(rows) - 1},
        height=5.1,
        row_scale=2.35,
        header_fontsize=9.0,
        cell_fontsize=9.5,
    )


def _annual_k_label(thousands: float) -> str:
    digits = 0 if abs(thousands - round(thousands)) < 0.05 else 1
    return f"{ru_num(thousands, digits)} тыс."


def chart_tavares_annual_final() -> Path:
    """Annual basket from tavares_toronto_vs_tampa_final.md: butterfly, totals at bottom."""
    toronto_pink = "#E85D75"
    items = [
        ("Школы", 56.9, 52.4),
        ("Няня", 31.3, 43.1),
        ("Машина", 43.0, 49.0),
        ("Шеф", 115.0, 113.0),
        ("Налог", 20.0, 33.0),
        ("Страховка", 6.5, 14.0),
    ]
    labels = [row[0] for row in items] + ["Итого"]
    tor = np.array([row[1] for row in items] + [272.7])
    tamp = np.array([row[2] for row in items] + [304.5])
    n = len(labels)
    y = np.arange(n - 1, -1, -1, dtype=float)

    fig = _base_figure(
        height=7.4,
        title="В Тампе жизнь немного дороже",
        subtitle="",
        takeaway=None,
        source="",
        title_wrap=46,
        title_ha="center",
    )
    ax = fig.add_axes([0.18, 0.08, 0.74, 0.74])
    restyle_axes(ax, value_axis="x")
    ax.grid(axis="x", visible=False)
    ax.axvline(0, color="black", linewidth=0.9, zorder=2)

    for idx, yi in enumerate(y):
        height = 0.58 if idx == n - 1 else 0.48
        ax.barh(yi, -tor[idx], height=height, color=toronto_pink, zorder=3)
        ax.barh(yi, tamp[idx], height=height, color=ECON_BLUE, zorder=3)

    xmax = max(float(tor.max()), float(tamp.max())) * 1.55
    left_lim = xmax * 0.82
    right_lim = xmax * 1.18
    ax.set_xlim(-left_lim, right_lim)
    ax.set_yticks(y)
    ax.set_yticklabels(labels, fontsize=11, color="black")
    ax.tick_params(axis="x", labelbottom=False, length=0)
    ax.tick_params(axis="y", length=0, pad=12)
    ax.spines["bottom"].set_visible(False)

    pos = ax.get_position()
    zero_frac = left_lim / (left_lim + right_lim)
    fig.text(
        pos.x0 + pos.width * zero_frac * 0.5,
        0.84,
        "Торонто",
        ha="center",
        va="bottom",
        fontsize=13,
        fontweight="bold",
        color=toronto_pink,
    )
    fig.text(
        pos.x0 + pos.width * (zero_frac + (1 - zero_frac) * 0.5),
        0.84,
        "Тампа",
        ha="center",
        va="bottom",
        fontsize=13,
        fontweight="bold",
        color=ECON_BLUE,
    )

    pad = xmax * 0.02
    for idx, yi in enumerate(y):
        weight = "bold" if idx == n - 1 else "normal"
        ax.text(
            -tor[idx] - pad,
            yi,
            _annual_k_label(tor[idx]),
            ha="right",
            va="center",
            fontsize=9,
            fontweight=weight,
            color=toronto_pink,
            clip_on=False,
        )
        ax.text(
            tamp[idx] + pad,
            yi,
            _annual_k_label(tamp[idx]),
            ha="left",
            va="center",
            fontsize=9,
            fontweight=weight,
            color=ECON_BLUE,
            clip_on=False,
        )

    ax.axhline(0.5, color=ECON_GRID, linewidth=1.0, zorder=1)
    return _save(fig, "07_tavares_annual.jpeg")


def chart_tavares_purchase_final() -> Path:
    """Purchase rows from the final article: car and house, not annual spend."""
    rows = [
        ["Mustang GT 5.0", "43 тыс.", "49 тыс.", "+6 тыс."],
        ["Дом, ориентир", "3,60 млн", "1,70 млн", "−1,90 млн"],
    ]
    return _table_figure(
        filename="07_tavares_purchase.jpeg",
        title="Покупка - не расход за год",
        subtitle="USD · машину и дом не складываем с годовой корзиной",
        source="Те же дома и Mustang, что в тексте. Δ = Тампа − Торонто. Плюс значит в Тампе дороже.",
        headers=["Статья", "Торонто", "Тампа", "Δ"],
        rows=rows,
        col_widths=[0.34, 0.22, 0.22, 0.22],
        height=4.2,
        row_scale=2.6,
        header_fontsize=9.5,
        cell_fontsize=10.5,
    )


def main() -> None:
    apply_rc()
    paths = [
        chart_viral_table(),
        chart_irs_fingerprint(),
        chart_irs_years(),
        chart_irs_years_table(),
        chart_residual_by_club_table(),
        chart_residual_analysis(),
        chart_cardinal_point_case(),
        chart_carolina_contracts_table(),
        chart_carolina_contracts_tax(),
        chart_matthews_case(),
        chart_tavares_basket_bars(),
        chart_tavares_basket_no_house(),
        chart_tavares_annual_final(),
        chart_tavares_purchase_final(),
    ]
    for path in paths:
        print(path)


if __name__ == "__main__":
    main()
