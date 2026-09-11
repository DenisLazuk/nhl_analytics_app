"""Charts for Sports.ru draft: star AAVs vs Stanley Cup and needed cap.

Washington Post / last Sports.ru article style (`wp_style.py`).

    python scripts/plot_stars_10m_cup.py

Output: content/articles/figures/00_feed_cover.png
        content/articles/figures/00_feed_cover_players.jpg
        content/articles/figures/cover_src/  (Wikimedia portraits)
        content/articles/figures/08_cap_vs_10m.png
        content/articles/figures/09_champions_top_aav.png
        content/articles/figures/10_cap_needed_stars.png
        content/articles/figures/11_hughes_aav.png
"""

from __future__ import annotations

import sys
import urllib.request
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

_SCRIPTS = Path(__file__).resolve().parent
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from wp_style import (  # noqa: E402
    WP_BLACK,
    WP_BLUE,
    WP_BLUE_SOFT,
    WP_INK,
    WP_PAPER,
    _sans_prop,
    _serif_prop,
    apply_rc,
    finish_figure,
    restyle_axes,
    ru_num,
    ru_pct,
)

OUT = Path(__file__).resolve().parent.parent / "content" / "articles" / "figures"
COVER_SRC = OUT / "cover_src"
COVER_SIZE = 1680
WIKIMEDIA_FILES = {
    # Real game photos, CC BY-SA. Do not swap for Getty/NHL.com stills.
    "mcdavid.jpg": "Connor_McDavid_of_the_Edmonton_Oilers_(cropped).jpg",
    "kaprizov.jpg": "Kirill_Kaprizov_(cropped)_2023.jpg",
    "hughes.jpg": "Quinn_Hughes_2026-01-08.jpg",
}

# CapWages / PuckPedia upper limit, $ millions. Year = end of season (2006 = 2005-06).
# 2027 = 2026-27, NHL/NHLPA upper limit $104M.
CAP_BY_SEASON = [
    (2006, 39.0),
    (2007, 44.0),
    (2008, 50.3),
    (2009, 56.7),
    (2010, 56.8),
    (2011, 59.4),
    (2012, 64.3),
    (2013, 60.0),
    (2014, 64.3),
    (2015, 69.0),
    (2016, 71.4),
    (2017, 73.0),
    (2018, 75.0),
    (2019, 79.5),
    (2020, 81.5),
    (2021, 81.5),
    (2022, 81.5),
    (2023, 82.5),
    (2024, 83.5),
    (2025, 88.0),
    (2026, 95.5),
    (2027, 104.0),
]


def _ensure_cover_sources() -> None:
    COVER_SRC.mkdir(parents=True, exist_ok=True)
    opener = urllib.request.build_opener()
    opener.addheaders = [
        ("User-Agent", "NHL-Analytics-App/1.0 (editorial cover; Wikimedia Commons)")
    ]
    urllib.request.install_opener(opener)
    for local_name, commons_name in WIKIMEDIA_FILES.items():
        dest = COVER_SRC / local_name
        if dest.exists() and dest.stat().st_size > 50_000:
            continue
        url = "https://commons.wikimedia.org/wiki/Special:FilePath/" + commons_name
        urllib.request.urlretrieve(url, dest)


def _cover_fit(
    im: Image.Image,
    width: int,
    height: int,
    fx: float,
    fy: float,
    *,
    out_fx: float = 0.5,
    out_fy: float = 0.26,
) -> Image.Image:
    """Scale to fill the box; pin source focus to an output point (title sits below)."""
    scale = max(width / im.width, height / im.height)
    new_w = max(width, int(im.width * scale + 0.5))
    new_h = max(height, int(im.height * scale + 0.5))
    im = im.resize((new_w, new_h), Image.Resampling.LANCZOS)
    left = int(fx * new_w - out_fx * width)
    top = int(fy * new_h - out_fy * height)
    left = max(0, min(left, new_w - width))
    top = max(0, min(top, new_h - height))
    return im.crop((left, top, left + width, top + height))


