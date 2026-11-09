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
