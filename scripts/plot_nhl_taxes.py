"""Economist-style charts for the NHL tax article (ACQ-3).

Run (matplotlib needed; Anaconda on this machine already has it):

    python scripts/plot_nhl_taxes.py

Writes JPEGs to assets/tax_charts/. Numbers are the screenshot / IRS / Numbeo
figures used in «Черновик статьи — налоги НХЛ.md» — not a new tax model.
"""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Patch

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from econ_style import (  # noqa: E402
    ECON_AMBER,
    ECON_BLUE,
    ECON_DARK,
    ECON_GRAY,
    ECON_GRID,
    ECON_LIGHT_BLUE,
    ECON_MUTED,
    ECON_RED,
    apply_rc,
    finish_figure,
    restyle_axes,
    ru_num,
    ru_pct,
)

OUT_DIR = ROOT.parent / "assets" / "tax_charts"
SALARY = 10_000_000
USD_CAD = 1.386
MEDICARE_EXTRA_THRESHOLD = 200_000
MUSTANG_USD = 34_635
MUSTANG_CAD = 38_930

# Screenshot rates we actually read off the graphic (Cardinal Point via NHL Online).
# Minnesota is the one mid-table club where the hundredths were fuzzy on the jpg.
CLUBS = [
    # label, rate, group, highlight (channel top-6)
    ("Торонто", 53.09, "canada", True),
    ("Оттава", 53.09, "canada", False),
    ("Монреаль", 52.99, "canada", False),
    ("Виннипег", 52.95, "canada", False),
    ("Калифорния ×3", 50.63, "us_state", False),
    ("Рейнджерс", 50.09, "us_state", False),
    ("Ванкувер", 50.07, "canada", False),
    ("Эдмонтон", 47.60, "canada", False),
    ("Калгари", 47.60, "canada", False),
    ("Миннесота", 46.30, "us_state", True),
    ("Вашингтон", 42.32, "us_state", True),
    ("Чикаго", 41.52, "us_state", True),
    ("Питтсбург", 40.64, "us_state", True),
    ("Тампа-Бэй", 36.57, "us_none", True),
    ("Ещё 5 клубов с полки 36,57%", 36.57, "us_none", False),
]

GROUP_COLOR = {
    "canada": ECON_RED,
    "us_state": ECON_MUTED,
    "us_none": ECON_BLUE,
}

NUMBEO = [
    ("Нью-Йорк", 100.0, "us"),
    ("Майами", 85.1, "us_fl"),
    ("Лос-Анджелес", 84.5, "us"),
    ("Даллас", 75.3, "us"),
    ("Тампа", 69.4, "us_fl"),
    ("Ванкувер", 68.5, "canada"),
    ("Торонто", 65.6, "canada"),
    ("Эдмонтон", 63.0, "canada"),
    ("Монреаль", 58.3, "canada"),
    ("Москва", 51.7, "ru"),
]


def federal_income_tax_2025_single(income: float) -> float:
    """IRS 2025 ordinary brackets, filing status single."""
    brackets = [
        (11_925, 0.10),
        (48_475, 0.12),
        (103_350, 0.22),
        (197_300, 0.24),
        (250_525, 0.32),
        (626_350, 0.35),
        (income, 0.37),
    ]
    tax = 0.0
    prev = 0.0
    for hi, rate in brackets:
        cap = min(hi, income)
        if cap > prev:
            tax += (cap - prev) * rate
        prev = hi
        if income <= hi:
            break
    return tax


def medicare_employee(income: float) -> float:
    base = income * 0.0145
    extra = max(income - MEDICARE_EXTRA_THRESHOLD, 0) * 0.009
    return base + extra


def save(fig, name: str) -> Path:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUT_DIR / name
    fig.savefig(path, bbox_inches="tight", facecolor="white", dpi=200)
    plt.close(fig)
    return path


