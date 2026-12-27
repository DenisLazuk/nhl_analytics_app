"""CH-16: October 2026 results, three 1280 px cards in the channel style.

Frozen source: public journal export of 2026-11-06; see sources.md.
Rebuilds the cards from verified aggregates, without running the model or ETL.
"""

from __future__ import annotations

import sys
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

_SCRIPTS = Path(__file__).resolve().parent
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from wp_style import (  # noqa: E402
    WP_BLACK,
    WP_BLUE,
    WP_BLUE_SOFT,
    WP_BODY,
    WP_GRID,
    WP_INK,
    WP_MUTED,
    WP_PAPER,
    WP_RULE,
    apply_rc,
    ru_num,
)

ROOT = _SCRIPTS.parent
OUT_DIR = ROOT / "content" / "channel" / "сводка по модели" / "2026-10-quality"
W = H = 1280
DPI = 150
LEFT, RIGHT = 96, 1184
WIDTH = RIGHT - LEFT

HITS, GAMES = 132, 218
TOP_HITS, TOP_GAMES = 49, 76
BACKTEST_PCT, BACKTEST_GAMES = 59.4, 6559
CONFIDENCE = (
    ("Высокая", 14, 19, WP_BLACK),
    ("Средняя", 48, 84, WP_BLUE),
    ("Низкая", 70, 115, WP_BLUE_SOFT),
)


def pct(hits: int, games: int) -> str:
    number = (Decimal(hits) / Decimal(games) * 100).quantize(
        Decimal("0.1"), rounding=ROUND_HALF_UP
    )
    return str(number).replace(".", ",") + "%"


def text(fig, value, x, y, size, *, color=WP_INK, bold=False,
         serif=False, align="left"):
    return fig.text(
        x / W, 1 - y / H, value, ha=align, va="top",
        fontsize=size * 72 / DPI, fontfamily="Georgia" if serif else "Arial",
        fontweight="bold" if bold else "normal", color=color,
        linespacing=1.18,
    )


def rect(fig, x, y, width, height, color):
    fig.patches.append(Rectangle(
        (x / W, 1 - (y + height) / H), width / W, height / H,
        transform=fig.transFigure, facecolor=color, edgecolor="none",
        linewidth=0,
    ))


def base(title: str, subtitle: str, page: int):
    apply_rc()
    fig = plt.figure(figsize=(W / DPI, H / DPI), dpi=DPI, facecolor=WP_PAPER)
    rect(fig, LEFT, 64, WIDTH, 2, WP_INK)
    text(fig, "ПУБЛИЧНЫЙ ЖУРНАЛ · ОКТЯБРЬ 2026", LEFT, 94, 24,
         bold=True, color=WP_MUTED)
    text(fig, f"0{page} / 03", RIGHT, 94, 24, align="right", color=WP_MUTED)
    text(fig, title, LEFT, 157, 64, bold=True, serif=True)
    text(fig, subtitle, LEFT, 322, 30, color=WP_BODY)
    return fig


def footer(fig, *, backtest=True):
    rect(fig, LEFT, 1168, WIDTH, 1, WP_RULE)
    source = "Источник: публичный журнал, октябрь 2026."
    second = ("Бэктест: 5 сезонов, 6 559 матчей."
              if backtest else "Все 218 прогнозов записаны до матчей.")
    text(fig, source + "\n" + second, LEFT, 1190, 20, color=WP_MUTED)
    text(fig, "НХЛ в цифрах", RIGHT, 1218, 22, bold=True,
         color=WP_MUTED, align="right")


def save(fig, name):
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    boxes = [(item.get_text(), item.get_window_extent(renderer)) for item in fig.texts]
    for label, box in boxes:
        if box.x0 < 40 or box.y0 < 30 or box.x1 > W - 40 or box.y1 > H - 30:
            raise ValueError(f"Text outside safe margins: {label!r}: {box}")
    for i, (label, box) in enumerate(boxes):
        for other_label, other_box in boxes[i + 1:]:
            if box.overlaps(other_box):
                raise ValueError(f"Overlapping labels: {label!r} / {other_label!r}")
    target = OUT_DIR / name
    fig.savefig(target, dpi=DPI, format="jpeg", facecolor=WP_PAPER,
                edgecolor=WP_PAPER, bbox_inches=None, pad_inches=0,
                pil_kwargs={"quality": 94, "optimize": True, "subsampling": 0})
    plt.close(fig)
    return target


