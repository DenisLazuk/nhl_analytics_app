"""Generate CH-11 reference images for Telegram channel (WSJ editorial style).

Run from project root:

    python scripts/generate_channel_visual_refs.py

Output: content/channel/visual-style/*.jpeg
"""

from __future__ import annotations

from pathlib import Path
import sys

import matplotlib.pyplot as plt
import numpy as np

_SCRIPTS = Path(__file__).resolve().parent
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from wsj_style import (
    WSJ_ACCENT,
    WSJ_BODY,
    WSJ_INK,
    WSJ_MUTED,
    WSJ_NEWSPRINT,
    WSJ_PAPER,
    WSJ_RULE,
    apply_rc,
    draw_hairline,
    draw_watermark,
    finish_figure,
    restyle_axes,
    ru_pct,
    _sans_prop,
    _serif_prop,
)

OUT_DIR = Path(__file__).resolve().parent.parent / "content" / "channel" / "visual-style"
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
        "Счёт · ключевые метрики · справедливость\nночных матчей по топ-6 команд",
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
    teams = ["WSH", "MIN", "TBL", "TOR", "CHI", "PIT"]
    xg_diff = [0.8, 0.3, 1.1, -0.2, -0.6, 0.5]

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


def main() -> None:
    paths = [ref_cover_card(), ref_hero_number(), ref_chart_snippet(), ref_ch6_model_cover()]
    print("Saved reference images:")
    for p in paths:
        print(f"  {p}")


if __name__ == "__main__":
    main()