def compose_feed_cover_players() -> Path:
    """Three real Wikimedia portraits as a square triptych (no generated faces)."""
    _ensure_cover_sources()
    size = COVER_SIZE
    gap = 5
    panel_w = (size - 2 * gap) // 3
    leftover = size - (panel_w * 3 + gap * 2)
    widths = [panel_w, panel_w, panel_w + leftover]

    # Source crops cut teammates / empty ice. fx/fy = face in that crop.
    specs = [
        ("mcdavid.jpg", (520, 0, 1420, 1580), 0.48, 0.18, 0.50, 0.28),
        ("kaprizov.jpg", (500, 0, 2067, 2211), 0.42, 0.33, 0.54, 0.34),
        ("hughes.jpg", (40, 0, 1020, 1380), 0.50, 0.24, 0.50, 0.28),
    ]
    canvas = Image.new("RGB", (size, size), "#0B0D10")
    x = 0
    for (name, box, fx, fy, out_fx, out_fy), width in zip(specs, widths, strict=True):
        src = Image.open(COVER_SRC / name).convert("RGB")
        panel = _cover_fit(
            src.crop(box), width, size, fx, fy, out_fx=out_fx, out_fy=out_fy
        )
        panel = ImageEnhance.Contrast(panel).enhance(1.06)
        panel = ImageEnhance.Color(panel).enhance(0.96)
        canvas.paste(panel, (x, 0))
        x += width + gap

    # Fade into the title bar so jerseys don't hit a hard edge.
    fade_h = int(size * 0.34)
    fade = Image.new("L", (size, fade_h), 0)
    draw = ImageDraw.Draw(fade)
    for y in range(fade_h):
        draw.line((0, y, size, y), fill=int(255 * (y / (fade_h - 1)) ** 1.35))
    fade = fade.filter(ImageFilter.GaussianBlur(8))
    overlay = Image.new("RGB", (size, fade_h), "#0B0D10")
    canvas.paste(overlay, (0, size - fade_h), fade)

    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / "00_feed_cover_players.jpg"
    canvas.save(path, quality=92, subsampling=0)
    return path


def plot_feed_cover() -> Path:
    """Square feed cover: real player photos plus article title."""
    apply_rc()
    photo = compose_feed_cover_players()
    img = plt.imread(photo)
    fig = plt.figure(figsize=(10.5, 10.5))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.imshow(img)
    ax.set_axis_off()
    fig.patches.append(
        Rectangle(
            (0, 0),
            1,
            0.26,
            transform=fig.transFigure,
            facecolor="#0B0D10",
            edgecolor="none",
            alpha=0.92,
            zorder=2,
        )
    )
    fig.patches.append(
        Rectangle(
            (0.07, 0.248),
            0.86,
            0.002,
            transform=fig.transFigure,
            facecolor="#F2EFE8",
            edgecolor="none",
            alpha=0.55,
            zorder=3,
        )
    )
    fig.text(
        0.07,
        0.218,
        "ПОТОЛОК ЗАРПЛАТ",
        fontproperties=_sans_prop(10, "bold"),
        color="#C8C4BC",
        ha="left",
        va="bottom",
        zorder=4,
    )
    fig.text(
        0.07,
        0.188,
        "Макдэвид, Капризов и Хьюз\nслишком дорогие для Кубка?\nСчитаем на цифрах",
        fontproperties=_serif_prop(24, "bold"),
        color="#F2EFE8",
        ha="left",
        va="top",
        linespacing=1.12,
        zorder=4,
    )
    fig.text(
        0.07,
        0.035,
        "НХЛ в цифрах",
        fontproperties=_sans_prop(9, "bold"),
        color="#C8C4BC",
        ha="left",
        va="bottom",
        zorder=4,
    )
    fig.text(
        0.93,
        0.035,
        "Фото: Wikimedia Commons, CC BY-SA",
        fontproperties=_sans_prop(7.5),
        color="#8A8680",
        ha="right",
        va="bottom",
        zorder=4,
    )
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / "00_feed_cover.png"
    fig.savefig(path, dpi=160, facecolor="#0B0D10")
    plt.close(fig)
    return path


