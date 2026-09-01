from datetime import date, datetime
from pathlib import Path
from unittest.mock import MagicMock

import pipeline_daily as p


def test_slate_dates_yesterday_then_today():
    assert p.slate_dates(date(2026, 8, 31)) == (date(2026, 8, 30), date(2026, 8, 31))


def test_run_pipeline_inits_then_syncs_both_days(tmp_path):
    synced: list[date] = []

    p.run_pipeline(
        date(2026, 8, 31),
        data_dir=tmp_path,
        ensure_schema=lambda: tmp_path / "nhl.db",
        exists=lambda: False,
        sync=lambda day: synced.append(day) or {"games": 0},
        counts=lambda: {"games": 0},
        do_backup=lambda *_a, **_k: tmp_path / "nhl-fake.tar.gz",
    )
    assert synced == [date(2026, 8, 30), date(2026, 8, 31)]


def test_run_pipeline_skips_init_when_db_exists():
    inited: list[str] = []

    p.run_pipeline(
        date(2026, 8, 31),
        data_dir=Path("/unused"),
        ensure_schema=lambda: inited.append("yes") or Path("x"),
        exists=lambda: True,
        sync=lambda _d: {},
        counts=lambda: {},
        do_backup=lambda *_a, **_k: None,
    )
    assert inited == []


def test_main_nonzero_when_sync_fails(monkeypatch):
    monkeypatch.setattr(p, "load_dotenv", lambda _path: None)
    monkeypatch.delenv("PIPELINE_DATE", raising=False)

    def boom(_today, **_kwargs):
        raise RuntimeError("NHL API timeout")

    posted: dict = {}

    def fake_post(url, json=None, timeout=30):
        posted["url"] = url
        posted["json"] = json
        resp = MagicMock()
        resp.raise_for_status = MagicMock()
        return resp

    monkeypatch.setattr(p, "run_pipeline", boom)
    monkeypatch.setattr(p.requests, "post", fake_post)
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "test-token")
    monkeypatch.setenv("TELEGRAM_ALERT_CHAT_ID", "12345")

    assert p.main() == 1
    assert posted["url"] == "https://api.telegram.org/bottest-token/sendMessage"
    assert posted["json"]["chat_id"] == "12345"
    assert "Пайплайн упал" in posted["json"]["text"]
    assert "NHL API timeout" in posted["json"]["text"]


def test_format_alert_payload():
    text = p.format_alert(RuntimeError("NHL API timeout"))
    assert text.startswith("Пайплайн упал (INF-1 ETL)")
    assert "NHL API timeout" in text


def test_refuse_root_on_vps_when_euid_zero(monkeypatch):
    monkeypatch.setattr(p.os, "geteuid", lambda: 0, raising=False)
    try:
        p.refuse_root_on_vps(Path("/opt/hockeynumbers"))
    except PermissionError as exc:
        assert "www-data" in str(exc)
    else:
        raise AssertionError("expected PermissionError")


def test_refuse_root_skips_non_vps_path(monkeypatch):
    monkeypatch.setattr(p.os, "geteuid", lambda: 0, raising=False)
    p.refuse_root_on_vps(Path("/tmp/elsewhere"))


def test_main_refuses_root_on_vps(monkeypatch):
    monkeypatch.setattr(p, "load_dotenv", lambda _path: None)
    monkeypatch.setattr(p, "PROJECT_DIR", Path("/opt/hockeynumbers"))
    monkeypatch.setattr(p.os, "geteuid", lambda: 0, raising=False)
    monkeypatch.setattr(p, "run_pipeline", lambda *_a, **_k: None)
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "")
    monkeypatch.setenv("TELEGRAM_ALERT_CHAT_ID", "")
    monkeypatch.delenv("PIPELINE_DATE", raising=False)
    assert p.main() == 1


def test_send_alert_skips_without_secrets(capsys):
    assert p.send_alert("x", token="", chat_id="1", post=lambda *_a, **_k: None) is False
    err = capsys.readouterr().err
    assert "skip" in err


def test_send_alert_posts_telegram_payload():
    seen: dict = {}

    def fake_post(url, json=None, timeout=30):
        seen["url"] = url
        seen["json"] = json
        resp = MagicMock()
        resp.raise_for_status = MagicMock()
        return resp

    assert p.send_alert("hello", token="abc", chat_id="99", post=fake_post) is True
    assert seen["url"] == "https://api.telegram.org/botabc/sendMessage"
    assert seen["json"] == {"chat_id": "99", "text": "hello"}


def test_backup_and_rotate_keeps_seven(tmp_path):
    data_dir = tmp_path / "data"
    waitlist = data_dir / "waitlist"
    waitlist.mkdir(parents=True)
    (data_dir / "nhl.db").write_bytes(b"sqlite")
    (waitlist / "signups.csv").write_text("email\n", encoding="utf-8")
    backup_dir = data_dir / "backups"
    for i in range(8):
        p.backup_data(
            data_dir,
            backup_dir,
            now=datetime(2026, 8, 20, 7, 0, i),
            keep=7,
        )
    archives = sorted(backup_dir.glob("nhl-*.tar.gz"))
    assert len(archives) == 7
    names = [a.name for a in archives]
    assert "nhl-20260820-070007.tar.gz" in names
    assert "nhl-20260820-070000.tar.gz" not in names