def chart_rates() -> Path:
    labels = [row[0] for row in CLUBS][::-1]
    rates = [row[1] for row in CLUBS][::-1]
    colors = [GROUP_COLOR[row[2]] for row in CLUBS][::-1]
    highlight = [row[3] for row in CLUBS][::-1]

    fig, ax = plt.subplots(figsize=(9.2, 8.2), facecolor="white")
    y = np.arange(len(labels))
    ax.barh(y, rates, color=colors, height=0.62, zorder=3)
    ax.set_yticks(y)
    ax.set_yticklabels(labels)
    for i, (rate, is_hi) in enumerate(zip(rates, highlight)):
        ax.text(
            rate + 0.45,
            i,
            ru_pct(rate, 2 if rate != 46.30 else 1),
            va="center",
            fontsize=8.5,
            color=ECON_DARK,
            fontweight="bold" if is_hi else "normal",
        )
        if is_hi:
            ax.get_yticklabels()[i].set_fontweight("bold")
            ax.get_yticklabels()[i].set_color(ECON_DARK)
    ax.axvline(36.57, color=ECON_BLUE, linestyle="--", linewidth=0.8, zorder=2)
    ax.axvline(53.53, color=ECON_RED, linestyle="--", linewidth=0.8, zorder=2)
    ax.set_xlim(0, 62)
    ax.set_xlabel("Эффективная ставка подоходного, %", fontsize=10, color=ECON_GRAY)
    restyle_axes(ax, value_axis="x")
    ax.text(
        36.57,
        -1.05,
        "36,57%  IRS",
        color=ECON_BLUE,
        fontsize=8,
        ha="center",
        va="top",
        clip_on=False,
    )
    ax.text(
        53.53,
        -1.05,
        "53,53%  Онтарио",
        color=ECON_RED,
        fontsize=8,
        ha="center",
        va="top",
        clip_on=False,
    )
    legend = [
        Patch(facecolor=ECON_RED, label="Канада"),
        Patch(facecolor=ECON_MUTED, label="США, есть налог штата"),
        Patch(facecolor=ECON_BLUE, label="США, нет налога штата"),
    ]
    ax.legend(
        handles=legend,
        loc="lower right",
        frameon=False,
        fontsize=8,
        labelcolor=ECON_GRAY,
    )
    finish_figure(
        fig,
        title="Торонто наверху, шесть штатов без подоходного — на одной полке",
        subtitle="Эффективная ставка подоходного с зарплаты $10 млн, % · выбранные клубы с картинки Cardinal Point",
        insight="Жирным — топ-6 канала. Полка 36,57% склеена до сотой доли: это формула IRS, не 32 календаря.",
        source="Источник: Cardinal Point via NHL Online / BetBoom. На полке вместе с Тампой: Флорида, Даллас, Вегас, Сиэтл и на картинке ещё «Койотс» (клуб уже в Юте). Пунктир 36,57% — федеральный подоходный США, 2025, single, $10 млн; 53,53% — верхняя совместная ставка Онтарио (PwC, 2026).",
        top=0.84,
        bottom=0.18,
    )
    return save(fig, "01_effective_rate_by_club.jpeg")


def chart_take_home() -> Path:
    rows = [
        ("Торонто\nкартинка 53,09%", 53.09, ECON_RED),
        ("Флорида\nкартинка 36,57%", 36.57, ECON_BLUE),
        ("Флорида\nближе к жизни ~41%", 41.00, ECON_LIGHT_BLUE),
    ]
    fig, ax = plt.subplots(figsize=(9.2, 5.4), facecolor="white")
    y = np.arange(len(rows))
    take = [(100 - r[1]) / 100 * SALARY / 1e6 for r in rows]
    tax = [r[1] / 100 * SALARY / 1e6 for r in rows]
    ax.barh(y, take, color=[r[2] for r in rows], height=0.55, zorder=3)
    ax.barh(
        y,
        tax,
        left=take,
        color="#EDEDED",
        edgecolor=ECON_GRID,
        height=0.55,
        zorder=3,
    )
    for i, (row, t, x) in enumerate(zip(rows, take, tax)):
        label_color = ECON_DARK if row[2] == ECON_LIGHT_BLUE else "white"
        ax.text(
            t / 2,
            i,
            f"{ru_num(t, 2)} млн $",
            ha="center",
            va="center",
            fontsize=9,
            color=label_color,
            fontweight="bold",
        )
        ax.text(t + x + 0.12, i, f"налог {ru_num(x, 2)} млн", va="center", fontsize=8, color=ECON_GRAY)
    ax.set_yticks(y)
    ax.set_yticklabels([r[0] for r in rows])
    ax.set_xlim(0, 11.2)
    ax.set_xlabel("Доллары США с контракта $10 млн", fontsize=10, color=ECON_GRAY)
    restyle_axes(ax, value_axis="x")
    ax.legend(
        handles=[
            Patch(facecolor=ECON_BLUE, label="На руки"),
            Patch(facecolor="#EDEDED", edgecolor=ECON_GRID, label="Подоходный (оценка)"),
        ],
        loc="lower right",
        frameon=False,
        fontsize=8,
        labelcolor=ECON_GRAY,
    )
    finish_figure(
        fig,
        title="На руки с $10 млн: разница есть, на картинке она больше, чем в жизни",
        subtitle="Цветной сегмент — деньги игрока. Третий ряд: федеральный + Medicare + оценка налога с выездных ≈ 41%",
        insight="Знак верный: Тампа всё равно оставляет больше. Величина на картинке завышена примерно на $0,4 млн.",
        source="Источник: ставки картинки Cardinal Point; «ближе к жизни» — 41% (середина вилки 40–42% из статьи). Не налоговый совет.",
        top=0.82,
        bottom=0.14,
    )
    return save(fig, "02_take_home_10m.jpeg")


