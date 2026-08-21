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


def get_schedule(slate_date: date, *, game_type: int = 2) -> list[dict]:
    """Regular-season games on the NHL calendar date (api-web scoreboard)."""
    d = get_json(f"{API_WEB}/score/{slate_date.isoformat()}")
    games = []
    for g in d.get("games", []):
        if g.get("gameType", 2) != game_type:
            continue
        games.append(_parse_game(g))
    return games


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
