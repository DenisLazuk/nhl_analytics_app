"""Generate CH-11 reference images for Telegram channel (WSJ editorial style).

Run from project root:

    python scripts/generate_channel_visual_refs.py

Output: content/channel/visual-style/*.jpeg
"""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Rectangle as FigRect

_SCRIPTS = Path(__file__).resolve().parent
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

import wp_style
from wsj_style import (
    WSJ_ACCENT,
    WSJ_ACCENT_SOFT,
    WSJ_BODY,
    WSJ_INK,
    WSJ_MUTED,
    WSJ_NEWSPRINT,
    WSJ_PAPER,
    WSJ_RULE,
    _sans_prop,
    _serif_prop,
    apply_rc,
    draw_hairline,
    draw_watermark,
    finish_figure,
    restyle_axes,
    ru_num,
    ru_pct,
)

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "content" / "channel" / "visual-style"
TEAMS_DIR = ROOT / "web" / "img" / "teams"
DPI = 150


def _crop_to_content(path: Path, *, pad: int = 28) -> Path:
    """Trim empty newsprint margins so the frame hugs the text (like manual CH-6 crop)."""
    from PIL import Image

    im = Image.open(path).convert("RGB")
    arr = np.asarray(im)
    bg = np.array([244, 241, 234], dtype=np.int16)  # WSJ_NEWSPRINT
    diff = np.abs(arr.astype(np.int16) - bg).sum(axis=2)
    mask = diff > 18
    rows = np.any(mask, axis=1)
    cols = np.any(mask, axis=0)
    if not rows.any() or not cols.any():
        return path
    r0, r1 = np.where(rows)[0][[0, -1]]
    c0, c1 = np.where(cols)[0][[0, -1]]
    r0 = max(0, r0 - pad)
    c0 = max(0, c0 - pad)
    r1 = min(arr.shape[0] - 1, r1 + pad)
    c1 = min(arr.shape[1] - 1, c1 + pad)
    im.crop((c0, r0, c1 + 1, r1 + 1)).save(path, quality=90, optimize=True)
    return path


def _save(fig, name: str, *, crop: bool = False) -> Path:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUT_DIR / name
    fig.savefig(path, dpi=DPI, facecolor=WSJ_NEWSPRINT, bbox_inches="tight", pad_inches=0.08)
    plt.close(fig)
    if crop:
        _crop_to_content(path)
    return path


