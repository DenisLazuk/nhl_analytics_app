#!/usr/bin/env python
"""Season calendar: structural events that can affect the model.

Holds manually curated dates (trade deadlines) and auto-detects the rest from
local MoneyPuck game data: season start/end and league-wide pauses (holiday
break, All-Star weekend, Olympics, COVID postponement windows...).

The calendar is stored in data/calendar.json and is used for:
  * diagnostics - segmenting backtest metrics around events (analyze_deadline.py)
  * risk flags  - long team layoffs feed the model's rust flag (nhl_predict.py)

Usage:
  python scripts/season_calendar.py --build 2021 2022 2023 2024 2025
  python scripts/season_calendar.py            # print current calendar
"""

from __future__ import annotations

import argparse
import json
from datetime import date, datetime, timedelta
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
CALENDAR_PATH = DATA_DIR / "calendar.json"

# Manually curated: NHL trade deadlines (season = starting year)
TRADE_DEADLINES = {
    2021: "2022-03-21",
    2022: "2023-03-03",
    2023: "2024-03-08",
    2024: "2025-03-07",
    2025: "2026-03-06",
}

PAUSE_MIN_DAYS = 4  # league-wide gap of this many days without games = pause


def _to_date(yyyymmdd: int) -> date:
    return datetime.strptime(str(yyyymmdd), "%Y%m%d").date()


def build_season(season: int) -> dict | None:
    """Derive season span and league-wide pauses from local MoneyPuck data."""
    import pandas as pd
    path = DATA_DIR / f"mp_team_games_{season}.csv"
    if not path.exists():
        print(f"[skip] {path} not found - run a backtest for season {season} first")
        return None
    df = pd.read_csv(path, usecols=["gameDate"])
    days = sorted({_to_date(d) for d in df["gameDate"].unique()})
    pauses = []
    for prev, nxt in zip(days, days[1:]):
        gap = (nxt - prev).days
        if gap > PAUSE_MIN_DAYS:
            pauses.append({
                "last_game": prev.isoformat(),
                "next_game": nxt.isoformat(),
                "days_without_games": gap - 1,
            })
    return {
        "season_start": days[0].isoformat(),
        "season_end": days[-1].isoformat(),
        "trade_deadline": TRADE_DEADLINES.get(season),
        "pauses": pauses,
    }


def build_calendar(seasons: list[int]) -> dict:
    cal = load_calendar()
    for season in seasons:
        entry = build_season(season)
        if entry:
            cal[str(season)] = entry
    DATA_DIR.mkdir(exist_ok=True)
    CALENDAR_PATH.write_text(
        json.dumps(cal, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"calendar written -> {CALENDAR_PATH}")
    return cal


def load_calendar() -> dict:
    if CALENDAR_PATH.exists():
        return json.loads(CALENDAR_PATH.read_text(encoding="utf-8"))
    return {}


def trade_deadline(season: int) -> date | None:
    iso = TRADE_DEADLINES.get(season)
    return date.fromisoformat(iso) if iso else None


def pauses(season: int) -> list[tuple[date, date]]:
    """League-wide pauses as (last game before, first game after) pairs."""
    entry = load_calendar().get(str(season), {})
    return [(date.fromisoformat(p["last_game"]), date.fromisoformat(p["next_game"]))
            for p in entry.get("pauses", [])]


def days_since_pause(d: date, season: int) -> int | None:
    """Days since the league resumed after the most recent pause before `d`."""
    past = [p for p in pauses(season) if p[1] <= d]
    if not past:
        return None
    return (d - max(p[1] for p in past)).days


def main() -> None:
    ap = argparse.ArgumentParser(description="Season calendar builder")
    ap.add_argument("--build", nargs="+", type=int, metavar="SEASON",
                    help="(re)build calendar entries for these seasons")
    args = ap.parse_args()
    if args.build:
        cal = build_calendar(args.build)
    else:
        cal = load_calendar()
    for season, entry in sorted(cal.items()):
        print(f"\nseason {season}: {entry['season_start']} .. {entry['season_end']}"
              f" | deadline {entry.get('trade_deadline')}")
        for p in entry["pauses"]:
            print(f"  pause: {p['last_game']} -> {p['next_game']} "
                  f"({p['days_without_games']} days without games)")


if __name__ == "__main__":
    main()
