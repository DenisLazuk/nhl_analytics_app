from unittest.mock import MagicMock

import pandas as pd
import requests

import nhl_predict as np


def test_load_moneypuck_uses_cache_on_403(tmp_path, monkeypatch):
    cache = tmp_path / "mp_team_games_2025.csv"
    cache.write_text(
        "season,team,opposingTeam,home_or_away,gameDate,gameId,situation,playoffGame,"
        "xGoalsFor,xGoalsAgainst,scoreVenueAdjustedxGoalsFor,scoreVenueAdjustedxGoalsAgainst,"
        "goalsFor,goalsAgainst,shotsOnGoalFor,shotsOnGoalAgainst\n"
        "2025,WSH,PHI,H,20250331,2025020001,5on5,0,3,2,3,2,3,2,30,28\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(np, "DATA_DIR", tmp_path)

    def boom(*_a, **_k):
        resp = MagicMock()
        resp.raise_for_status.side_effect = requests.HTTPError("403")
        raise requests.HTTPError("403", response=resp)

    monkeypatch.setattr(np, "_download_mp_team_games", boom)
    df = np.load_moneypuck_season(2025, refresh=True)
    assert len(df) == 1
    assert df.iloc[0]["team"] == "WSH"


def test_load_moneypuck_empty_when_403_and_no_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(np, "DATA_DIR", tmp_path)

    def boom(*_a, **_k):
        raise requests.HTTPError("403 Client Error")

    monkeypatch.setattr(np, "_download_mp_team_games", boom)
    df = np.load_moneypuck_season(2026, refresh=True)
    assert df.empty
    assert "team" in df.columns
    assert not (tmp_path / "mp_team_games_2026.csv").exists()


def test_load_moneypuck_empty_season_is_not_cached(tmp_path, monkeypatch):
    monkeypatch.setattr(np, "DATA_DIR", tmp_path)
    monkeypatch.setattr(
        np,
        "_download_mp_team_games",
        lambda _season: pd.DataFrame(columns=np.MP_USECOLS),
    )
    df = np.load_moneypuck_season(2026)
    assert df.empty
    assert not (tmp_path / "mp_team_games_2026.csv").exists()


def test_load_en_goals_skips_download_when_season_empty(tmp_path, monkeypatch):
    monkeypatch.setattr(np, "DATA_DIR", tmp_path)

    def boom(*_a, **_k):
        raise AssertionError("shots download should be skipped")

    monkeypatch.setattr(np.requests, "get", boom)
    en = np.load_en_goals(2026, pd.DataFrame(columns=np.MP_USECOLS))
    assert list(en.columns) == np.EN_COLUMNS
    assert en.empty
    assert np.league_en_asof(en, np.date(2026, 9, 29)) == np.LEAGUE_EN_DEFAULT
