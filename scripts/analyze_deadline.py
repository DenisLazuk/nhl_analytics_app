#!/usr/bin/env python
"""Trade-deadline effect study across seasons.

Hypothesis: model accuracy drops for ~4 weeks after the trade deadline because
season-long team stats stop describing freshly reshuffled rosters.

Reads per-game backtest results (data/backtest_{season}.csv, produced by
backtest.py) and compares accuracy/Brier in windows relative to each season's
trade deadline.

Usage:
  python scripts/analyze_deadline.py
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import pandas as pd

from season_calendar import TRADE_DEADLINES

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

DEADLINES = {season: date.fromisoformat(iso) for season, iso in TRADE_DEADLINES.items()}
WINDOW_DAYS = 28


def load_season(season: int) -> pd.DataFrame | None:
    path = DATA_DIR / f"backtest_{season}.csv"
    if not path.exists():
        print(f"[skip] {path} not found - run backtest.py for season {season}",
              file=sys.stderr)
        return None
    df = pd.read_csv(path, parse_dates=["date"])
    deadline = pd.Timestamp(DEADLINES[season])
    df["season"] = season
    df["days_from_dl"] = (df["date"] - deadline).dt.days
    df["window"] = "baseline"
    df.loc[df["days_from_dl"].between(-WINDOW_DAYS, 0), "window"] = "pre_4w"
    df.loc[df["days_from_dl"].between(1, WINDOW_DAYS), "window"] = "post_4w"
    return df


def agg(group: pd.DataFrame) -> pd.Series:
    return pd.Series({
        "games": len(group),
        "accuracy": group["hit"].mean(),
        "brier": group["brier"].mean(),
    })


def main() -> None:
    frames = [df for s in sorted(DEADLINES) if (df := load_season(s)) is not None]
    if not frames:
        return
    all_df = pd.concat(frames, ignore_index=True)
    pd.set_option("display.width", 130)
    pd.set_option("display.float_format", lambda v: f"{v:.3f}")

    print("=== BY SEASON x WINDOW (accuracy) ===")
    pivot = all_df.pivot_table(index="season", columns="window", values="hit",
                               aggfunc="mean")
    counts = all_df.pivot_table(index="season", columns="window", values="hit",
                                aggfunc="size")
    order = ["baseline", "pre_4w", "post_4w"]
    table = pivot[order].copy()
    table["post_minus_baseline"] = table["post_4w"] - table["baseline"]
    table["games_post"] = counts["post_4w"]
    print(table)

    print("\n=== POOLED ACROSS SEASONS ===")
    pooled = all_df.groupby("window").apply(agg, include_groups=False).loc[order]
    print(pooled)
    base = pooled.loc["baseline"]
    post = pooled.loc["post_4w"]
    # normal-approximation std error for the accuracy difference
    se = (base["accuracy"] * (1 - base["accuracy"]) / base["games"]
          + post["accuracy"] * (1 - post["accuracy"]) / post["games"]) ** 0.5
    diff = post["accuracy"] - base["accuracy"]
    print(f"\npost_4w vs baseline: {diff:+.3f} (SE {se:.3f}, z = {diff / se:.2f})")

    print("\n=== POOLED BY WEEK RELATIVE TO DEADLINE ===")
    near = all_df[all_df["days_from_dl"].between(-WINDOW_DAYS, 2 * WINDOW_DAYS)].copy()
    near["week"] = (near["days_from_dl"] // 7).astype(int)
    print(near.groupby("week").apply(agg, include_groups=False))


if __name__ == "__main__":
    main()