def plot_cap_vs_10m() -> Path:
    apply_rc()
    years = [y for y, _ in CAP_BY_SEASON]
    caps = [c for _, c in CAP_BY_SEASON]

    fig, ax = plt.subplots(figsize=(10.5, 10.5))
    ax.set_facecolor(WP_PAPER)
    ax.plot(years, caps, color=WP_BLUE, linewidth=2.4, zorder=3)
    ax.fill_between(years, caps, color=WP_BLUE_SOFT, alpha=0.55, zorder=2)
    ax.axhline(10, color=WP_INK, linewidth=1.2, linestyle=(0, (4, 3)), zorder=4)
    ax.text(
        2006.15,
        13.2,
        "$10 млн — золотое правило",
        fontproperties=_sans_prop(9, "bold"),
        color=WP_INK,
    )
    restyle_axes(ax, value_axis="y")
    ax.set_xlim(2005.5, 2027.5)
    ax.set_ylim(0, 115)
    ax.set_xticks([2006, 2010, 2014, 2018, 2022, 2027])
    ax.set_ylabel("Потолок зарплат, $ млн", fontsize=10)
    finish_figure(
        fig,
        title="Рост потолка зарплат по годам",
        subtitle="Верхний лимит потолка по сезонам. Пунктир — номинальные $10 млн кэпхита",
        source="Источники: PuckPedia, NHL",
        note="Потолок 2026-27 = $104 млн. До 2015 года контракт на $10 млн почти никто не подписывал.",
        top=0.82,
        bottom=0.14,
        subtitle_y=0.87,
        subtitle_size=14,
    )
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / "08_cap_vs_10m.png"
    fig.savefig(path, dpi=160, facecolor=WP_PAPER)
    plt.close(fig)
    return path


def _usd_mln(value: float) -> str:
    if abs(value - round(value)) < 1e-9:
        return f"${value:.0f} млн"
    text = ru_num(value, 2).rstrip("0").rstrip(",")
    return f"${text} млн"


