"""Top-7 filter and morning/evening channel templates (BOT-1). Copy polish is CH-9."""

from __future__ import annotations

import re
from html import escape
from typing import Any

TOP6 = ("WSH", "MIN", "TBL", "TOR", "CHI", "PIT", "MTL")
FINISHED_STATES = frozenset({"OFF", "FINAL", "OFFICIAL"})
TG_LIMIT = 4096
FOOTER_MARK = "—"

TEAM_RU = {
    "ANA": "Дакс",
    "BOS": "Брюинз",
    "BUF": "Сейбрз",
    "CAR": "Харрикейнз",
    "CBJ": "Блю Джекетс",
    "CGY": "Флеймз",
    "CHI": "Блэкхокс",
    "COL": "Эвеланш",
    "DAL": "Старз",
    "DET": "Ред Уингз",
    "EDM": "Ойлерз",
    "FLA": "Пантерз",
    "LAK": "Кингз",
    "MIN": "Уайлд",
    "MTL": "Канадиенс",
    "NJD": "Дэвилз",
    "NSH": "Предаторз",
    "NYI": "Айлендерс",
    "NYR": "Рейнджерс",
    "OTT": "Сенаторз",
    "PHI": "Флайерз",
    "PIT": "Пингвинз",
    "SEA": "Кракен",
    "SJS": "Шаркс",
    "STL": "Блюз",
    "TBL": "Лайтнинг",
    "TOR": "Мейпл Лифс",
    "UTA": "Мамонт",
    "VAN": "Кэнакс",
    "VGK": "Голден Найтс",
    "WPG": "Джетс",
    "WSH": "Кэпиталз",
}

# Город в именительном и винительном: «Торонто принимает Монреаль».
TEAM_CITY = {
    "ANA": ("Анахайм", "Анахайм"),
    "BOS": ("Бостон", "Бостон"),
    "BUF": ("Баффало", "Баффало"),
    "CAR": ("Каролина", "Каролину"),
    "CBJ": ("Коламбус", "Коламбус"),
    "CGY": ("Калгари", "Калгари"),
    "CHI": ("Чикаго", "Чикаго"),
    "COL": ("Колорадо", "Колорадо"),
    "DAL": ("Даллас", "Даллас"),
    "DET": ("Детройт", "Детройт"),
    "EDM": ("Эдмонтон", "Эдмонтон"),
    "FLA": ("Флорида", "Флориду"),
    "LAK": ("Лос-Анджелес", "Лос-Анджелес"),
    "MIN": ("Миннесота", "Миннесоту"),
    "MTL": ("Монреаль", "Монреаль"),
    "NJD": ("Нью-Джерси", "Нью-Джерси"),
    "NSH": ("Нэшвилл", "Нэшвилл"),
    "NYI": ("Нью-Йорк Айлендерс", "Нью-Йорк Айлендерс"),
    "NYR": ("Нью-Йорк Рейнджерс", "Нью-Йорк Рейнджерс"),
    "OTT": ("Оттава", "Оттаву"),
    "PHI": ("Филадельфия", "Филадельфию"),
    "PIT": ("Питтсбург", "Питтсбург"),
    "SEA": ("Сиэтл", "Сиэтл"),
    "SJS": ("Сан-Хосе", "Сан-Хосе"),
    "STL": ("Сент-Луис", "Сент-Луис"),
    "TBL": ("Тампа", "Тампу"),
    "TOR": ("Торонто", "Торонто"),
    "UTA": ("Юта", "Юту"),
    "VAN": ("Ванкувер", "Ванкувер"),
    "VGK": ("Вегас", "Вегас"),
    "WPG": ("Виннипег", "Виннипег"),
    "WSH": ("Вашингтон", "Вашингтон"),
}

SKIP_POST = "нет матчей топ-7 — пост не отправляем"
PRESEASON_MARK = "экспериментально, предсезонка"
WATCH_DEFAULT = "моменты при 5 на 5 и надежность вратарей"