def card_rate():
    fig = base("Как модель показала\nсебя в октябре", "Прогнозы победителя, записанные до матчей", 1)
    text(fig, pct(HITS, GAMES), LEFT - 4, 375, 166, serif=True, bold=True, color=WP_BLUE)
    text(fig, "132 верных прогноза из 218 матчей", LEFT, 569, 36)
    rect(fig, LEFT, 655, WIDTH, 22, WP_GRID)
    rect(fig, LEFT, 655, WIDTH * HITS / GAMES, 22, WP_BLUE)
    text(fig, "132 попадания", LEFT, 699, 28, color=WP_BODY)
    text(fig, "86 ошибок", RIGHT, 699, 28, align="right", color=WP_BODY)
    rect(fig, LEFT, 785, WIDTH, 1, WP_RULE)
    for x, kicker, number, caption in (
        (LEFT, "НАША ШЕСТЁРКА", pct(TOP_HITS, TOP_GAMES), "49 из 76 матчей"),
        (684, "БЭКТЕСТ · 5 СЕЗОНОВ", ru_num(BACKTEST_PCT, 1) + "%", "6 559 матчей"),
    ):
        text(fig, kicker, x, 825, 24, bold=True, color=WP_MUTED)
        text(fig, number, x, 867, 67, bold=True, serif=True)
        text(fig, caption, x, 957, 29, color=WP_BODY)
    text(fig, "В журнале сохранены и попадания, и ошибки.", LEFT, 1062, 29, color=WP_BODY)
    footer(fig)
    return save(fig, "01-october-rate.jpg")


def row(fig, y, label, value, shown, caption, color):
    text(fig, label, LEFT, y, 35, bold=True)
    text(fig, shown, RIGHT, y - 5, 51, serif=True, bold=True,
         align="right", color=color if color != WP_BLUE_SOFT else WP_INK)
    text(fig, caption, LEFT, y + 53, 27, color=WP_MUTED)
    rect(fig, LEFT, y + 110, WIDTH, 22, WP_GRID)
    rect(fig, LEFT, y + 110, WIDTH * value / 100, 22, color)


def scale(fig):
    for value in (0, 25, 50, 75, 100):
        x = LEFT + WIDTH * value / 100
        text(fig, f"{value}%", x, 1006, 23, color=WP_MUTED,
             align="left" if value == 0 else "right" if value == 100 else "center")


def card_compare():
    fig = base("Октябрь чуть лучше\nбэктеста", "Доля верных прогнозов победителя", 2)
    rows = (
        ("Все матчи октября", HITS / GAMES * 100, pct(HITS, GAMES), "132 верных прогноза из 218", WP_BLUE),
        ("Наша шестёрка", TOP_HITS / TOP_GAMES * 100, pct(TOP_HITS, TOP_GAMES), "49 верных прогнозов из 76", WP_BLUE_SOFT),
        ("Бэктест", BACKTEST_PCT, ru_num(BACKTEST_PCT, 1) + "%", "6 559 матчей · средняя точность пяти сезонов", WP_BLACK),
    )
    for y, values in zip((426, 636, 846), rows, strict=True):
        row(fig, y, *values)
    scale(fig)
    text(fig, "В топ-6 входят 76 из 218 октябрьских матчей.", LEFT, 1080, 28, color=WP_BODY)
    footer(fig)
    return save(fig, "02-october-compare.jpg")


def card_confidence():
    fig = base("По степени\nуверенности", "Точность прогнозов в трёх группах", 3)
    for y, (label, hits, games, color) in zip((426, 636, 846), CONFIDENCE, strict=True):
        row(fig, y, label, hits / games * 100, pct(hits, games),
            f"{hits} верных прогнозов из {games}", color)
    scale(fig)
    text(fig, "Высокая — пока всего 19 матчей.\nСредняя на этом отрезке слабее низкой.",
         LEFT, 1058, 28, color=WP_BODY)
    footer(fig, backtest=False)
    return save(fig, "03-october-confidence.jpg")


def main():
    for path in (card_rate(), card_compare(), card_confidence()):
        print(path)


if __name__ == "__main__":
    main()