def chart_florida_stack() -> Path:
    federal = federal_income_tax_2025_single(SALARY) / SALARY * 100
    med = medicare_employee(SALARY) / SALARY * 100
    target = 41.0
    jock = target - federal - med
    assert abs(federal - 36.5702) < 0.01, federal

    labels = ["Как на картинке", "Ближе к жизни"]
    fig, ax = plt.subplots(figsize=(9.2, 4.8), facecolor="white")
    y = np.arange(2)
    h = 0.48
    ax.barh(y[0], federal, color=ECON_BLUE, height=h, zorder=3)
    lefts = [0, federal, federal + med]
    widths = [federal, med, jock]
    colors = [ECON_BLUE, ECON_LIGHT_BLUE, ECON_AMBER]
    names = [
        f"Федеральный подоходный  {ru_pct(federal)}",
        f"Medicare  {ru_pct(med)}",
        f"Налог с выездных, оценка  {ru_pct(jock)}",
    ]
    for left, width, color in zip(lefts, widths, colors):
        ax.barh(y[1], width, left=left, color=color, height=h, zorder=3)
    ax.text(federal / 2, 0, ru_pct(federal), ha="center", va="center", color="white", fontsize=9, fontweight="bold")
    ax.text(target + 0.45, 1, ru_pct(target, 0), va="center", fontsize=9, color=ECON_DARK, fontweight="bold")
    ax.text(federal / 2, 1, ru_pct(federal), ha="center", va="center", color="white", fontsize=8, fontweight="bold")
    ax.set_yticks(y)
    ax.set_yticklabels(labels)
    ax.set_xlim(0, 50)
    ax.set_xlabel("Эффективная ставка, % от $10 млн", fontsize=10, color=ECON_GRAY)
    restyle_axes(ax, value_axis="x")
    ax.legend(
        handles=[Patch(facecolor=c, label=n) for c, n in zip(colors, names)],
        loc="lower right",
        frameon=False,
        fontsize=8,
        labelcolor=ECON_GRAY,
    )
    finish_figure(
        fig,
        title="Что не положили в 36,57%: медицина с зарплаты и выездные штаты",
        subtitle="Нижняя полка картинки = федеральный подоходный США, 2025, один человек, $10 млн. Без Medicare и без jock tax",
        insight="Для Флориды оба куска — добавка: своего налога штата нет, зачитывать некуда. Для Торонто верх таблицы уже почти полный.",
        source="Источник: скобки IRS 2025 (3 657 020 $ = 36,5702%); Medicare 1,45% + 0,9% свыше $200 тыс.; выездные подобраны так, чтобы сумма дала середину вилки 40–42%.",
        top=0.80,
        bottom=0.16,
    )
    return save(fig, "03_florida_missing_pieces.jpeg")