_ABBREV = r"([A-Z]{3})"
_PCT = r"(\d+(?:\.\d+)?%)"
_REC = r"(\d+-\d+-\d+)"
_DEC = r"(\d+\.\d+)"
_RE_XG_SEASON = re.compile(
    rf"^{_ABBREV} stronger 5v5 xG \({_PCT} vs {_PCT} season\)$"
)
_RE_XG_SHORT = re.compile(rf"^{_ABBREV} stronger 5v5 xG$")
_RE_XG_L10 = re.compile(
    rf"^{_ABBREV} better 5v5 xG trend last 10 \({_PCT} vs {_PCT}\)$"
)
_RE_SPECIAL = re.compile(
    rf"^{_ABBREV} better special teams \(PP {_PCT} / PK {_PCT}\)$"
)
_RE_STARTER = re.compile(rf"^{_ABBREV} projected starter (.+) \(Sv% {_DEC}\)$")
_RE_SAVE = re.compile(
    rf"^{_ABBREV} goaltending edge \(team Sv% {_DEC} vs {_DEC}\)$"
)
_RE_FORM = re.compile(rf"^{_ABBREV} hotter form \({_REC} vs {_REC} last 10\)$")
_RE_GDIFF = re.compile(
    rf"^{_ABBREV} better EN-adjusted goal differential "
    rf"\({_DEC} GF / {_DEC} GA per game\)$"
)
_RE_INJURY = re.compile(rf"^{_ABBREV} injury flag \(.+\)$")
_RE_OUT = re.compile(rf"^{_ABBREV} out of playoff race$")
_RE_FADING = re.compile(rf"^{_ABBREV} fading from playoff race$")
_RE_LOCKED = re.compile(rf"^{_ABBREV} playoff spot locked$")
_RE_B2B = re.compile(rf"^{_ABBREV} on back-to-back$")
_RE_LAYOFF = re.compile(rf"^{_ABBREV} first game after a (\d+)-day break$")
_RE_HOME = re.compile(rf"^home ice {_ABBREV}$")

_WHY_RU = (
    (("back-to-back", "b2b"), "второй день подряд"),
    (("special",), "спецбригады"),
    (("goalie", "starter", "goaltend", "sv%"), "надежность вратарей"),
    (("layoff", "break"), "длинная пауза"),
    (("injury",), "травмы"),
    (("hotter form",), "мощнее в последних 10 матчах"),
    (("goal differential",), "разница шайб"),
    (("home ice",), "домашний лёд"),
    (("playoff",), "гонка плей-офф"),
    (("5v5", "xg"), "моменты при 5 на 5"),
)


def team_ru(abbrev: str) -> str:
    return TEAM_RU.get(abbrev, abbrev)


def involves_top6(game: dict[str, Any]) -> bool:
    return game.get("home") in TOP6 or game.get("away") in TOP6


def top6_rank(game: dict[str, Any]) -> int:
    ranks = [TOP6.index(side) for side in (game.get("home"), game.get("away")) if side in TOP6]
    return min(ranks) if ranks else 99


