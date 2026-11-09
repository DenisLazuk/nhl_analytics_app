from datetime import date
from pathlib import Path

import pred_log
import public_tracking as trk


def test_build_tracking_row_pending():
    pred = {
        "date": "2026-03-31",
        "home": "WSH",
        "away": "PHI",
        "p_home": "0.540000",
        "p_away": "0.460000",
        "confidence": "medium",
        "lean": "WSH",
        "top6": "1",
    }

    def no_result(_d, _h, _a):
        return None

    row = trk.build_tracking_row(pred, existing=None, get_result=no_result)
    assert row["прогноз"] == "WSH"
    assert row["вероятность"] == "54,0%"
    assert row["факт"] == ""
    assert row["hit_miss"] == "ожидание"
    assert row["топ6"] == "да"
    assert row["сезон"] == "2025-2026"


def test_season_label():
    assert trk.season_label(date(2026, 3, 31)) == "2025-2026"
    assert trk.season_label(date(2026, 10, 1)) == "2026-2027"


def test_live_tie_stays_pending():
    pred = {
        "date": "2026-10-06",
        "home": "LAK",
        "away": "FLA",
        "p_home": "0.54",
        "p_away": "0.46",
        "confidence": "medium",
        "lean": "LAK",
        "top6": "0",
    }

    def still_tied(_d, _h, _a):
        return {"home_score": 1, "away_score": 1, "state": "LIVE"}

    row = trk.build_tracking_row(pred, existing=None, get_result=still_tied)
    assert row["факт"] == ""
    assert row["hit_miss"] == "ожидание"


def test_away_win_is_a_miss_for_the_home_pick():
    pred = {
        "date": "2026-10-06",
        "home": "LAK",
        "away": "FLA",
        "p_home": "0.54",
        "p_away": "0.46",
        "confidence": "medium",
        "lean": "LAK",
        "top6": "0",
    }

    def final(_d, _h, _a):
        return {"home_score": 1, "away_score": 2, "state": "OFF"}

    row = trk.build_tracking_row(pred, existing=None, get_result=final)
    assert row["факт"] == "2–1"
    assert row["hit_miss"] == "нет"


def test_result_from_db_replaces_a_live_tie(tmp_path: Path, monkeypatch):
    from nhl_store.db import init_schema

    db = tmp_path / "nhl.db"
    init_schema(db)
    import sqlite3

    with sqlite3.connect(db) as conn:
        conn.execute("INSERT INTO teams (abbrev) VALUES ('LAK'), ('FLA')")
        conn.execute(
            """
            INSERT INTO games (
                game_id, game_date, home_abbrev, away_abbrev, home_score, away_score, state
            ) VALUES (2026020052, '2026-10-06', 'LAK', 'FLA', 1, 1, 'LIVE')
            """
        )

    def final_board(_slate):
        return [
            {
                "game_id": 2026020052,
                "season": 20262027,
                "game_type": 2,
                "home": "LAK",
                "away": "FLA",
                "home_score": 1,
                "away_score": 2,
                "state": "OFF",
                "outcome": "REG",
                "start_time_utc": "2026-10-07T02:00:00Z",
                "venue": "Crypto.com Arena",
            }
        ]

    monkeypatch.setattr("nhl_store.loaders.get_schedule", final_board)
    outcome = trk.result_from_db(date(2026, 10, 6), "LAK", "FLA", db_path=db)
    assert outcome == {"home_score": 1, "away_score": 2, "state": "OFF"}


def test_result_hit_miss():
    fact, hit = trk.result_labels("WSH", "PHI", 4, 3, "WSH")
    assert fact == "3–4"
    assert hit == "да"
    fact, hit = trk.result_labels("WSH", "PHI", 2, 5, "WSH")
    assert hit == "нет"


def test_sync_from_predictions(tmp_path: Path):
    data_dir = tmp_path
    pred_log.write_log(
        date(2026, 3, 31),
        [
            {
                "home": "WSH",
                "away": "PHI",
                "p_home": 0.54,
                "p_away": 0.46,
                "confidence": "medium",
                "why": ["xG"],
                "lean": "WSH",
            }
        ],
        data_dir=data_dir,
    )

    def finished(_d, home, away):
        return {"home_score": 4, "away_score": 3, "state": "OFF"}

    report = trk.sync_tracking(data_dir=data_dir, get_result=finished)
    assert report.rows == 1
    assert report.resolved == 1
    rows = trk.read_tracking(report.path)
    assert rows[0]["hit_miss"] == "да"
    assert rows[0]["факт"] == "3–4"
