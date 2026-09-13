"""Top-6 filter and morning/evening channel templates (BOT-1). Copy polish is CH-9."""

from __future__ import annotations

from typing import Any

TOP6 = ("WSH", "MIN", "TBL", "TOR", "CHI", "PIT")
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

SKIP_POST = "нет матчей топ-6 — пост не отправляем"

_WHY_RU = (
    (("back-to-back", "b2b"), "бэк-ту-бэк"),
    (("special",), "спецбригады"),
    (("goalie", "starter", "goaltend", "sv%"), "надежность вратарей"),
    (("layoff", "break"), "длинная пауза"),
    (("injury",), "травмы"),
    (("5v5", "xg"), "форма 5v5"),
)


def team_ru(abbrev: str) -> str:
    return TEAM_RU.get(abbrev, abbrev)


def involves_top6(game: dict[str, Any]) -> bool:
    return game.get("home") in TOP6 or game.get("away") in TOP6


def top6_rank(game: dict[str, Any]) -> int:
    ranks = [TOP6.index(side) for side in (game.get("home"), game.get("away")) if side in TOP6]
    return min(ranks) if ranks else 99


def filter_top6(games: list[dict[str, Any]]) -> list[dict[str, Any]]:
    kept = [g for g in games if involves_top6(g)]
    return sorted(kept, key=top6_rank)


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
        return "xG по этой игре ещё нет — смотрим табло.", False
    xg_home, xg_away = pair
    hero_xg, opp_xg = (xg_home, xg_away) if hero == game["home"] else (xg_away, xg_home)
    total = hero_xg + opp_xg
    if total <= 0:
        return "xG по этой игре ещё нет — смотрим табло.", False
    share = hero_xg / total
    if won:
        if share >= 0.52:
            verdict = "продавили"
        elif share <= 0.45:
            verdict = "не заслужили"
        else:
            verdict = "ровнее"
    elif share >= 0.55:
        verdict = "играли лучше, чем счёт на табло"
    elif share <= 0.45:
        verdict = "по моментам тоже слабее"
    else:
        verdict = "ровнее"
    xg_line = f"5v5 xG {_fmt_xg(hero_xg)}–{_fmt_xg(opp_xg)}."
    return f"По моментам — {verdict}. {xg_line}", True


def _meaning_line(name: str, won: bool, deserved: bool | None) -> str:
    if won and deserved is False:
        return f"Для {name} это значит: очки есть, по игре — вопрос к следующей ночи."
    if won and deserved is None:
        return f"Для {name} это значит: счёт есть; картину по моментам уточним, когда подтянется xG."
    if won:
        return f"Для {name} это значит: ночь закрыта по делу, не «украли»."
    if deserved is True:
        return f"Для {name} это значит, что табло обмануло — смотрим, повторится ли картина."
    return f"Для {name} это значит: очков не взяли; одна ночь — не приговор."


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
    footer_bits: list[str] = []
    for game in rows:
        hero = hero_abbrev(game)
        opp = game["away"] if hero == game["home"] else game["home"]
        hero_score, opp_score = _scores(game, hero)
        won = hero_score > opp_score
        name = team_ru(hero)
        headline = f"{name.upper()} {hero_score}:{opp_score} {team_ru(opp)}{_outcome_suffix(game)}"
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
            f"Счёт на табло: {board}. {moments}\n\n"
            f"{_meaning_line(name, won, deserved)}"
        )
        blocks.append(body)
        p_hero = _model_p_hero(game, hero)
        if p_hero is not None:
            footer_bits.append(f"{hero} ~{fmt_pct(p_hero)}")
    footer = "Не финансовый совет"
    if footer_bits:
        footer = "Модель до матча (не лид): " + "; ".join(footer_bits) + ". " + footer
    if used_xg:
        footer += "\nxG: MoneyPuck"
    return "\n\n".join(blocks) + f"\n\n{FOOTER_MARK}\n{footer}"


def _has_cyrillic(text: str) -> bool:
    return any("а" <= ch.lower() <= "я" or ch.lower() == "ё" for ch in text)


def why_ru(item: str) -> str:
    raw = item.strip()
    if not raw:
        return raw
    if _has_cyrillic(raw):
        return raw
    low = raw.lower()
    for keys, ru in _WHY_RU:
        if any(key in low for key in keys):
            return ru
    return raw


def watch_line(game: dict[str, Any]) -> str:
    why = game.get("why") or []
    parts = [why_ru(str(item)) for item in why[:2] if str(item).strip()]
    if not parts:
        return "форма 5v5 и надежность вратарей"
    return "; ".join(parts)


def _p_home_away(game: dict[str, Any]) -> tuple[float, float] | None:
    p_home = game.get("p_home")
    if p_home is None:
        return None
    p_home_f = float(p_home)
    p_away = game.get("p_away")
    p_away_f = float(p_away) if p_away is not None else 1.0 - p_home_f
    return p_home_f, p_away_f


def format_evening(games: list[dict[str, Any]]) -> str:
    rows = filter_top6(games)
    if not rows:
        return ""
    blocks: list[str] = []
    for game in rows:
        line = f"Сегодня ночью: {game['away']} @ {game['home']}"
        watch = f"На что смотреть: {watch_line(game)}."
        pair = _p_home_away(game)
        chunk = f"{line}\n\n{watch}"
        if pair is not None:
            p_home, p_away = pair
            chunk += (
                f"\nОриентир модели: {game['home']} {fmt_pct(p_home)} / "
                f"{game['away']} {fmt_pct(p_away)} (не гарантия)."
            )
        blocks.append(chunk)
    return "\n\n".join(blocks) + "\n\n⚠️ Аналитика, не призыв ставить"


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