def chart_numbeo() -> Path:
    canada_rose = "#E85D75"
    usa_green = "#3A8F5C"
    color_map = {
        "us": usa_green,
        "us_fl": ECON_BLUE,
        "canada": canada_rose,
        "ru": ECON_AMBER,
    }
    labels = [r[0] for r in NUMBEO][::-1]
    values = [r[1] for r in NUMBEO][::-1]
    colors = [color_map[r[2]] for r in NUMBEO][::-1]
    fig, ax = plt.subplots(figsize=(9.2, 6.2), facecolor="white")
    y = np.arange(len(labels))
    ax.barh(y, values, color=colors, height=0.72, zorder=3)
    ax.set_yticks(y)
    ax.set_yticklabels(labels)
    ax.set_ylim(-0.55, len(labels) - 0.45)
    for i, v in enumerate(values):
        ax.text(v + 1.2, i, ru_num(v, 1), va="center", fontsize=8.5, color="black")
    ax.axvline(100, color=ECON_GRID, linestyle="--", linewidth=0.8, zorder=2)
    ax.set_xlim(0, 118)
    ax.set_xlabel("Индекс стоимости жизни, Нью-Йорк - самый дорогой город", fontsize=10, color="black")
    restyle_axes(ax, value_axis="x")
    ax.tick_params(colors="black")
    ax.legend(
        handles=[
            Patch(facecolor=canada_rose, label="Канада"),
            Patch(facecolor=ECON_BLUE, label="Флорида"),
            Patch(facecolor=usa_green, label="Другие США"),
            Patch(facecolor=ECON_AMBER, label="Москва"),
        ],
        loc="lower right",
        frameon=False,
        fontsize=8,
        labelcolor="black",
    )
    finish_figure(
        fig,
        title="По индексу среднего класса Торонто дешевле Тампы",
        subtitle="Numbeo Cost of Living Index, середина 2026. Кофе и однушка, не особняк и не школа для детей звезды НХЛ",
        insight=None,
        source="",
        subtitle_color="black",
        title_color="black",
        top=0.89,
        bottom=0.08,
    )
    pos = ax.get_position()
    ax.set_position([pos.x0, pos.y0, pos.width, 0.86 - pos.y0])
    path = save(fig, "04_numbeo_col.jpeg")
    article_path = ROOT.parent / "content" / "articles" / "nhl-taxes" / "figures" / "04_numbeo_col.jpeg"
    article_path.write_bytes(path.read_bytes())
    return article_path


def chart_mustang() -> Path:
    cad_at_spot = MUSTANG_CAD / USD_CAD
    rows = [
        ("США, ценник", MUSTANG_USD, ECON_BLUE),
        ("Канада, в долларах\nконтракта (курс 1,386)", cad_at_spot, ECON_RED),
    ]
    fig, ax = plt.subplots(figsize=(9.2, 4.6), facecolor="white")
    y = np.arange(len(rows))
    ax.barh(y, [r[1] for r in rows], color=[r[2] for r in rows], height=0.55, zorder=3)
    ax.set_yticks(y)
    ax.set_yticklabels([r[0] for r in rows])
    for i, r in enumerate(rows):
        ax.text(r[1] + 400, i, f"{ru_num(r[1], 0)} $", va="center", fontsize=9, color=ECON_DARK)
    ax.set_xlim(0, 42_000)
    ax.set_xlabel("Доллары США (ценник до налога с продаж / HST)", fontsize=10, color=ECON_GRAY)
    restyle_axes(ax, value_axis="x")
    finish_figure(
        fig,
        title="Машина в долларах контракта: канадский ценник сейчас не выше",
        subtitle=f"Ford Mustang EcoBoost как пример перевода. США {ru_num(MUSTANG_USD, 0)} $ · Канада {ru_num(MUSTANG_CAD, 0)} C$ · курс {ru_num(USD_CAD, 3)}. Это не Porsche звезды — способ тот же",
        insight="Игрок платит долларами США. Канадский ценник сначала в канадских, потом в доллары контракта. Сверху в Онтарио HST выше, чем налог с продаж во Флориде.",
        source="Источник: ценники KBB / driving.ca; курс ~1,386 (17.08.2026). Без sales tax / HST.",
        top=0.80,
        bottom=0.14,
    )
    return save(fig, "05_mustang_usd.jpeg")


def main() -> None:
    apply_rc()
    federal = federal_income_tax_2025_single(SALARY)
    print(f"IRS 2025 single $10M: {federal:,.2f} $ = {federal / SALARY * 100:.4f}%")
    paths = [
        chart_rates(),
        chart_take_home(),
        chart_florida_stack(),
        chart_numbeo(),
        chart_mustang(),
    ]
    for path in paths:
        print(path)


if __name__ == "__main__":
    main()
