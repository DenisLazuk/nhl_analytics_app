import os
import zipfile
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

import nhl_predict as np
import refresh_moneypuck_cache as refresh


def test_season_today_uses_moscow_nhl_year():
    moscow = ZoneInfo("Europe/Moscow")
    assert refresh.season_today(datetime(2026, 10, 28, 14, 0, tzinfo=moscow)) == 2026
    assert refresh.season_today(datetime(2026, 9, 1, 0, 0, tzinfo=moscow)) == 2026
    assert refresh.season_today(datetime(2026, 8, 31, 23, 0, tzinfo=moscow)) == 2025


def test_put_command_allows_only_the_two_cache_names():
    assert refresh.put_command("mp_team_games_2026.csv") == "put mp_team_games_2026.csv"
    assert refresh.put_command("en_goals_2026.csv") == "put en_goals_2026.csv"
    for name in (
        "mp_team_games_2026.csv;id",
        "../mp_team_games_2026.csv",
        "mp_team_games_20261.csv",
        "predictions.csv",
        "en_goals_2026.csv extra",
    ):
        try:
            refresh.put_command(name)
        except ValueError:
            continue
        raise AssertionError(name)


def test_receive_script_uses_the_same_allowlist():
    script = (Path(__file__).resolve().parents[1] / "deploy" / "receive-moneypuck.sh").read_text(encoding="utf-8")
    assert "put (mp_team_games|en_goals)_[0-9]{4}" in script
    assert "SSH_ORIGINAL_COMMAND" in script


def test_ssh_argv_does_not_prompt():
    argv = refresh.ssh_argv("root@example", Path("key"), "put mp_team_games_2026.csv", program="ssh")
    assert argv[0] == "ssh"
    assert "BatchMode=yes" in argv
    assert argv[-1] == "put mp_team_games_2026.csv"


def test_refresh_pushes_both_files(tmp_path, monkeypatch):
    monkeypatch.setattr(np, "DATA_DIR", tmp_path)

    def fake_mp(season, refresh=False):
        frame = pd.DataFrame([{"gameId": 1, "gameDate": 20261027}])
        frame.to_csv(tmp_path / f"mp_team_games_{season}.csv", index=False)
        return frame

    def fake_en(season, _mp, refresh=False):
        frame = pd.DataFrame([{"gameId": 1, "en_for": 0}])
        frame.to_csv(tmp_path / f"en_goals_{season}.csv", index=False)
        return frame

    monkeypatch.setattr(np, "load_moneypuck_season", fake_mp)
    monkeypatch.setattr(np, "load_en_goals", fake_en)
    sent = []
    key = tmp_path / "key"
    key.write_text("not-a-real-key", encoding="utf-8")

    def fake_run(argv, stdin, check):
        sent.append((argv[-1], stdin.read()))

        class Result:
            returncode = 0

        return Result()

    code = refresh.run_refresh(2026, push=True, host="root@example", key=key, run=fake_run)
    assert code == 0
    assert [item[0] for item in sent] == ["put mp_team_games_2026.csv", "put en_goals_2026.csv"]
    assert b"gameId" in sent[0][1]


def test_refresh_without_push_does_not_call_ssh(tmp_path, monkeypatch):
    monkeypatch.setattr(np, "DATA_DIR", tmp_path)
    (tmp_path / "mp_team_games_2026.csv").write_text("gameId\n1\n", encoding="utf-8")

    def fake_mp(season, refresh=False):
        return pd.DataFrame([{"gameId": 1}])

    def fake_en(season, _mp, refresh=False):
        (tmp_path / f"en_goals_{season}.csv").write_text("gameId\n1\n", encoding="utf-8")
        return pd.DataFrame([{"gameId": 1}])

    monkeypatch.setattr(np, "load_moneypuck_season", fake_mp)
    monkeypatch.setattr(np, "load_en_goals", fake_en)

    def fail_run(*_a, **_k):
        raise AssertionError("ssh")

    code = refresh.run_refresh(2026, push=False, host="root@example", key=Path("missing"), run=fail_run)
    assert code == 0


def _team_rows(game: int, date: int, home: str, away: str, season: int = 2026) -> list[dict]:
    rows = []
    for team, opp, side in ((home, away, "HOME"), (away, home, "AWAY")):
        for situation in ("all", "5on5"):
            row = {col: 1.0 for col in np.MP_USECOLS}
            row.update(season=season, team=team, opposingTeam=opp, home_or_away=side,
                       gameDate=date, gameId=season * 1_000_000 + game,
                       situation=situation, playoffGame=0)
            rows.append(row)
    return rows


