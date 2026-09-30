from datetime import date

from nhl_api.schedule import get_schedule


def test_get_schedule_parses_scoreboard(monkeypatch):
    payload = {
        "games": [
            {
                "id": 2025020001,
                "season": 20252026,
                "gameType": 2,
                "homeTeam": {"abbrev": "TOR", "score": 3},
                "awayTeam": {"abbrev": "MTL", "score": 2},
                "gameOutcome": {"lastPeriodType": "REG"},
                "gameState": "OFF",
                "startTimeUTC": "2026-03-31T23:00:00Z",
                "venue": {"default": "Scotiabank Arena"},
            },
            {
                "id": 2025020002,
                "season": 20252026,
                "gameType": 1,
                "homeTeam": {"abbrev": "WSH", "score": None},
                "awayTeam": {"abbrev": "PIT", "score": None},
                "gameState": "FUT",
                "startTimeUTC": "2026-03-31T23:30:00Z",
                "venue": {"default": "Capital One Arena"},
            },
        ]
    }
    monkeypatch.setattr("nhl_api.schedule.get_json", lambda url: payload)
    rows = get_schedule(date(2026, 3, 31))
    assert len(rows) == 1
    assert rows[0]["home"] == "TOR"
    assert rows[0]["away"] == "MTL"
    assert rows[0]["home_score"] == 3


def test_get_schedule_refetches_unfinished_cached_board(monkeypatch):
    stale = {
        "games": [
            {
                "id": 2026020002,
                "gameType": 2,
                "homeTeam": {"abbrev": "TOR", "score": None},
                "awayTeam": {"abbrev": "MTL", "score": None},
                "gameState": "FUT",
                "startTimeUTC": "2026-09-29T23:00:00Z",
            }
        ]
    }
    live = {
        "games": [
            {
                "id": 2026020002,
                "gameType": 2,
                "homeTeam": {"abbrev": "TOR", "score": 2},
                "awayTeam": {"abbrev": "MTL", "score": 3},
                "gameOutcome": {"lastPeriodType": "REG"},
                "gameState": "OFF",
                "startTimeUTC": "2026-09-29T23:00:00Z",
            }
        ]
    }
    calls: list[bool] = []

    def fake(_url, use_cache=True):
        calls.append(use_cache)
        return stale if use_cache else live

    monkeypatch.setattr("nhl_api.schedule.get_json", fake)
    rows = get_schedule(date(2026, 9, 29))
    assert calls == [True, False]
    assert rows[0]["home_score"] == 2
    assert rows[0]["away_score"] == 3
    assert rows[0]["state"] == "OFF"