def _save_px(
    fig,
    name: str,
    *,
    size_px: tuple[int, int] = (1280, 1280),
    facecolor: str = WSJ_NEWSPRINT,
) -> Path:
    """Fixed pixel size for Telegram square / album (no tight crop)."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUT_DIR / name
    w, h = size_px
    fig.set_size_inches(w / DPI, h / DPI)
    fig.savefig(
        path,
        dpi=DPI,
        facecolor=facecolor,
        edgecolor=facecolor,
        bbox_inches=None,
        pad_inches=0,
        format="jpeg",
        pil_kwargs={"quality": 90, "optimize": True},
    )
    plt.close(fig)
    return path


def _load_team_logo(abbrev: str) -> np.ndarray:
    """Rasterize site SVG crest and crop empty margins. No numbers."""
    import pymupdf
    from PIL import Image

    svg = TEAMS_DIR / f"{abbrev}.svg"
    doc = pymupdf.open(svg)
    try:
        pix = doc[0].get_pixmap(alpha=True, matrix=pymupdf.Matrix(3, 3))
    finally:
        doc.close()
    im = Image.frombytes("RGBA", (pix.width, pix.height), pix.samples)
    arr = np.asarray(im)
    alpha = arr[:, :, 3]
    rows = np.any(alpha > 12, axis=1)
    cols = np.any(alpha > 12, axis=0)
    if rows.any() and cols.any():
        r0, r1 = np.where(rows)[0][[0, -1]]
        c0, c1 = np.where(cols)[0][[0, -1]]
        pad = 8
        r0 = max(0, r0 - pad)
        c0 = max(0, c0 - pad)
        r1 = min(arr.shape[0] - 1, r1 + pad)
        c1 = min(arr.shape[1] - 1, c1 + pad)
        im = im.crop((c0, r0, c1 + 1, r1 + 1))
    return np.asarray(im)


def _fig_rect(fig, x, y, w, h, *, facecolor, edgecolor=None, lw=0.6) -> None:
    fig.patches.append(
        FigRect(
            (x, y),
            w,
            h,
            transform=fig.transFigure,
            facecolor=facecolor,
            edgecolor=edgecolor or "none",
            linewidth=lw,
            zorder=1,
            clip_on=False,
        )
    )


def ref_cover_card() -> Path:
    """Editorial title card — morning digest."""
    apply_rc()
    fig = plt.figure(figsize=(10.24, 10.24))
    fig.patch.set_facecolor(WSJ_NEWSPRINT)
    draw_hairline(fig, y=0.72, color=WSJ_RULE, height=0.002)
    draw_hairline(fig, y=0.28, color=WSJ_RULE, height=0.001)

    fig.text(
        0.08,
        0.78,
        "УТРЕННИЙ РАЗБОР",
        fontproperties=_sans_prop(11, "bold"),
        color=WSJ_MUTED,
        ha="left",
        va="top",
    )
    fig.text(
        0.08,
        0.66,
        "Заслуженно\nли результат?",
        fontproperties=_serif_prop(42, "bold"),
        color=WSJ_INK,
        ha="left",
        va="top",
        linespacing=1.05,
    )
    fig.text(
        0.08,
        0.48,
        "Счёт · ключевые метрики · справедливость\nночных матчей по топ-7 команд",
        fontproperties=_sans_prop(14),
        color=WSJ_INK,
        ha="left",
        va="top",
        linespacing=1.4,
        alpha=0.9,
    )
    fig.text(
        0.08,
        0.20,
        "Washington · Minnesota · Tampa Bay\nToronto · Chicago · Pittsburgh",
        fontproperties=_sans_prop(10),
        color=WSJ_MUTED,
        ha="left",
        va="top",
        linespacing=1.5,
    )
    fig.text(
        0.08,
        0.06,
        "Источник: модель «НХЛ в цифрах», данные до игрового дня",
        fontproperties=_sans_prop(7.5),
        color=WSJ_MUTED,
        ha="left",
        va="bottom",
    )
    draw_watermark(fig)
    return _save(fig, "01_cover_morning_digest.jpeg")


def ref_hero_number() -> Path:
    """Big-number card — model accuracy (tight crop, no empty field)."""
    from PIL import Image, ImageDraw, ImageFont

    def _font(name: str, size: int) -> ImageFont.FreeTypeFont:
        for candidate in (
            name,
            f"C:/Windows/Fonts/{name}",
            f"C:/Windows/Fonts/{name.lower()}",
        ):
            try:
                return ImageFont.truetype(candidate, size)
            except OSError:
                continue
        return ImageFont.load_default()

    bg = (244, 241, 234)  # WSJ_NEWSPRINT
    ink = (29, 29, 27)
    body = (61, 61, 61)
    muted = (110, 110, 110)

    f_num = _font("georgiab.ttf", 40)
    f_body = _font("arial.ttf", 20)
    f_foot = _font("arial.ttf", 13)
    f_brand = _font("arialbd.ttf", 13)

    # (text, font, color, gap_after_px)
    lines = [
        (ru_pct(59.4), f_num, ink, 6),
        ("Средняя точность модели на 6\u00a0559 матчах пяти сезонов.", f_body, body, 10),
        ("Источник: бэктест модели, NHL API + MoneyPuck", f_foot, muted, 0),
    ]
    watermark = "Хоккей в цифрах"

    pad_x, pad_y = 24, 18
    # Pre-measure widths on a scratch image
    scratch = Image.new("RGB", (10, 10), bg)
    sd = ImageDraw.Draw(scratch)
    widths = [sd.textbbox((0, 0), t, font=f)[2] - sd.textbbox((0, 0), t, font=f)[0] for t, f, *_ in lines]
    wm_w = sd.textbbox((0, 0), watermark, font=f_brand)[2] - sd.textbbox((0, 0), watermark, font=f_brand)[0]

    # Estimate height by simulating stack
    y = pad_y
    for text, font, _color, gap in lines:
        bbox = sd.textbbox((pad_x, y), text, font=font)
        y = bbox[3] + gap
    h = y + pad_y
    w = max(max(widths), widths[-1] + 20 + wm_w) + 2 * pad_x

    im = Image.new("RGB", (w, h), bg)
    draw = ImageDraw.Draw(im)
    y = pad_y
    for i, (text, font, color, gap) in enumerate(lines):
        draw.text((pad_x, y), text, font=font, fill=color)
        bbox = draw.textbbox((pad_x, y), text, font=font)
        if i == len(lines) - 1:
            draw.text((w - pad_x - wm_w, y), watermark, font=f_brand, fill=muted)
        y = bbox[3] + gap

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUT_DIR / "02_hero_number_accuracy.jpeg"
    im.save(path, quality=90, optimize=True)
    return path


def ref_chart_snippet() -> Path:
    """Horizontal bar chart — WSJ data ink style."""
    apply_rc()
    teams = ["WSH", "MIN", "TBL", "TOR", "CHI", "PIT", "MTL"]
    xg_diff = [0.8, 0.3, 1.1, -0.2, -0.6, 0.5, 0.4]

    fig, ax = plt.subplots(figsize=(12.8, 9.6))
    colors = [WSJ_ACCENT if v >= 0 else WSJ_MUTED for v in xg_diff]
    y_pos = np.arange(len(teams))
    ax.barh(y_pos, xg_diff, color=colors, height=0.55, zorder=3)
    ax.axvline(0, color=WSJ_INK, linewidth=0.7, zorder=4)
    ax.set_yticks(y_pos)
    ax.set_yticklabels(teams, fontproperties=_sans_prop(10))
    ax.set_xlabel("Разница 5v5 xG% (п.п.)", fontproperties=_sans_prop(9), color=WSJ_BODY, labelpad=10)
    restyle_axes(ax, value_axis="x")
    ax.set_xlim(-1.2, 1.4)

    finish_figure(
        fig,
        kicker="Топ-6 · форма",
        title="Кто сильнее в равных составах",
        subtitle="Пример вечернего анонса: срез метрик перед матчем, без процента в заголовке",
        source="Источник: MoneyPuck.com, срез до игрового дня · иллюстративные значения",
        insight="Акцентный синий — только для положительного сигнала; остальное — оттенки чернил.",
        top=0.82,
        bottom=0.14,
    )
    return _save(fig, "03_chart_top6_xg.jpeg")


def ref_ch6_model_cover() -> Path:
    """Cover for CH-6 «как устроена модель»."""
    apply_rc()
    fig = plt.figure(figsize=(10.24, 10.24))
    fig.patch.set_facecolor(WSJ_NEWSPRINT)

    fig.text(
        0.08,
        0.82,
        "Как мы\nсчитаем?",
        fontproperties=_serif_prop(44, "bold"),
        color=WSJ_INK,
        ha="left",
        va="top",
        linespacing=1.05,
    )
    fig.text(
        0.08,
        0.64,
        "Без формул. Только открытые данные\nдо игрового дня.",
        fontproperties=_sans_prop(14),
        color=WSJ_BODY,
        ha="left",
        va="top",
        linespacing=1.35,
    )
    bullets = [
        "xG в равных составах",
        "Спецбригады и вратарь",
        "Форма, календарь, плейофф",
    ]
    y = 0.54
    for line in bullets:
        fig.text(
            0.10,
            y,
            f"—  {line}",
            fontproperties=_sans_prop(11.5),
            color=WSJ_INK,
            ha="left",
            va="top",
        )
        y -= 0.040

    fig.text(
        0.08,
        0.35,
        "Источники: NHL API, MoneyPuck.com",
        fontproperties=_sans_prop(7.5),
        color=WSJ_MUTED,
        ha="left",
        va="top",
    )
    fig.text(
        0.92,
        0.35,
        "Хоккей в цифрах",
        fontproperties=_sans_prop(7.5, "bold"),
        color=WSJ_MUTED,
        ha="right",
        va="top",
    )
    return _save(fig, "04_ch6_model_cover.jpeg", crop=True)


def ref_ch13_xg_cover() -> Path:
    """Cover: scoreboard 5:2 vs almost-even xG. Schematic, not a real game."""
    apply_rc()
    fig = plt.figure(figsize=(1280 / DPI, 1280 / DPI))
    fig.patch.set_facecolor(WSJ_NEWSPRINT)
    draw_hairline(fig, y=0.965, color=WSJ_RULE, height=0.002, x0=0.07, width=0.86)

    fig.text(
        0.07,
        0.93,
        "СЧЁТ 5:2",
        fontproperties=_serif_prop(48, "bold"),
        color=WSJ_INK,
        ha="left",
        va="top",
    )
    fig.text(
        0.07,
        0.805,
        "А ПО МОМЕНТАМ?",
        fontproperties=_serif_prop(24, "bold"),
        color=WSJ_ACCENT,
        ha="left",
        va="top",
    )
    fig.text(
        0.07,
        0.735,
        "Что такое xG простыми словами",
        fontproperties=_sans_prop(12),
        color=WSJ_MUTED,
        ha="left",
        va="top",
    )
    draw_hairline(fig, y=0.695, color=WSJ_RULE, height=0.002, x0=0.07, width=0.86)

    # Left: scoreboard
    _fig_rect(fig, 0.07, 0.18, 0.40, 0.48, facecolor=WSJ_PAPER, edgecolor=WSJ_RULE, lw=0.8)
    fig.text(
        0.27,
        0.62,
        "ТАБЛО",
        fontproperties=_sans_prop(9, "bold"),
        color=WSJ_MUTED,
        ha="center",
        va="top",
        zorder=2,
    )
    fig.text(
        0.16,
        0.52,
        "Команда A",
        fontproperties=_sans_prop(9),
        color=WSJ_MUTED,
        ha="center",
        va="top",
        zorder=2,
    )
    fig.text(
        0.38,
        0.52,
        "Команда B",
        fontproperties=_sans_prop(9),
        color=WSJ_MUTED,
        ha="center",
        va="top",
        zorder=2,
    )
    fig.text(
        0.16,
        0.38,
        "5",
        fontproperties=_serif_prop(64, "bold"),
        color=WSJ_INK,
        ha="center",
        va="center",
        zorder=2,
    )
    fig.text(
        0.27,
        0.38,
        ":",
        fontproperties=_serif_prop(36, "bold"),
        color=WSJ_RULE,
        ha="center",
        va="center",
        zorder=2,
    )
    fig.text(
        0.38,
        0.38,
        "2",
        fontproperties=_serif_prop(64, "bold"),
        color=WSJ_INK,
        ha="center",
        va="center",
        zorder=2,
    )
    fig.text(
        0.27,
        0.215,
        "разгром",
        fontproperties=_sans_prop(11),
        color=WSJ_MUTED,
        ha="center",
        va="bottom",
        zorder=2,
    )

    # Right: xG bars (same two teams, almost even)
    ax = fig.add_axes([0.56, 0.24, 0.36, 0.38])
    labels = ["Команда A", "Команда B"]
    values = [2.4, 2.2]
    colors = [WSJ_ACCENT, WSJ_INK]
    y_pos = np.arange(len(labels))
    ax.barh(y_pos, values, color=colors, height=0.46, zorder=3)
    ax.set_yticks(y_pos)
    ax.set_yticklabels(labels, fontproperties=_sans_prop(9))
    ax.invert_yaxis()
    ax.set_xlim(0, 3.15)
    ax.set_xticks([0, 1, 2, 3])
    ax.set_xlabel("xG", fontproperties=_sans_prop(9), color=WSJ_BODY, labelpad=6)
    restyle_axes(ax, value_axis="x")
    for y, val in zip(y_pos, values):
        ax.text(
            val + 0.08,
            y,
            ru_num(val, 1),
            va="center",
            fontproperties=_sans_prop(11, "bold"),
            color=WSJ_INK,
        )
    ax.set_title(
        "По качеству игры",
        fontproperties=_sans_prop(9, "bold"),
        color=WSJ_MUTED,
        loc="left",
        pad=10,
    )

    fig.text(
        0.07,
        0.105,
        "На табло разгром. По моментам разницы почти нет.",
        fontproperties=_sans_prop(12),
        color=WSJ_BODY,
        ha="left",
        va="bottom",
    )
    fig.text(
        0.07,
        0.045,
        "Метод xG — MoneyPuck.com",
        fontproperties=_sans_prop(7.5),
        color=WSJ_MUTED,
        ha="left",
        va="bottom",
    )
    draw_watermark(fig)
    return _save_px(fig, "05_ch13_xg_cover.jpeg")


def ref_ch13_xg_scheme() -> Path:
    """Three reasons the scoreboard is incomplete."""
    apply_rc()
    fig = plt.figure(figsize=(1280 / DPI, 1280 / DPI))
    fig.patch.set_facecolor(WSJ_NEWSPRINT)
    draw_hairline(fig, y=0.965, color=WSJ_RULE, height=0.002, x0=0.07, width=0.86)

    fig.text(
        0.07,
        0.93,
        "Почему табло не\nговорит всю правду",
        fontproperties=_serif_prop(26, "bold"),
        color=WSJ_INK,
        ha="left",
        va="top",
        linespacing=1.12,
    )
    draw_hairline(fig, y=0.775, color=WSJ_RULE, height=0.002, x0=0.07, width=0.86)

    blocks = [
        (
            "01",
            "Голы в пустые\nворота",
            "Итог 5:2 → до снятия\nвратаря было 3:2.",
        ),
        (
            "02",
            "Вратарь\n«тащил всё»",
            "По моментам близко,\nпо счёту — нет.",
        ),
        (
            "03",
            "Большинство",
            "Два гола в большинстве\n≠ доминирование при 5-на-5.",
        ),
    ]
    for i, (num, title, body) in enumerate(blocks):
        x = 0.07 + i * 0.305
        if i > 0:
            _fig_rect(
                fig,
                x - 0.025,
                0.34,
                0.0015,
                0.40,
                facecolor=WSJ_RULE,
                edgecolor=None,
                lw=0,
            )
        fig.text(
            x,
            0.74,
            num,
            fontproperties=_sans_prop(10, "bold"),
            color=WSJ_ACCENT,
            ha="left",
            va="top",
        )
        fig.text(
            x,
            0.675,
            title,
            fontproperties=_serif_prop(15, "bold"),
            color=WSJ_INK,
            ha="left",
            va="top",
            linespacing=1.22,
        )
        fig.text(
            x,
            0.50,
            body,
            fontproperties=_sans_prop(12.5),
            color=WSJ_BODY,
            ha="left",
            va="top",
            linespacing=1.45,
        )

    draw_hairline(fig, y=0.30, color=WSJ_RULE, height=0.0015, x0=0.07, width=0.86)
    _fig_rect(fig, 0.07, 0.13, 0.86, 0.14, facecolor=WSJ_ACCENT_SOFT, edgecolor=None, lw=0)
    fig.text(
        0.09,
        0.20,
        "xG помогает понять: счёт по игре или нет",
        fontproperties=_sans_prop(14, "bold"),
        color=WSJ_INK,
        ha="left",
        va="center",
        zorder=2,
    )
    fig.text(
        0.07,
        0.045,
        "Метод xG — MoneyPuck.com",
        fontproperties=_sans_prop(7.5),
        color=WSJ_MUTED,
        ha="left",
        va="bottom",
    )
    draw_watermark(fig)
    return _save_px(fig, "06_ch13_xg_scheme.jpeg")


def ref_ch14_top6_series_intro() -> Path:
    """Cover for the slate intro: channel clubs, emblems only."""
    apply_rc()
    fig = plt.figure(figsize=(1280 / DPI, 1280 / DPI))
    fig.patch.set_facecolor(WSJ_NEWSPRINT)
    draw_hairline(fig, y=0.965, color=WSJ_RULE, height=0.002, x0=0.07, width=0.86)

    fig.text(
        0.07,
        0.93,
        "ПРОГРЕВ К СЕЗОНУ",
        fontproperties=_sans_prop(10, "bold"),
        color=WSJ_MUTED,
        ha="left",
        va="top",
    )
    fig.text(
        0.07,
        0.875,
        "Старт сезона\nуже скоро",
        fontproperties=_serif_prop(38, "bold"),
        color=WSJ_INK,
        ha="left",
        va="top",
        linespacing=1.05,
    )
    fig.text(
        0.07,
        0.705,
        "Семь клубов — наш фокус",
        fontproperties=_serif_prop(22, "bold"),
        color=WSJ_ACCENT,
        ha="left",
        va="top",
    )
    draw_hairline(fig, y=0.655, color=WSJ_RULE, height=0.002, x0=0.07, width=0.86)

    teams = ["WSH", "MIN", "TBL", "TOR", "CHI", "PIT", "MTL"]
    n = len(teams)
    gap = 0.012
    box_w = (0.86 - (n - 1) * gap) / n
    total_w = n * box_w + (n - 1) * gap
    x0 = 0.07 + (0.86 - total_w) / 2
    box_y = 0.36
    box_h = 0.24

    for i, team in enumerate(teams):
        x = x0 + i * (box_w + gap)
        _fig_rect(
            fig,
            x,
            box_y,
            box_w,
            box_h,
            facecolor=WSJ_PAPER,
            edgecolor=WSJ_RULE,
            lw=0.6,
        )
        logo = _load_team_logo(team)
        pad = 0.012
        ax = fig.add_axes(
            [x + pad, box_y + pad, box_w - 2 * pad, box_h - 2 * pad],
            zorder=3,
        )
        ax.imshow(logo, interpolation="lanczos")
        ax.set_axis_off()
        ax.set_aspect("equal")
        ax.set_anchor("C")
        ax.set_xticks([])
        ax.set_yticks([])
        ax.set_facecolor(WSJ_PAPER)
        for spine in ax.spines.values():
            spine.set_visible(False)

    fig.text(
        0.07,
        0.30,
        "6 карточек · сезон 2025-26",
        fontproperties=_sans_prop(13, "bold"),
        color=WSJ_INK,
        ha="left",
        va="top",
    )
    fig.text(
        0.07,
        0.245,
        "Игра в равных составах · спецбригады · вратари",
        fontproperties=_sans_prop(11.5),
        color=WSJ_BODY,
        ha="left",
        va="top",
        linespacing=1.35,
    )

    draw_hairline(fig, y=0.17, color=WSJ_RULE, height=0.0015, x0=0.07, width=0.86)
    fig.text(
        0.07,
        0.09,
        "Утренние разборы и вечерние анонсы — с конца сентября",
        fontproperties=_sans_prop(11),
        color=WSJ_BODY,
        ha="left",
        va="bottom",
    )
    draw_watermark(fig)
    return _save_px(fig, "07_ch14_top6_series_intro.jpeg")


def _ch14_club_cover(
    *,
    slot: str,
    headline: str,
    subtitle: str,
    abbrev: str,
    left: tuple[str, str, str],
    bottom: tuple[str, str, str],
    right: tuple[str, str, str],
    right_size: float = 26,
    filename: str,
    wp_theme: bool = False,
) -> Path:
    """Shared CH-14 club card: title, crest, three metrics, watermark."""
    if wp_theme:
        wp_style.apply_rc()
    else:
        apply_rc()
    paper = wp_style.WP_PAPER if wp_theme else WSJ_NEWSPRINT
    ink = wp_style.WP_INK if wp_theme else WSJ_INK
    body = wp_style.WP_BODY if wp_theme else WSJ_BODY
    muted = wp_style.WP_MUTED if wp_theme else WSJ_MUTED
    rule = wp_style.WP_RULE if wp_theme else WSJ_RULE
    logo_paper = wp_style.WP_PAPER if wp_theme else WSJ_PAPER
    fig = plt.figure(figsize=(1280 / DPI, 1280 / DPI))
    fig.patch.set_facecolor(paper)
    draw_hairline(fig, y=0.965, color=rule, height=0.002, x0=0.07, width=0.86)

    fig.text(
        0.07,
        0.93,
        "ПРОГРЕВ К СЕЗОНУ",
        fontproperties=_sans_prop(10, "bold"),
        color=muted,
        ha="left",
        va="top",
    )
    fig.text(
        0.93,
        0.93,
        slot,
        fontproperties=_sans_prop(10, "bold"),
        color=muted,
        ha="right",
        va="top",
    )
    fig.text(
        0.07,
        0.855,
        headline,
        fontproperties=_serif_prop(28, "bold"),
        color=ink,
        ha="left",
        va="top",
    )
    fig.text(
        0.07,
        0.785,
        subtitle,
        fontproperties=_sans_prop(13),
        color=body,
        ha="left",
        va="top",
    )
    draw_hairline(fig, y=0.745, color=rule, height=0.002, x0=0.07, width=0.86)

    box_w, box_h = 0.38, 0.38
    box_x, box_y = 0.31, 0.36
    _fig_rect(
        fig,
        box_x,
        box_y,
        box_w,
        box_h,
        facecolor=logo_paper,
        edgecolor=rule,
        lw=0.6,
    )
    logo = _load_team_logo(abbrev)
    pad = 0.018
    ax = fig.add_axes(
        [box_x + pad, box_y + pad, box_w - 2 * pad, box_h - 2 * pad],
        zorder=3,
    )
    ax.imshow(logo, interpolation="lanczos")
    ax.set_axis_off()
    ax.set_aspect("equal")
    ax.set_anchor("C")
    ax.set_xticks([])
    ax.set_yticks([])
    ax.set_facecolor(logo_paper)
    for spine in ax.spines.values():
        spine.set_visible(False)

    def _stack(x: float, y: float, hero: str, label: str, note: str, *, size: float) -> None:
        fig.text(
            x,
            y,
            hero,
            fontproperties=_serif_prop(size, "bold"),
            color=ink,
            ha="center",
            va="top",
        )
        fig.text(
            x,
            y - 0.055,
            label,
            fontproperties=_sans_prop(11, "bold"),
            color=body,
            ha="center",
            va="top",
        )
        fig.text(
            x,
            y - 0.10,
            note,
            fontproperties=_sans_prop(11),
            color=muted,
            ha="center",
            va="top",
        )

    _stack(0.16, 0.60, *left, size=30)
    _stack(0.50, 0.30, *bottom, size=30)
    _stack(0.84, 0.60, *right, size=right_size)
    if wp_theme:
        fig.text(
            0.07,
            0.035,
            "Источники: NHL.com, MoneyPuck.com\n5v5 xG: учтены домашний лёд и кто вёл в счёте",
            fontproperties=wp_style._sans_prop(8),
            color=muted,
            ha="left",
            va="bottom",
            linespacing=1.4,
        )
        wp_style.draw_watermark(fig)
    else:
        draw_watermark(fig)
    return _save_px(fig, filename, facecolor=paper)


def ref_ch14_wsh_cover() -> Path:
    """Club card 1/6: Washington — missed playoffs by 3 points, average 5v5 xG."""
    return _ch14_club_cover(
        slot="1/6",
        headline="Три очка до плей-офф",
        subtitle="Washington Capitals · сезон 2025-26",
        abbrev="WSH",
        left=("50,0%", "5v5 xG", "16-е из 32"),
        bottom=("2,14", "5v5 xGA", "26-е из 32"),
        right=("263–244", "шайбы", "+19"),
        filename="08_ch14_wsh_cover.jpeg",
    )


def ref_ch14_min_cover() -> Path:
    """Club card 2/6: Minnesota — made playoffs, plus-32, strong 5v5."""
    return _ch14_club_cover(
        slot="2/6",
        headline="Плей-офф без нервов",
        subtitle="Minnesota Wild · сезон 2025-26",
        abbrev="MIN",
        left=("52,0%", "5v5 xG", "9-е из 32"),
        bottom=("1,99", "5v5 xGA", "10-е из 32"),
        right=("272–244", "шайбы", "+32"),
        filename="09_ch14_min_cover.jpeg",
    )


def ref_ch14_tbl_cover() -> Path:
    """Club card 3/6: Tampa — plus-59, elite 5v5, first-round Game 7."""
    return _ch14_club_cover(
        slot="3/6",
        headline="Плюс 59 и вылет в семи играх",
        subtitle="Tampa Bay Lightning · сезон 2025-26",
        abbrev="TBL",
        left=("54,2%", "5v5 xG", "4-е из 32"),
        bottom=("1,84", "5v5 xGA", "4-е из 32"),
        right=("290–231", "шайбы", "+59"),
        filename="10_ch14_tbl_cover.jpeg",
    )


def ref_ch14_tor_cover() -> Path:
    """Club card 4/6: Toronto, minus-46 and 30th in adjusted 5v5 xG share."""
    return _ch14_club_cover(
        slot="4/6",
        headline="Минус 46 и мимо плей-офф",
        subtitle="Toronto Maple Leafs · сезон 2025-26",
        abbrev="TOR",
        left=("45,3%", "5v5 xG", "30-е из 32"),
        bottom=("2,26", "5v5 xGA / матч", "30-е из 32"),
        right=("253–299", "шайбы", "−46"),
        filename="11_ch14_tor_cover.jpeg",
        wp_theme=True,
    )


def ref_ch14_chi_cover() -> Path:
    """Club card 5/6: Chicago, last in adjusted 5v5 xG share and xGA."""
    return _ch14_club_cover(
        slot="5/6",
        headline="Последние при 5-на-5",
        subtitle="Chicago Blackhawks · сезон 2025-26",
        abbrev="CHI",
        left=("42,3%", "5v5 xG", "32-е из 32"),
        bottom=("2,42", "5v5 xGA / матч", "32-е из 32"),
        right=("213–275", "шайбы", "−62"),
        filename="12_ch14_chi_cover.jpeg",
        wp_theme=True,
    )


def ref_ch14_pit_cover() -> Path:
    """Club card 6/6: Pittsburgh, strong attack and 20th in adjusted 5v5 xGA."""
    return _ch14_club_cover(
        slot="6/6",
        headline="Атака сильнее обороны",
        subtitle="Pittsburgh Penguins · сезон 2025-26",
        abbrev="PIT",
        left=("51,6%", "5v5 xG", "11-е из 32"),
        bottom=("2,11", "5v5 xGA / матч", "20-е из 32"),
        right=("293–268", "шайбы", "+25"),
        filename="13_ch14_pit_cover.jpeg",
        wp_theme=True,
    )


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--only",
        choices=[
            "all", "ch13", "ch14-intro", "ch14-wsh", "ch14-min", "ch14-tbl", "ch14-tor", "ch14-chi",
            "ch14-pit",
        ],
        default="all",
    )
    args = parser.parse_args()
    if args.only == "ch13":
        paths = [ref_ch13_xg_cover(), ref_ch13_xg_scheme()]
    elif args.only == "ch14-intro":
        paths = [ref_ch14_top6_series_intro()]
    elif args.only == "ch14-wsh":
        paths = [ref_ch14_wsh_cover()]
    elif args.only == "ch14-min":
        paths = [ref_ch14_min_cover()]
    elif args.only == "ch14-tbl":
        paths = [ref_ch14_tbl_cover()]
    elif args.only == "ch14-tor":
        paths = [ref_ch14_tor_cover()]
    elif args.only == "ch14-chi":
        paths = [ref_ch14_chi_cover()]
    elif args.only == "ch14-pit":
        paths = [ref_ch14_pit_cover()]
    else:
        paths = [
            ref_cover_card(),
            ref_hero_number(),
            ref_chart_snippet(),
            ref_ch6_model_cover(),
            ref_ch13_xg_cover(),
            ref_ch13_xg_scheme(),
            ref_ch14_top6_series_intro(),
            ref_ch14_wsh_cover(),
            ref_ch14_min_cover(),
            ref_ch14_tbl_cover(),
            ref_ch14_tor_cover(),
            ref_ch14_chi_cover(),
            ref_ch14_pit_cover(),
        ]
    print("Saved reference images:")
    for p in paths:
        print(f"  {p}")


if __name__ == "__main__":
    main()
