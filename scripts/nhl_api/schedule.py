"""Schedule and scores from api-web NHL scoreboard."""

from __future__ import annotations

from datetime import date

from .client import API_WEB, get_json


def _parse_game(g: dict) -> dict:
    home = g["homeTeam"]
    away = g["awayTeam"]
    return {
        "game_id": g["id"],
        "season": g.get("season"),
        "game_type": g.get("gameType", 2),
        "home": home["abbrev"],
        "away": away["abbrev"],
        "home_score": home.get("score"),
        "away_score": away.get("score"),
        "outcome": (g.get("gameOutcome") or {}).get("lastPeriodType"),
        "state": g.get("gameState"),
        "start_time_utc": g.get("startTimeUTC"),
        "venue": (g.get("venue") or {}).get("default"),
    }


_SETTLED = frozenset({"OFF", "FINAL", "OFFICIAL"})


def _scheduled(payload: dict, game_type: int) -> list[dict]:
    games = []
    for raw in payload.get("games", []):
        if raw.get("gameType", 2) != game_type:
            continue
        games.append(_parse_game(raw))
    return games


def get_schedule(slate_date: date, *, game_type: int = 2) -> list[dict]:
    """Regular-season games on the NHL calendar date (api-web scoreboard).

    A cached board that still has an unfinished game is fetched again. Final
    days stay in the file cache.
    """
    url = f"{API_WEB}/score/{slate_date.isoformat()}"
    games = _scheduled(get_json(url), game_type)
    pending = [game for game in games if str(game.get("state") or "").upper() not in _SETTLED]
    if not pending:
        return games
    return _scheduled(get_json(url, use_cache=False), game_type)


def get_slate(slate_date: date) -> list[dict]:
    """Backward-compatible alias: schedule rows without extra metadata keys."""
    return [
        {k: v for k, v in g.items()
         if k in ("home", "away", "home_score", "away_score", "outcome", "state")}
        for g in get_schedule(slate_date)
    ]


def teams_played_on(d: date) -> set[str]:
    games = get_schedule(d)
    return {g["home"] for g in games} | {g["away"] for g in games}