def _write_downloads(folder: Path, games: list[tuple[int, int]], shot_games: list[int],
                     bulk_name: str = "all_teams.csv") -> None:
    rows = _team_rows(1, 20250410, "BOS", "NYR", season=2025)
    for game, date in games:
        rows += _team_rows(game, date, "MTL", "TOR")
        rows.append({**rows[-1], "situation": "5on4"})
    pd.DataFrame(rows).to_csv(folder / bulk_name, index=False)
    shots = pd.DataFrame([
        {"game_id": game, "homeTeamCode": "MTL", "awayTeamCode": "TOR",
         "team": "HOME", "goal": 1, "shotOnEmptyNet": 1, "isPlayoffGame": 0}
        for game in shot_games
    ])
    with zipfile.ZipFile(folder / "shots_2026.zip", "w") as zf:
        zf.writestr("shots_2026.csv", shots.to_csv(index=False))


def _ok_run(sent):
    def run(argv, stdin, check):
        sent.append(argv[-1])

        class Result:
            returncode = 0

        return Result()

    return run


def test_from_downloads_builds_and_pushes_both_caches(tmp_path, monkeypatch):
    data = tmp_path / "data"
    data.mkdir()
    downloads = tmp_path / "Downloads"
    downloads.mkdir()
    monkeypatch.setattr(np, "DATA_DIR", data)
    _write_downloads(downloads, [(20001, 20261117), (20002, 20261118)], [20001, 20002])
    key = tmp_path / "key"
    key.write_text("not-a-real-key", encoding="utf-8")
    sent = []

    code = refresh.run_from_downloads(2026, downloads, push=True, host="root@example",
                                      key=key, run=_ok_run(sent))

    assert code == 0
    assert sent == ["put mp_team_games_2026.csv", "put en_goals_2026.csv"]
    team = pd.read_csv(data / "mp_team_games_2026.csv")
    assert len(team) == 8 and int(team["gameDate"].max()) == 20261118
    en = pd.read_csv(data / "en_goals_2026.csv")
    assert int(en["en_for"].sum()) == 2
    assert set(en.loc[en["en_for"] > 0, "team"]) == {"MTL"}


def test_from_downloads_picks_latest_browser_copy(tmp_path, monkeypatch):
    monkeypatch.setattr(np, "DATA_DIR", tmp_path)
    _write_downloads(tmp_path, [(20001, 20261117)], [20001])
    older = tmp_path / "all_teams.csv"
    os.utime(older, (1, 1))
    _write_downloads(tmp_path, [(20001, 20261117), (20002, 20261118)], [20001, 20002],
                     bulk_name="all_teams (1).csv")
    assert refresh.newest_download(tmp_path, "all_teams*.csv").name == "all_teams (1).csv"


def test_from_downloads_refuses_file_older_than_cache(tmp_path, monkeypatch):
    data = tmp_path / "data"
    data.mkdir()
    monkeypatch.setattr(np, "DATA_DIR", data)
    cache = data / "mp_team_games_2026.csv"
    cache.write_text("gameId,gameDate\n2026020009,20261120\n", encoding="utf-8")
    _write_downloads(tmp_path, [(20001, 20261117)], [20001])

    code = refresh.run_from_downloads(2026, tmp_path, push=False, host="h", key=Path("k"))

    assert code == 2
    assert "20261120" in cache.read_text(encoding="utf-8")


def test_from_downloads_refuses_shots_without_latest_games(tmp_path, monkeypatch):
    data = tmp_path / "data"
    data.mkdir()
    monkeypatch.setattr(np, "DATA_DIR", data)
    _write_downloads(tmp_path, [(20001, 20261117), (20002, 20261118)], [20001])

    code = refresh.run_from_downloads(2026, tmp_path, push=False, host="h", key=Path("k"))

    assert code == 2
    assert not (data / "mp_team_games_2026.csv").exists()
    assert not (data / "en_goals_2026.csv").exists()


def test_from_downloads_reports_missing_files(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(np, "DATA_DIR", tmp_path)
    code = refresh.run_from_downloads(2026, tmp_path, push=False, host="h", key=Path("k"))
    assert code == 2
    assert "all_teams.csv" in capsys.readouterr().err