def filter_top6(games: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Keep the channel slate only; one slate → one post, anchors WSH then MIN first."""
    kept = [g for g in games if involves_top6(g)]
    return sorted(kept, key=top6_rank)


def with_preseason(text: str, preseason: bool) -> str:
    """CH-10a: same morning/evening body plus the PRD preseason mark."""
    if not text or not preseason:
        return text
    return f"{PRESEASON_MARK}\n\n{text}"


def is_finished(game: dict[str, Any]) -> bool:
    state = str(game.get("state") or "").upper()
    if state in FINISHED_STATES:
        return True
    return game.get("home_score") is not None and game.get("away_score") is not None


def filter_morning(games: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [g for g in filter_top6(games) if is_finished(g)]


def hero_abbrev(game: dict[str, Any]) -> str:
    home, away = game["home"], game["away"]
    if home in TOP6 and away in TOP6:
        return home if TOP6.index(home) <= TOP6.index(away) else away
    if home in TOP6:
        return home
    return away


def _scores(game: dict[str, Any], hero: str) -> tuple[int, int]:
    home_score = int(game["home_score"])
    away_score = int(game["away_score"])
    if hero == game["home"]:
        return home_score, away_score
    return away_score, home_score


def _fmt_xg(value: float) -> str:
    return f"{value:.1f}".replace(".", ",")


def fmt_pct(p: float) -> str:
    return f"{round(p * 100)}%"


def _outcome_suffix(game: dict[str, Any]) -> str:
    outcome = str(game.get("outcome") or "").upper()
    if outcome == "OT":
        return " (ОТ)"
    if outcome == "SO":
        return " (буллиты)"
    return ""


def _xg_pair(game: dict[str, Any]) -> tuple[float, float] | None:
    xg_home = game.get("xg_home")
    xg_away = game.get("xg_away")
    if xg_home is None or xg_away is None:
        return None
    return float(xg_home), float(xg_away)


def _moments_line(hero: str, game: dict[str, Any], won: bool) -> tuple[str, bool]:
    pair = _xg_pair(game)
    if pair is None:
        return "xG по этой игре ещё нет — смотрим на табло.", False
    xg_home, xg_away = pair
    hero_xg, opp_xg = (xg_home, xg_away) if hero == game["home"] else (xg_away, xg_home)
    total = hero_xg + opp_xg
    if total <= 0:
        return "xG по этой игре ещё нет — смотрим на табло.", False
    share = hero_xg / total
    if won:
        if share >= 0.52:
            verdict = "продавили"
        elif share <= 0.45:
            verdict = "не заслужили"
        else:
            verdict = "равенство"
    elif share >= 0.55:
        verdict = "играли лучше, чем счёт на табло"
    elif share <= 0.45:
        verdict = "тоже слабее"
    else:
        verdict = "равенство"
    xg_line = f"xG при 5 на 5 {_fmt_xg(hero_xg)}–{_fmt_xg(opp_xg)}."
    return f"По моментам — {verdict}. {xg_line}", True


def _meaning_line(name: str, won: bool, deserved: bool | None) -> str:
    if won and deserved is False:
        return f"Для {name} это значит: очки набрали, по игре есть вопросы."
    if won and deserved is None:
        return f"Для {name} это значит: счёт на табло; картину по моментам уточним, когда подтянется xG."
    if won:
        return f"Для {name} это значит: все по делу, взяли своё."
    if deserved is True:
        return f"Для {name} это значит, что табло обмануло, дальше будем смотреть, повторится ли картина."
    return f"Для {name} это значит: очков не взяли, одна ночь — не приговор."


def _city_nom(abbrev: str) -> str:
    return TEAM_CITY.get(abbrev, (team_ru(abbrev), team_ru(abbrev)))[0]


def _b(text: str) -> str:
    return f"<b>{escape(text)}</b>"


def _model_p_hero(game: dict[str, Any], hero: str) -> float | None:
    p_home = game.get("p_home")
    if p_home is None:
        return None
    p_home_f = float(p_home)
    return p_home_f if hero == game["home"] else 1.0 - p_home_f


def format_morning(games: list[dict[str, Any]]) -> str:
    rows = filter_morning(games)
    if not rows:
        return ""
    blocks: list[str] = []
    used_xg = False
    for game in rows:
        hero = hero_abbrev(game)
        hero_score, opp_score = _scores(game, hero)
        won = hero_score > opp_score
        home_score = int(game["home_score"])
        away_score = int(game["away_score"])
        home_name = _city_nom(game["home"])
        away_name = _city_nom(game["away"])
        home_label = _b(home_name) if hero == game["home"] else escape(home_name)
        away_label = _b(away_name) if hero == game["away"] else escape(away_name)
        headline = (
            f"⚡ {home_label} {home_score}:{away_score} {away_label}"
            f"{_outcome_suffix(game)} ⚡"
        )
        board = "победа" if won else "поражение"
        moments, has_xg = _moments_line(hero, game, won)
        used_xg = used_xg or has_xg
        deserved: bool | None
        if not has_xg:
            deserved = None
        else:
            deserved = "не заслужили" not in moments and won
            if not won:
                deserved = "играли лучше, чем счёт на табло" in moments
        body = (
            f"{headline}\n\n"
            f"🚨 Счёт на табло: {_b(board)}. {escape(moments)}\n\n"
            f"💡 {escape(_meaning_line(team_ru(hero), won, deserved))} 💡"
        )
        blocks.append(body)
    body = "\n\n".join(blocks)
    if not used_xg:
        return body
    return body + f"\n\n{FOOTER_MARK}\nxG: MoneyPuck"


def _has_cyrillic(text: str) -> bool:
    return any("а" <= ch.lower() <= "я" or ch.lower() == "ё" for ch in text)


def _ru_pct(value: str) -> str:
    return value.replace(".", ",")


def _ru_num(value: str) -> str:
    return value.replace(".", ",")


def _translate_why_en(raw: str) -> str:
    m = _RE_XG_SEASON.match(raw)
    if m:
        team, left, right = team_ru(m[1]), _ru_pct(m[2]), _ru_pct(m[3])
        return f"моменты при 5 на 5 — {team} сильнее ({left} против {right} за сезон)"
    m = _RE_XG_SHORT.match(raw)
    if m:
        return f"моменты при 5 на 5 — {team_ru(m[1])} сильнее"
    m = _RE_XG_L10.match(raw)
    if m:
        team, left, right = team_ru(m[1]), _ru_pct(m[2]), _ru_pct(m[3])
        return (
            f"доля моментов при 5 на 5 за последние 10 — {team} {left}, "
            f"соперник {right}"
        )
    m = _RE_SPECIAL.match(raw)
    if m:
        team, pp, pk = team_ru(m[1]), _ru_pct(m[2]), _ru_pct(m[3])
        return f"спецбригады — {team} сильнее (большинство {pp}, меньшинство {pk})"
    m = _RE_STARTER.match(raw)
    if m:
        return f"вратари: {team_ru(m[1])} лучше"
    m = _RE_SAVE.match(raw)
    if m:
        return f"вратари: {team_ru(m[1])} лучше"
    m = _RE_FORM.match(raw)
    if m:
        return (
            f"{_city_nom(m[1])} мощнее в последних 10 матчах "
            f"({m[2]} против {m[3]})"
        )
    m = _RE_GDIFF.match(raw)
    if m:
        team, gf, ga = team_ru(m[1]), _ru_num(m[2]), _ru_num(m[3])
        return (
            f"{team} лучше по разнице шайб "
            f"({gf} забитых / {ga} пропущенных за матч)"
        )
    m = _RE_INJURY.match(raw)
    if m:
        return f"травмы: {team_ru(m[1])}"
    m = _RE_OUT.match(raw)
    if m:
        return f"{team_ru(m[1])} вне гонки плей-офф"
    m = _RE_FADING.match(raw)
    if m:
        return f"{team_ru(m[1])} теряет шансы на плей-офф"
    m = _RE_LOCKED.match(raw)
    if m:
        return f"{team_ru(m[1])} уже обеспечил плей-офф"
    m = _RE_B2B.match(raw)
    if m:
        return f"{team_ru(m[1])} играют второй день подряд"
    m = _RE_LAYOFF.match(raw)
    if m:
        return f"{team_ru(m[1])} после паузы {m[2]} дней"
    m = _RE_HOME.match(raw)
    if m:
        return f"домашний лёд: {team_ru(m[1])}"
    low = raw.lower()
    for keys, ru in _WHY_RU:
        if any(key in low for key in keys):
            return ru
    return ""


def why_ru(item: str) -> str:
    raw = item.strip()
    if not raw:
        return ""
    if _has_cyrillic(raw):
        return raw
    return _translate_why_en(raw)


_RE_ROW_SEASON = re.compile(
    r"^моменты при 5 на 5 — (.+) сильнее \((.+) против (.+) за сезон\)$"
)
_RE_ROW_L10 = re.compile(
    r"^доля моментов при 5 на 5 за последние 10 — "
    r"(.+?) (\d+,\d+%), соперник (\d+,\d+%)$"
)
_RE_ROW_GDIFF = re.compile(
    r"^.+ лучше по разнице шайб \((.+) забитых / (.+) пропущенных за матч\)$"
)
_RE_ROW_HOME = re.compile(r"^домашний лёд: (.+)$")
_RE_ROW_XG_SHORT = re.compile(r"^моменты при 5 на 5 — (.+) сильнее$")
_ROW_RANK = {
    "xG% 5-на-5": 0,
    "5 на 5": 1,
    "Голы за матч/оценка модели": 2,
    "5 на 5, последние 10": 3,
    "домашний лёд": 4,
}


def _watch_parts(game: dict[str, Any]) -> list[str]:
    parts: list[str] = []
    seen: set[str] = set()
    xg_part = ""
    for item in game.get("why") or []:
        ru = why_ru(str(item))
        if not ru or ru in seen:
            continue
        seen.add(ru)
        if "моменты при 5 на 5" in ru and not xg_part:
            xg_part = ru
        parts.append(ru)
    if xg_part and xg_part not in parts[:3]:
        parts = [xg_part] + [item for item in parts if item != xg_part]
    return parts[:3]


def _factor_row(text: str) -> tuple[str, str]:
    matched = _RE_ROW_SEASON.match(text)
    if matched:
        team, left, right = matched.groups()
        return "xG% 5-на-5", f"{team} {left}, соперник {right}"
    matched = _RE_ROW_L10.match(text)
    if matched:
        team, left, right = matched.groups()
        return "5 на 5, последние 10", f"{team} {left}, соперник {right}"
    matched = _RE_ROW_GDIFF.match(text)
    if matched:
        scored, allowed = matched.groups()
        return "Голы за матч/оценка модели", f"{scored} / {allowed}"
    matched = _RE_ROW_HOME.match(text)
    if matched:
        return "домашний лёд", matched.group(1)
    matched = _RE_ROW_XG_SHORT.match(text)
    if matched:
        return "5 на 5", f"{matched.group(1)} сильнее"
    if " — " in text:
        label, value = text.split(" — ", 1)
        return label, value
    if ": " in text:
        label, value = text.split(": ", 1)
        return label, value
    return text, ""


def _order_rows(rows: list[tuple[str, str]]) -> list[tuple[str, str]]:
    ranked = sorted(
        enumerate(rows),
        key=lambda item: (_ROW_RANK.get(item[1][0], 10 + item[0]), item[0]),
    )
    return [row for _, row in ranked]


def watch_line(game: dict[str, Any]) -> str:
    parts = _watch_parts(game)
    if not parts:
        return WATCH_DEFAULT
    return "; ".join(parts)


def watch_table(game: dict[str, Any]) -> str:
    parts = _watch_parts(game)
    if not parts:
        return escape(WATCH_DEFAULT)
    rows = _order_rows([_factor_row(part) for part in parts])
    # «5 на 5, последние 10» задаёт ширину, даже если этой строки в матче нет.
    width = max(22, *(len(label) + 2 for label, _ in rows))
    lines = ["показатель".ljust(width) + "цифры"]
    lines.extend(label.ljust(width) + value for label, value in rows)
    return "<pre>" + escape("\n".join(lines)) + "</pre>"


def _p_home_away(game: dict[str, Any]) -> tuple[float, float] | None:
    p_home = game.get("p_home")
    if p_home is None:
        return None
    p_home_f = float(p_home)
    p_away = game.get("p_away")
    p_away_f = float(p_away) if p_away is not None else 1.0 - p_home_f
    return p_home_f, p_away_f


def _city_html(abbrev: str, *, guest: bool = False) -> str:
    nom, acc = TEAM_CITY.get(abbrev, (team_ru(abbrev), team_ru(abbrev)))
    name = acc if guest else nom
    if abbrev in TOP6:
        return _b(name)
    return escape(name)


def format_evening(games: list[dict[str, Any]]) -> str:
    rows = filter_top6(games)
    if not rows:
        return ""
    blocks: list[str] = []
    for game in rows:
        home = game["home"]
        away = game["away"]
        line = (
            f"⚡ Сегодня ночью {_city_html(home)} "
            f"принимает {_city_html(away, guest=True)}. ⚡"
        )
        watch = "🍿 " + _b("На что смотреть") + " 🍿\n" + watch_table(game)
        pair = _p_home_away(game)
        chunk = f"{line}\n\n{watch}"
        if pair is not None:
            p_home, p_away = pair
            chunk += (
                f"\n💡 {_b('Ориентир модели на победу:')} "
                f"{_city_html(home)} {fmt_pct(p_home)} / "
                f"{_city_html(away)} {fmt_pct(p_away)}. 💡"
            )
        blocks.append(chunk)
    return "\n\n".join(blocks) + "\n\n⚠️ Прогноз модели, а не гарантия результата. Все попадания и ошибки фиксируются публично"


def morning_lead(text: str) -> str:
    """Headline + first body paragraph — PRD: no % and no «прогноз» here."""
    parts = [p for p in text.split("\n\n") if p and p != FOOTER_MARK]
    return "\n\n".join(parts[:2])


def split_telegram(text: str, limit: int = TG_LIMIT) -> list[str]:
    if len(text) <= limit:
        return [text]
    chunks: list[str] = []
    remaining = text
    while remaining:
        if len(remaining) <= limit:
            chunks.append(remaining)
            break
        window = remaining[:limit]
        cut = window.rfind("\n\n")
        if cut < max(limit // 4, 1):
            chunks.append(remaining[:limit])
            remaining = remaining[limit:]
            continue
        chunks.append(remaining[:cut])
        remaining = remaining[cut + 2 :]
    return chunks
