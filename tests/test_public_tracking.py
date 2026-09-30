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


def test_result_hit_miss():
    fact, hit = trk.result_labels("WSH", "PHI", 4, 3, "WSH")
    assert fact == "4–3"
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
    assert rows[0]["факт"] == "4–3"
