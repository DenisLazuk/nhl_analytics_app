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