def plot_champions_share() -> Path:
    """Highest AAV on Cup winner as % of that season's cap."""
    apply_rc()
    # From 2016: first Cups after $10M deals existed as a market (Kane/Toews 2015-16).
    rows = [
        ("2016  Питтсбург", "Малкин", 9.5, 71.4),
        ("2017  Питтсбург", "Малкин", 9.5, 73.0),
        ("2018  Вашингтон", "Овечкин", 9.538, 75.0),
        ("2019  Сент-Луис", "Тарасенко", 7.5, 79.5),
        ("2020  Тампа", "Кучеров", 9.5, 81.5),
        ("2021  Тампа", "Кучеров", 9.5, 81.5),
        ("2022  Колорадо", "Рантанен", 9.25, 81.5),
        ("2023  Вегас", "Айкел", 10.0, 82.5),
        ("2024  Флорида", "Барков", 10.0, 83.5),
        ("2025  Флорида", "Барков", 10.0, 88.0),
        ("2026  Каролина", "Ахо", 9.75, 95.5),
    ]
    labels = [r[0] for r in rows]
    names = [r[1] for r in rows]
    aavs = [r[2] for r in rows]
    shares = [100 * r[2] / r[3] for r in rows]
    colors = [WP_BLACK if a >= 10 else WP_BLUE for a in aavs]
    ypos = list(range(len(rows)))[::-1]

    fig, ax = plt.subplots(figsize=(10.5, 10.5))
    ax.set_facecolor(WP_PAPER)
    ax.barh(ypos, shares, color=colors, height=0.82, zorder=3)
    ax.set_yticks(ypos)
    ax.set_yticklabels(labels, fontproperties=_sans_prop(9.5))
    ax.set_xlim(0, 16)
    ax.set_ylim(-0.55, len(rows) - 0.45)
    ax.set_xlabel("Доля потолка у самого дорогого игрока, %", fontsize=10)
    restyle_axes(ax, value_axis="x")
    ax.spines["bottom"].set_visible(True)
    for y, share, name, aav in zip(ypos, shares, names, aavs):
        ax.text(
            0.28,
            y,
            f"{name}  {_usd_mln(aav)}",
            fontproperties=_sans_prop(9, "bold"),
            color=WP_PAPER,
            va="center",
            ha="left",
        )
        ax.text(
            share + 0.28,
            y,
            ru_pct(share),
            fontproperties=_sans_prop(9.5, "bold"),
            color=WP_INK,
            va="center",
            ha="left",
        )
    finish_figure(
        fig,
        title="Чемпионы: самый дорогой игрок —\nоколо 10–12% потолка",
        subtitle="11 Кубков с 2016 года. Чёрный — кэпхит ровно $10 млн, синий — ниже десяти.",
        source="Источники: PuckPedia, CapWages",
        top=0.81,
        bottom=0.055,
        subtitle_y=0.835,
        subtitle_size=13,
    )
    path = OUT / "09_champions_top_aav.png"
    fig.savefig(path, dpi=160, facecolor=WP_PAPER)
    plt.close(fig)
    return path


def plot_cap_needed() -> Path:
    """League cap at which current AAVs match champion share bands."""
    apply_rc()
    # 12% ≈ typical Cup #1 (2018–2026). 15% ≈ Crosby 2009. 22.5% ≈ Cup top-2.
    rows = [
        ("Макдэвид $12,5 млн как 12%", 12.5 / 0.12),
        ("Капризов $17 млн как Кросби (~15%)", 17.0 / 0.15),
        ("Драйзайтль $14 млн как 12%", 14.0 / 0.12),
        ("Макдэвид + Драйзайтль как топ-2", 26.5 / 0.225),
        ("Капризов $17 млн как 12%", 17.0 / 0.12),
    ]
    labels = [r[0] for r in rows]
    needed = [r[1] for r in rows]
    ypos = list(range(len(rows)))[::-1]
    cap_now = 104.0
    cap_next = 113.5
    cap_next_red = "#B42318"
    colors = [WP_BLUE if v <= 120 else WP_BLACK for v in needed]

    fig, ax = plt.subplots(figsize=(10.5, 10.5))
    ax.set_facecolor(WP_PAPER)
    ax.barh(ypos, needed, color=colors, height=0.72, zorder=3)
    ax.axvline(cap_now, color=WP_INK, linewidth=1.2, linestyle=(0, (4, 3)), zorder=4)
    ax.axvline(cap_next, color=cap_next_red, linewidth=1.3, linestyle=(0, (1, 2)), zorder=4)
    ax.set_yticks(ypos)
    ax.set_yticklabels([])
    ax.set_xlim(0, 165)
    ax.set_ylim(-0.55, len(rows) - 0.45)
    ax.set_xlabel("Нужный верхний лимит потолка, $ млн", fontsize=10)
    restyle_axes(ax, value_axis="x")
    ax.spines["bottom"].set_visible(True)
    for y, value, label in zip(ypos, needed, labels):
        ax.text(
            2.8,
            y,
            label,
            fontproperties=_sans_prop(9.5, "bold"),
            color=WP_PAPER,
            va="center",
            ha="left",
            zorder=5,
        )
        ax.text(
            value + 1.6,
            y,
            f"${value:.0f} млн",
            fontproperties=_sans_prop(10, "bold"),
            color=WP_INK,
            va="center",
            ha="left",
        )
    finish_figure(
        fig,
        title="Какой потолок делает эти\nконтракты «чемпионскими»",
        subtitle="Чёрный пунктир — текущий потолок ($104 млн), красный — с сезона 2027-28 ($113,5 млн). Синий столбец — контракт уже в чемпионской зоне. Чёрный столбец — доля Капризова 12%.",
        source="Источники: Puckpedia, NHL",
        note="12% — середина диапазона чемпионов 2018–2026. Топ-2 ≈ 22,5% потолка. Кросби 2009 ≈ 15%.",
        note_width=110,
        top=0.755,
        bottom=0.10,
        subtitle_y=0.84,
    )
    path = OUT / "10_cap_needed_stars.png"
    fig.savefig(path, dpi=160, facecolor=WP_PAPER)
    plt.close(fig)
    return path


