"""Evening top-6 card: home on the left, model percent in large type.

Replaces the monospace «показатель / цифры» block in the 18:00 post.
"""

from __future__ import annotations

import re
import textwrap
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

import channel_format as fmt
from wp_style import (
    WP_BLUE,
    WP_BODY,
    WP_INK,
    WP_MUTED,
    WP_PAPER,
    WP_RULE,
    _sans_prop,
    _serif_prop,
    apply_rc,
)

DPI = 160
WIDTH_PX = 1280
_ROW_ORDER = {
    "5 на 5, сезон": 0,
    "5 на 5, 10 матчей": 1,
    "форма, 10 матчей": 2,
}
_RE_FORM_ROW = re.compile(r"^(.+) мощнее в последних 10 матчах \((\d+-\d+-\d+) против (\d+-\d+-\d+)\)$")
_RE_GDIFF_ROW = re.compile(r"^(.+) лучше по разнице шайб \((.+) забитых / (.+) пропущенных за матч\)$")
_RE_SPECIAL_ROW = re.compile(r"^спецбригады — (.+) сильнее \(большинство (.+), меньшинство (.+)\)$")


def evening_caption(n_games: int, *, preseason: bool = False) -> str:
    if n_games == 1:
        lead = "⚡ Сегодня ночью один матч топ-6. ⚡"
    else:
        lead = "⚡ Сегодня ночью матчи топ-6. ⚡"
    text = (
        f"{lead}\n\n"
        "⚠️ Прогноз модели, а не гарантия результата. "
        "Все попадания и ошибки фиксируются публично"
    )
    return fmt.with_preseason(text, preseason)


def _city(abbrev: str) -> str:
    names = fmt.TEAM_CITY.get(abbrev)
    if names:
        return names[0]
    return fmt.team_ru(abbrev)


def _columns(team_name: str, left: str, right: str, home: str, away: str) -> tuple[str, str] | None:
    if team_name == fmt.team_ru(home):
        return left, right
    if team_name == fmt.team_ru(away):
        return right, left
    return None


def _split_factor(text: str, home: str, away: str) -> tuple[tuple[str, str, str] | None, str]:
    """Return a home/away row, or a full-width note. Empty note means skip."""
    matched = fmt._RE_ROW_SEASON.match(text)
    if matched:
        pair = _columns(matched.group(1), matched.group(2), matched.group(3), home, away)
        if pair:
            return ("5 на 5, сезон", pair[0], pair[1]), ""
    matched = fmt._RE_ROW_L10.match(text)
    if matched:
        pair = _columns(matched.group(1), matched.group(2), matched.group(3), home, away)
        if pair:
            return ("5 на 5, 10 матчей", pair[0], pair[1]), ""
    matched = _RE_FORM_ROW.match(text)
    if matched:
        pair = _columns(matched.group(1), matched.group(2), matched.group(3), home, away)
        if pair:
            return ("форма, 10 матчей", pair[0], pair[1]), ""
    matched = _RE_GDIFF_ROW.match(text)
    if matched:
        team, scored, allowed = matched.groups()
        return None, f"Разница шайб: {team}, {scored} забитых / {allowed} пропущенных за матч"
    matched = _RE_SPECIAL_ROW.match(text)
    if matched:
        team, pp, pk = matched.groups()
        return None, f"Спецбригады: {team}, большинство {pp}, меньшинство {pk}"
    return None, text


def card_blocks(games: list[dict[str, Any]]) -> list[dict[str, Any]]:
    blocks: list[dict[str, Any]] = []
    for game in fmt.filter_top6(games):
        home = str(game["home"])
        away = str(game["away"])
        pair = fmt._p_home_away(game)
        rows: list[tuple[str, str, str]] = []
        notes: list[str] = []
        for part in fmt._watch_parts(game):
            row, note = _split_factor(part, home, away)
            if row:
                rows.append(row)
            elif note:
                notes.append(note)
        rows.sort(key=lambda item: _ROW_ORDER.get(item[0], 9))
        if not rows and not notes:
            notes.append(fmt.WATCH_DEFAULT)
        p_home = p_away = None
        if pair is not None:
            p_home = round(pair[0] * 100)
            p_away = round(pair[1] * 100)
        blocks.append(
            {
                "home": _city(home),
                "away": _city(away),
                "p_home": p_home,
                "p_away": p_away,
                "rows": rows,
                "notes": notes,
            }
        )
    return blocks


def _note_lines(note: str) -> list[str]:
    return textwrap.wrap(note, width=68) or [note]


def _block_px(game: dict[str, Any]) -> int:
    height = 46
    if game["p_home"] is not None:
        height += 62
    height += 40 * len(game["rows"])
    height += sum(32 * len(_note_lines(note)) for note in game["notes"])
    return height + 36


