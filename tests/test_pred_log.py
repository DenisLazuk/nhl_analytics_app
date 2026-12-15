from __future__ import annotations

import csv
from datetime import date
from pathlib import Path

import channel_format as fmt
import log_predictions as writer
import pred_log
import publish_channel as pub

DAY = date(2026, 3, 31)

WSH = {
    "home": "WSH",
    "away": "PHI",
    "p_home": 0.54,
    "p_away": 0.46,
    "total_goals": 6.1,
    "confidence": "medium",
    "why": ["5v5 xG", "B2B"],
    "lean": "WSH",
}
VAN = {
    "home": "EDM",
    "away": "VAN",
    "p_home": 0.57,
    "p_away": 0.43,
    "total_goals": 6.4,
    "confidence": "medium",
    "why": ["5v5 xG"],
    "lean": "EDM",
}
WSH_SCORE = {
    "home": "WSH",
    "away": "PHI",
    "home_score": 4,
    "away_score": 3,
    "state": "OFF",
    "outcome": "OT",
    "xg_home": 2.8,
    "xg_away": 2.1,
}


def test_write_log_replaces_same_date(tmp_path: Path):
    data_dir = tmp_path
    pred_log.write_log(DAY, [WSH, VAN], data_dir=data_dir, generated_at="2026-03-31T18:00:00+00:00")
    pred_log.write_log(
        DAY,
        [{**WSH, "p_home": 0.61, "p_away": 0.39}],
        data_dir=data_dir,
        generated_at="2026-03-31T19:00:00+00:00",
    )
    later = date(2026, 4, 1)
    pred_log.write_log(later, [VAN], data_dir=data_dir, generated_at="2026-04-01T18:00:00+00:00")

    payload = pred_log.read_log(DAY, data_dir=data_dir)
    assert payload is not None
    assert len(payload["games"]) == 1
    assert payload["games"][0]["p_home"] == 0.61

    with pred_log.csv_path(data_dir=data_dir).open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    dates = [row["date"] for row in rows]
    assert dates.count("2026-03-31") == 1
    assert dates.count("2026-04-01") == 1
    assert {row["home"] for row in rows if row["date"] == "2026-03-31"} == {"WSH"}


def test_read_log_missing_is_none(tmp_path: Path):
    assert pred_log.read_log(DAY, data_dir=tmp_path) is None


def test_merge_predictions_copies_model_fields():
    merged = pred_log.merge_predictions([WSH_SCORE], [WSH, VAN])
    assert merged[0]["home_score"] == 4
    assert merged[0]["p_home"] == 0.54
    assert merged[0]["why"] == ["5v5 xG", "B2B"]


def test_morning_from_log_has_percent_only_after_footer(tmp_path: Path, monkeypatch):
    pred_log.write_log(DAY, [WSH, VAN], data_dir=tmp_path)
    monkeypatch.setattr(pub, "load_slate_from_store", lambda _d: [WSH_SCORE, {**VAN, "home_score": 4, "away_score": 2, "state": "OFF"}])
    monkeypatch.setattr(pub, "attach_xg_from_mp_cache", lambda games, _d: games)
    games = pub.resolve_games("morning", DAY, from_json=None, predict=False, data_dir=tmp_path)
    text = fmt.format_morning(games)
    assert "VAN" not in text
    lead = fmt.morning_lead(text)
    assert "%" not in lead
    assert "прогноз" not in lead.lower()
    assert "54%" not in text
    assert "Модель до матча" not in text


def test_morning_without_log_has_no_model_percent(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(pub, "load_slate_from_store", lambda _d: [WSH_SCORE])
    monkeypatch.setattr(pub, "attach_xg_from_mp_cache", lambda games, _d: games)
    games = pub.resolve_games("morning", DAY, from_json=None, predict=False, data_dir=tmp_path)
    text = fmt.format_morning(games)
    assert "%" not in text
    assert "Модель до матча" not in text


def test_evening_reads_log_without_predict(tmp_path: Path, monkeypatch):
    pred_log.write_log(DAY, [WSH, VAN], data_dir=tmp_path)

    def boom(*_a, **_k):
        raise AssertionError("evening with log must not call the model")

    monkeypatch.setattr(pred_log, "predict_slate", boom)
    monkeypatch.setattr(pub.pred_log, "predict_slate", boom)
    games = pub.resolve_games("evening", DAY, from_json=None, predict=False, data_dir=tmp_path)
    text = fmt.format_evening(games)
    assert "<b>Вашингтон</b> принимает Филадельфию" in text
    assert "VAN" not in text
    assert "<b>Вашингтон</b> 54%" in text


def test_log_predictions_cli_writes_full_slate(tmp_path: Path):
    def fake_predict(_d):
        return [WSH, VAN]

    payload = writer.run_log(DAY, data_dir=tmp_path, predict_slate=fake_predict)
    homes = {g["home"] for g in payload["games"]}
    assert homes == {"WSH", "EDM"}
    evening = fmt.format_evening(fmt.filter_top6(payload["games"]))
    assert "VAN" not in evening
    assert "<b>Вашингтон</b> принимает Филадельфию" in evening


def test_log_marks_montreal_in_slate_column():
    mtl = pred_log._csv_row(
        DAY,
        {
            "home": "MTL",
            "away": "BOS",
            "p_home": 0.52,
            "p_away": 0.48,
            "total_goals": 6.0,
            "confidence": "medium",
            "why": ["xG"],
            "lean": "MTL",
        },
    )
    other = pred_log._csv_row(
        DAY,
        {
            "home": "EDM",
            "away": "VAN",
            "p_home": 0.52,
            "p_away": 0.48,
            "total_goals": 6.0,
            "confidence": "medium",
            "why": ["xG"],
            "lean": "EDM",
        },
    )
    assert mtl["top6"] == "1"
    assert other["top6"] == "0"