def plot_hughes_aav() -> Path:
    """Minnesota top-3 share in 2027-28 at official $113.5M cap, by Hughes AAV."""
    apply_rc()
    cap = 113.5
    kaprizov = 17.0
    faber = 8.5
    aavs = [12.0, 15.0, 18.0, 20.0]
    labels = [f"Хьюз ${a:.0f} млн" for a in aavs]
    shares = [100 * (kaprizov + a + faber) / cap for a in aavs]
    ypos = list(range(len(aavs)))[::-1]
    colors = [WP_BLUE if s <= 33.5 else WP_BLACK for s in shares]

    fig, ax = plt.subplots(figsize=(10.5, 10.5))
    ax.set_facecolor(WP_PAPER)
    ax.barh(ypos, shares, color=colors, height=0.72, zorder=3)
    ax.axvline(33.5, color=WP_INK, linewidth=1.2, linestyle=(0, (4, 3)), zorder=4)
    ax.set_yticks(ypos)
    ax.set_yticklabels([])
    ax.set_xlim(0, 48)
    ax.set_ylim(-0.55, len(aavs) - 0.45)
    ax.set_xlabel("Доля потолка у Капризова + Хьюза + Фэйбера, %", fontsize=10)
    restyle_axes(ax, value_axis="x")
    ax.spines["bottom"].set_visible(True)
    ax.text(
        33.7,
        ypos[0] + 0.42,
        "чемпионы ~33,5%",
        fontproperties=_sans_prop(8.5, "bold"),
        color=WP_INK,
        va="bottom",
        ha="left",
    )
    for y, share, label in zip(ypos, shares, labels):
        ax.text(
            0.7,
            y,
            label,
            fontproperties=_sans_prop(10, "bold"),
            color=WP_PAPER,
            va="center",
            ha="left",
            zorder=5,
        )
        ax.text(
            share - 0.55,
            y,
            ru_pct(share),
            fontproperties=_sans_prop(10, "bold"),
            color=WP_PAPER,
            va="center",
            ha="right",
            zorder=5,
        )
    finish_figure(
        fig,
        title="Хьюз в 2027–30: какой кэпхит\nещё влезает в чемпионский топ-3",
        subtitle="Считаем первый год сделки — официальный потолок $113,5 млн. Капризов $17 млн и Фэйбер $8,5 млн уже подписаны.",
        source="Источники: Puckpedia, NHL",
        note="Пунктир — топ-3 «Флориды»-2025 (~33,5%). Синий — не тяжелее чемпионов. Чёрный — уже два сверхконтракта.",
        note_width=110,
        top=0.76,
        bottom=0.10,
        subtitle_y=0.835,
    )
    path = OUT / "11_hughes_aav.png"
    fig.savefig(path, dpi=160, facecolor=WP_PAPER)
    plt.close(fig)
    return path


def main() -> None:
    paths = [
        plot_feed_cover(),
        plot_cap_vs_10m(),
        plot_champions_share(),
        plot_cap_needed(),
        plot_hughes_aav(),
    ]
    for p in paths:
        print(p)


if __name__ == "__main__":
    main()
