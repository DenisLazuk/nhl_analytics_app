"""Season team aggregates (GF/GA, PP%, PK%, shots) from stats REST."""

from __future__ import annotations

import difflib
from datetime import date, timedelta

from .client import STATS_REST, get_json

NAME_ALIASES = {"Utah Hockey Club": "UTA", "Utah Mammoth": "UTA"}


def _map_franchise(fname: str, name_to_abbrev: dict[str, str]) -> str | None:
    if fname in name_to_abbrev:
        return name_to_abbrev[fname]
    if fname in NAME_ALIASES:
        return NAME_ALIASES[fname]
    match = difflib.get_close_matches(fname, list(name_to_abbrev), n=1, cutoff=0.4)
    return name_to_abbrev[match[0]] if match else None


def get_team_summary(
    date_from: str,
    date_to: str,
    standings: dict[str, dict],
) -> dict[str, dict]:
    """Team summary over regular-season games in [date_from, date_to]."""
    params = {
        "isAggregate": "true",
        "isGame": "true",
        "limit": "-1",
        "cayenneExp": (
            f"gameDate<='{date_to} 23:59:59' and gameDate>='{date_from}' and gameTypeId=2"
        ),
    }
    d = get_json(f"{STATS_REST}/team/summary", params=params)
    name_to_abbrev = {v["name"]: k for k, v in standings.items()}
    out = {}
    for row in d.get("data", []):
        abbrev = _map_franchise(row.get("franchiseName", ""), name_to_abbrev)
        if abbrev is None:
            continue
        sa_pg = row.get("shotsAgainstPerGame") or 0.0
        ga_pg = row.get("goalsAgainstPerGame") or 0.0
        out[abbrev] = {
            "gp": row.get("gamesPlayed", 0),
            "gf_pg": row.get("goalsForPerGame", 0.0),
            "ga_pg": ga_pg,
            "sf_pg": row.get("shotsForPerGame", 0.0),
            "sa_pg": sa_pg,
            "pp": row.get("powerPlayPct", 0.0),
            "pk": row.get("penaltyKillPct", 0.0),
            "fow": row.get("faceoffWinPct", 0.0),
            "sv": (1.0 - ga_pg / sa_pg) if sa_pg else 0.9,
        }
    return out


def get_team_summary_asof(slate_date: date, standings: dict[str, dict]) -> dict[str, dict]:
    cutoff = (slate_date - timedelta(days=1)).isoformat()
    return get_team_summary(f"{slate_date.year - 1}-09-01", cutoff, standings)
