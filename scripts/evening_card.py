"""Evening slate card: away on the left, home on the right, model percent in large type.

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
X_AWAY = 0.48
X_HOME = 0.82
_EMPTY = "—"
_ROW_ORDER = {
    "xG% 5-на-5": 0,
    "5 на 5, 10 матчей": 1,
    "форма, 10 матчей": 2,
    "Голы за матч/оценка модели": 3,
}
_RE_FORM_ROW = re.compile(r"^(.+) мощнее в последних 10 матчах \((\d+-\d+-\d+) против (\d+-\d+-\d+)\)$")
_RE_FORM_EN = re.compile(
    r"^(\w+) hotter form \((\d+-\d+-\d+) vs (\d+-\d+-\d+) last 10\)$"
)
_RE_GDIFF_ROW = re.compile(r"^(.+) лучше по разнице шайб \((.+) забитых / (.+) пропущенных за матч\)$")
_RE_SPECIAL_ROW = re.compile(r"^спецбригады — (.+) сильнее \(большинство (.+), меньшинство (.+)\)$")
_RE_SAVE_ROW = re.compile(r"^надежность вратарей — (.+) лучше$")
_RE_GOALIE_ROW = re.compile(r"^вратарь: (.+)$")
_RE_STARTER_EN = re.compile(r"^(\w+) projected starter (.+?) \(Sv%")


def evening_caption(n_games: int, *, preseason: bool = False) -> str:
    if n_games == 1:
        lead = "⚡ Сегодня ночью один матч топ-7. ⚡"
    else:
        lead = "⚡ Сегодня ночью матчи топ-7. ⚡"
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


def _starter_home_away(
    why: list[Any] | None, home: str, away: str
) -> tuple[str, str] | None:
    for item in why or []:
        matched = _RE_STARTER_EN.match(str(item).strip())
        if not matched:
            continue
        abbrev, name = matched.group(1), matched.group(2).strip()
        if abbrev == home:
            return name, _EMPTY
        if abbrev == away:
            return _EMPTY, name
    return None


def _form_home_away(
    why: list[Any] | None, home: str, away: str
) -> tuple[str, str] | None:
    """Map W-L-OTL to (home, away) from the model why line, not the hotter-team order."""
    for item in why or []:
        matched = _RE_FORM_EN.match(str(item).strip())
        if not matched:
            continue
        hot, hot_rec, cold_rec = matched.group(1), matched.group(2), matched.group(3)
        if hot == home:
            return hot_rec, cold_rec
        if hot == away:
            return cold_rec, hot_rec
    return None


def _columns(team_name: str, left: str, right: str, home: str, away: str) -> tuple[str, str] | None:
    home_names = {fmt.team_ru(home), _city(home)}
    away_names = {fmt.team_ru(away), _city(away)}
    if team_name in home_names:
        return left, right
    if team_name in away_names:
        return right, left
    return None


def _one_side(label: str, team: str, value: str, home: str, away: str) -> tuple[str, str, str] | None:
    pair = _columns(team, value, _EMPTY, home, away)
    if pair is None:
        return None
    return label, pair[0], pair[1]


def _split_factor(
    text: str, home: str, away: str, *, why: list[Any] | None = None
) -> tuple[tuple[str, str, str] | None, str]:
    """Return a home/away row, or a full-width note. Empty note means skip."""
    matched = fmt._RE_ROW_SEASON.match(text)
    if matched:
        pair = _columns(matched.group(1), matched.group(2), matched.group(3), home, away)
        if pair:
            return ("xG% 5-на-5", pair[0], pair[1]), ""
    matched = fmt._RE_ROW_L10.match(text)
    if matched:
        pair = _columns(matched.group(1), matched.group(2), matched.group(3), home, away)
        if pair:
            return ("5 на 5, 10 матчей", pair[0], pair[1]), ""
    matched = _RE_FORM_ROW.match(text)
    if matched:
        pair = _form_home_away(why, home, away)
        if pair is None:
            pair = _columns(matched.group(1), matched.group(2), matched.group(3), home, away)
        if pair:
            return ("форма, 10 матчей", pair[0], pair[1]), ""
    matched = _RE_GDIFF_ROW.match(text)
    if matched:
        team, scored, allowed = matched.groups()
        pair = _columns(team, f"{scored} / {allowed}", _EMPTY, home, away)
        if pair:
            return ("Голы за матч/оценка модели", pair[0], pair[1]), ""
    matched = _RE_SPECIAL_ROW.match(text)
    if matched:
        team, pp, pk = matched.groups()
        row = _one_side("спецбригады", team, f"бол. {pp}\nмен. {pk}", home, away)
        if row:
            return row, ""
    matched = _RE_SAVE_ROW.match(text)
    if matched:
        pair = _columns(matched.group(1), "вратари лучше", "вратари хуже", home, away)
        if pair:
            return ("вратари", pair[0], pair[1]), ""
    matched = _RE_GOALIE_ROW.match(text)
    if matched:
        pair = _starter_home_away(why, home, away)
        if pair:
            return ("вратарь", pair[0], pair[1]), ""
    return None, text


def card_blocks(games: list[dict[str, Any]]) -> list[dict[str, Any]]:
    blocks: list[dict[str, Any]] = []
    for game in fmt.filter_top6(games):
        home = str(game["home"])
        away = str(game["away"])
        pair = fmt._p_home_away(game)
        rows: list[tuple[str, str, str]] = []
        notes: list[str] = []
        why = list(game.get("why") or [])
        watch = fmt._watch_parts(game)
        for part in watch:
            row, note = _split_factor(part, home, away, why=why)
            if row:
                rows.append(row)
            elif note:
                notes.append(note)
        rows.sort(key=lambda item: _ROW_ORDER.get(item[0], 9))
        if not rows and not notes:
            notes.append(fmt.WATCH_DEFAULT)
        factors = _numbered_factors(watch, home, away, why=why)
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
                "factors": factors,
            }
        )
    return blocks


def _numbered_factors(
    parts: list[str], home: str, away: str, *, why: list[Any] | None = None
) -> list[dict[str, Any]]:
    """Key factors in model order: 1, 2, 3."""
    factors: list[dict[str, Any]] = []
    for part in parts:
        row, note = _split_factor(part, home, away, why=why)
        number = len(factors) + 1
        if row:
            label, home_value, away_value = row
            factors.append(
                {
                    "n": number,
                    "kind": "row",
                    "label": f"{number}) {label}",
                    "home": home_value,
                    "away": away_value,
                }
            )
        elif note:
            factors.append({"n": number, "kind": "note", "text": f"{number}) {note}"})
    if not factors:
        factors.append({"n": 1, "kind": "note", "text": f"1) {fmt.WATCH_DEFAULT}"})
    return factors


def _note_lines(note: str) -> list[str]:
    return textwrap.wrap(note, width=68) or [note]


def _cell_lines(value: str) -> list[str]:
    return value.split("\n") if value else [_EMPTY]


def _row_px(factor: dict[str, Any]) -> int:
    if factor["kind"] != "row":
        return 32 * len(_note_lines(factor["text"]))
    lines = max(len(_cell_lines(factor["home"])), len(_cell_lines(factor["away"])))
    return 20 + 28 * lines


def _block_px(game: dict[str, Any]) -> int:
    height = 46
    if game["p_home"] is not None:
        height += 62
    height += 28
    height += sum(_row_px(factor) for factor in game["factors"])
    return height + 28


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


def card_subtitle() -> str:
    return "Гости слева, хозяева справа — как в протоколе НХЛ."


def render_evening_card(games: list[dict[str, Any]], dest: Path) -> Path:
    blocks = card_blocks(games)
    if not blocks:
        raise ValueError("нет матчей топ-7 для карточки")
    apply_rc()
    height_px = _height_px(blocks)
    fig = plt.figure(figsize=(WIDTH_PX / DPI, height_px / DPI), dpi=DPI)
    fig.patch.set_facecolor(WP_PAPER)
    y = height_px - 40

    def fy(px: float) -> float:
        return px / height_px

    subtitle = card_subtitle()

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
            X_AWAY,
            fy(y),
            game["away"],
            fontproperties=_serif_prop(16, "bold"),
            color=WP_BLUE if away_leads else WP_INK,
            ha="center",
            va="top",
        )
        fig.text(
            X_HOME,
            fy(y),
            game["home"],
            fontproperties=_serif_prop(16, "bold"),
            color=WP_BLUE if home_leads else WP_INK,
            ha="center",
            va="top",
        )
        y -= 46
        if p_home is not None and p_away is not None:
            fig.text(
                X_AWAY,
                fy(y),
                f"{p_away}%",
                fontproperties=_serif_prop(22, "bold"),
                color=WP_BLUE if away_leads else WP_INK,
                ha="center",
                va="top",
            )
            fig.text(
                X_HOME,
                fy(y),
                f"{p_home}%",
                fontproperties=_serif_prop(22, "bold"),
                color=WP_BLUE if home_leads else WP_INK,
                ha="center",
                va="top",
            )
            y -= 62
        fig.text(
            0.07,
            fy(y),
            "Ключевые факторы",
            fontproperties=_sans_prop(11, "bold"),
            color=WP_MUTED,
            ha="left",
            va="top",
        )
        y -= 22
        _rule(fig, fy(y), color=WP_RULE, height=1 / height_px)
        y -= 16
        for factor in game["factors"]:
            if factor["kind"] == "row":
                away_lines = _cell_lines(factor["away"])
                home_lines = _cell_lines(factor["home"])
                fig.text(
                    0.07,
                    fy(y),
                    factor["label"],
                    fontproperties=_sans_prop(11),
                    color=WP_MUTED,
                    ha="left",
                    va="top",
                )
                for index, line in enumerate(away_lines):
                    fig.text(
                        X_AWAY,
                        fy(y - 28 * index),
                        line,
                        fontproperties=_sans_prop(12, "bold"),
                        color=WP_MUTED if line == _EMPTY else WP_INK,
                        ha="center",
                        va="top",
                    )
                for index, line in enumerate(home_lines):
                    fig.text(
                        X_HOME,
                        fy(y - 28 * index),
                        line,
                        fontproperties=_sans_prop(12, "bold"),
                        color=WP_MUTED if line == _EMPTY else WP_INK,
                        ha="center",
                        va="top",
                    )
                y -= _row_px(factor)
            else:
                for line in _note_lines(factor["text"]):
                    fig.text(0.07, fy(y), line, fontproperties=_sans_prop(11), color=WP_BODY, ha="left", va="top")
                    y -= 32
            _rule(fig, fy(y + 6), color=WP_RULE, height=1 / height_px)
        y -= 8
        _rule(fig, fy(y), color=WP_RULE, height=1.2 / height_px)
        y -= 32

    foot = 42 / height_px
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