def _height_px(blocks: list[dict[str, Any]]) -> int:
    return 230 + sum(_block_px(game) for game in blocks) + 120


def _rule(fig, y: float, *, color: str, height: float) -> None:
    fig.patches.append(
        Rectangle(
            (0.07, y),
            0.86,
            height,
            transform=fig.transFigure,
            facecolor=color,
            edgecolor="none",
            zorder=3,
            clip_on=False,
        )
    )


def render_evening_card(games: list[dict[str, Any]], dest: Path) -> Path:
    blocks = card_blocks(games)
    if not blocks:
        raise ValueError("нет матчей топ-6 для карточки")
    apply_rc()
    height_px = _height_px(blocks)
    fig = plt.figure(figsize=(WIDTH_PX / DPI, height_px / DPI), dpi=DPI)
    fig.patch.set_facecolor(WP_PAPER)
    y = height_px - 40

    def fy(px: float) -> float:
        return px / height_px

    has_model = any(game["p_home"] is not None for game in blocks)
    subtitle = "Хозяева слева."
    if has_model:
        subtitle = "Хозяева слева. Крупная цифра — ориентир модели."

    _rule(fig, fy(height_px - 22), color=WP_INK, height=2 / height_px)
    fig.text(
        0.07,
        fy(y),
        "ВЕЧЕРНИЙ АНОНС",
        fontproperties=_sans_prop(11, "bold"),
        color=WP_MUTED,
        ha="left",
        va="top",
    )
    y -= 48
    fig.text(
        0.07,
        fy(y),
        "Сегодня ночью",
        fontproperties=_serif_prop(26, "bold"),
        color=WP_INK,
        ha="left",
        va="top",
    )
    y -= 62
    fig.text(0.07, fy(y), subtitle, fontproperties=_sans_prop(11), color=WP_BODY, ha="left", va="top")
    y -= 36
    _rule(fig, fy(y), color=WP_RULE, height=1.5 / height_px)
    y -= 36

    for game in blocks:
        p_home = game["p_home"]
        p_away = game["p_away"]
        home_leads = p_home is not None and p_away is not None and p_home > p_away
        away_leads = p_home is not None and p_away is not None and p_away > p_home
        fig.text(
            0.48,
            fy(y),
            game["home"],
            fontproperties=_serif_prop(16, "bold"),
            color=WP_BLUE if home_leads else WP_INK,
            ha="center",
            va="top",
        )
        fig.text(
            0.82,
            fy(y),
            game["away"],
            fontproperties=_serif_prop(16, "bold"),
            color=WP_BLUE if away_leads else WP_INK,
            ha="center",
            va="top",
        )
        y -= 46
        if p_home is not None and p_away is not None:
            fig.text(
                0.48,
                fy(y),
                f"{p_home}%",
                fontproperties=_serif_prop(22, "bold"),
                color=WP_BLUE if home_leads else WP_INK,
                ha="center",
                va="top",
            )
            fig.text(
                0.82,
                fy(y),
                f"{p_away}%",
                fontproperties=_serif_prop(22, "bold"),
                color=WP_BLUE if away_leads else WP_INK,
                ha="center",
                va="top",
            )
            y -= 62
        for label, home_value, away_value in game["rows"]:
            fig.text(0.07, fy(y), label, fontproperties=_sans_prop(11), color=WP_MUTED, ha="left", va="top")
            fig.text(
                0.48,
                fy(y),
                home_value,
                fontproperties=_sans_prop(13, "bold"),
                color=WP_INK,
                ha="center",
                va="top",
            )
            fig.text(
                0.82,
                fy(y),
                away_value,
                fontproperties=_sans_prop(13, "bold"),
                color=WP_INK,
                ha="center",
                va="top",
            )
            y -= 40
        for note in game["notes"]:
            for line in _note_lines(note):
                fig.text(0.07, fy(y), line, fontproperties=_sans_prop(11), color=WP_BODY, ha="left", va="top")
                y -= 32
        y -= 10
        _rule(fig, fy(y), color=WP_RULE, height=1.2 / height_px)
        y -= 32

    foot = 42 / height_px
    fig.text(
        0.07,
        foot,
        "Ориентир модели, не гарантия результата.",
        fontproperties=_sans_prop(9),
        color=WP_MUTED,
        ha="left",
        va="bottom",
    )
    fig.text(
        0.93,
        foot,
        "НХЛ в цифрах",
        fontproperties=_sans_prop(9, "bold"),
        color=WP_MUTED,
        ha="right",
        va="bottom",
    )
    dest.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(dest, dpi=DPI)
    plt.close(fig)
    return dest
