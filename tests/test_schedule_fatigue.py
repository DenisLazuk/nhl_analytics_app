import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

PATH = Path(__file__).resolve().parents[1] / "scripts" / "analyze_schedule_fatigue.py"
SPEC = importlib.util.spec_from_file_location("schedule_fatigue", PATH)
study = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(study)


def test_distance_known_and_symmetric():
    assert study.haversine(0, 0, 0, 0) == 0
    assert study.haversine(0, 0, 0, 1) == pytest.approx(111.195, abs=.01)
    assert study.haversine(40, -74, 41, -87) == pytest.approx(study.haversine(41, -87, 40, -74))


def test_timezones_use_same_instant_across_dst():
    instant = pd.Timestamp("2026-03-08T23:00:00Z")
    assert study.timezone_change("America/New_York", "US/Eastern", instant) == 0
    assert study.timezone_change("America/Chicago", "America/New_York", instant) == 1
    assert study.timezone_change("America/New_York", "America/Chicago", instant) == -1


def test_back_to_back_season_reset_and_neutral(monkeypatch):
    monkeypatch.setattr(study, "geography", lambda: {
        "Pittsburgh|US": {"latitude": 40.44, "longitude": -80},
        "Chicago|US": {"latitude": 41.88, "longitude": -87.63},
    })
    games = pd.DataFrame([
        dict(game_id=i, season=season, date=date, home="PIT", away="CHI",
             home_score=3, away_score=2, outcome="OT", start=date + "T23:00:00Z",
             venue="PPG Paints Arena", timezone="US/Eastern", neutral=neutral)
        for i, season, date, neutral in [
            (1, 2025, "2026-03-07", False), (2, 2025, "2026-03-08", False),
            (3, 2025, "2026-03-10", True), (4, 2025, "2026-03-11", False),
            (5, 2026, "2026-09-29", False),
        ]])
    data = study.schedule_features(games)
    pit = data[data.team == "PIT"].set_index("game_id")
    assert np.isnan(pit.loc[1, "gap"])
    assert pit.loc[2, "b2b"] == 1
    assert pit.loc[2, "distance_km"] == 0
    assert pit.loc[2, "zone_shift"] == 0
    assert pit.loc[2, "eligible"]
    assert not pit.loc[3, "eligible"]
    assert not pit.loc[4, "eligible"]
    assert np.isnan(pit.loc[5, "gap"])
    assert not pit.loc[5, "eligible"]
    assert data.loc[data.team == "CHI", "points"].eq(1).all()
    assert data.groupby("game_id").win.sum().eq(1).all()
