from datetime import date

import nhl_predict as predict


def _rolling_form_offline(*_args, **_kwargs):
    raise RuntimeError("offline")


def test_form_window_keeps_zero_point_pct(monkeypatch):
    monkeypatch.setattr(predict, "rolling_form", _rolling_form_offline)
    record, pct = predict._form_window(
        "CHI",
        date(2026, 10, 10),
        {"l10_record": "0-4-0", "l10_pts_pct": 0.0},
    )
    assert record == "0-4-0"
    assert pct == 0.0


def test_form_window_missing_pct_defaults_to_half(monkeypatch):
    monkeypatch.setattr(predict, "rolling_form", lambda *_args, **_kwargs: ("2-1-0", 0.833))
    record, pct = predict._form_window(
        "WSH",
        date(2026, 10, 10),
        {"l10_record": "2-1-0", "l10_pts_pct": None},
    )
    assert record == "2-1-0"
    assert pct == 0.5


def test_form_window_empty_pct_defaults_to_half(monkeypatch):
    monkeypatch.setattr(predict, "rolling_form", lambda *_args, **_kwargs: ("1-2-0", 0.333))
    _record, pct = predict._form_window(
        "TOR",
        date(2026, 10, 10),
        {"l10_record": "1-2-0", "l10_pts_pct": ""},
    )
    assert pct == 0.5
