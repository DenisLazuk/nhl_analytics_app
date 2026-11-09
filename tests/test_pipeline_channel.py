from datetime import date, datetime
from unittest.mock import MagicMock

import pipeline_channel as pc


def test_default_slate_date_morning_is_yesterday_msk():
    now = datetime(2026, 9, 30, 8, 0, tzinfo=pc.MSK)
    assert pc.default_slate_date("morning", now) == date(2026, 9, 29)


def test_default_slate_date_evening_is_today_msk():
    now = datetime(2026, 9, 29, 19, 0, tzinfo=pc.MSK)
    assert pc.default_slate_date("evening", now) == date(2026, 9, 29)


def test_run_morning_skips_empty_without_post(monkeypatch, tmp_path):
    monkeypatch.setattr(pc, "refresh_scores", lambda *_a, **_k: None)
    monkeypatch.setattr(pc, "refresh_moneypuck", lambda *_a, **_k: None)
    monkeypatch.setattr(pc, "run_pipeline", lambda *_a, **_k: None)
    monkeypatch.setattr(pc.pub, "resolve_games", lambda *_a, **_k: [])
    monkeypatch.setattr(pc.pub, "format_post", lambda *_a, **_k: "")

    code = pc.run_morning(
        date(2026, 3, 31),
        data_dir=tmp_path,
        run_etl=True,
        post=True,
        today_msk=date(2026, 4, 1),
    )
    assert code == 0


def test_run_morning_etl_then_publish(monkeypatch, tmp_path):
    synced: list[date] = []
    posted: list[str] = []

    monkeypatch.setattr(pc, "refresh_scores", lambda *_a, **_k: None)
    monkeypatch.setattr(pc, "refresh_moneypuck", lambda *_a, **_k: None)
    monkeypatch.setattr(
        pc,
        "run_pipeline",
        lambda today, **_k: synced.append(today),
    )
    monkeypatch.setattr(
        pc.pub,
        "resolve_games",
        lambda *_a, **_k: [{"home": "WSH", "away": "PHI", "state": "final"}],
    )
    monkeypatch.setattr(
        pc.pub,
        "format_post",
        lambda *_a, **_k: "утро",
    )
    monkeypatch.setattr(pc.pub, "send_telegram", lambda text, **_k: posted.append(text) or True)

    code = pc.run_morning(
        date(2026, 3, 31),
        data_dir=tmp_path,
        run_etl=True,
        post=True,
        today_msk=date(2026, 4, 1),
    )
    assert code == 0
    assert synced == [date(2026, 4, 1)]
    assert posted == ["утро"]


def test_run_morning_refreshes_scores_when_etl_is_skipped(monkeypatch, tmp_path):
    refreshed: list[date] = []
    pulled: list[date] = []
    monkeypatch.setattr(pc, "refresh_scores", lambda slate: refreshed.append(slate))
    monkeypatch.setattr(pc, "refresh_moneypuck", lambda slate: pulled.append(slate))
    monkeypatch.setattr(pc.pub, "resolve_games", lambda *_a, **_k: [])
    monkeypatch.setattr(pc.pub, "format_post", lambda *_a, **_k: "")

    code = pc.run_morning(
        date(2026, 9, 29),
        data_dir=tmp_path,
        run_etl=False,
        post=False,
        today_msk=date(2026, 9, 30),
    )
    assert code == 0
    assert refreshed == [date(2026, 9, 29)]
    assert pulled == [date(2026, 9, 29)]


def test_morning_post_does_not_send(monkeypatch, tmp_path, capsys):
    def boom(*_a, **_k):
        raise AssertionError("morning --post must not build or send a recap")

    monkeypatch.setattr(pc, "run_morning", boom)
    code = pc.main(["morning", "--post", "--date", "2026-10-01"])
    assert code == 0
    assert "снят с расписания" in capsys.readouterr().out


def test_run_evening_logs_then_publish(monkeypatch, tmp_path):
    logged: list[date] = []
    posted: list[tuple[object, str]] = []

    monkeypatch.setattr(
        pc.log_predictions,
        "run_log",
        lambda d, **_k: logged.append(d) or {"games": []},
    )
    monkeypatch.setattr(
        pc.pub,
        "resolve_games",
        lambda *_a, **_k: [{"home": "MIN", "away": "COL", "p_home": 0.57}],
    )
    monkeypatch.setattr(pc.evening_card, "render_evening_card", lambda games, path: path)
    monkeypatch.setattr(
        pc.pub,
        "send_telegram_photo",
        lambda path, caption, **_k: posted.append((path, caption)) or True,
    )

    code = pc.run_evening(date(2026, 3, 31), data_dir=tmp_path, post=True)
    assert code == 0
    assert logged == [date(2026, 3, 31)]
    assert len(posted) == 1
    assert "матч" in posted[0][1]
    assert "не гарантия результата" in posted[0][1]
    assert "<pre>" not in posted[0][1]


def test_run_evening_uses_existing_log_when_refresh_fails(monkeypatch, tmp_path):
    alerts: list[str] = []
    posted: list[tuple[object, str]] = []
    monkeypatch.setattr(
        pc.log_predictions,
        "run_log",
        lambda *_a, **_k: (_ for _ in ()).throw(RuntimeError("403")),
    )
    monkeypatch.setattr(
        pc.pred_log,
        "read_log",
        lambda *_a, **_k: {"games": [{"home": "WSH", "away": "PHI", "p_home": 0.55}]},
    )
    monkeypatch.setattr(
        pc.pub,
        "resolve_games",
        lambda *_a, **_k: [{"home": "WSH", "away": "PHI"}],
    )
    monkeypatch.setattr(pc.evening_card, "render_evening_card", lambda games, path: path)
    monkeypatch.setattr(
        pc.pub,
        "send_telegram_photo",
        lambda path, caption, **_k: posted.append((path, caption)) or True,
    )
    monkeypatch.setattr(pc, "send_alert", lambda text, **_k: alerts.append(text) or True)

    code = pc.run_evening(date(2026, 3, 31), data_dir=tmp_path, post=True)
    assert code == 0
    assert len(posted) == 1
    assert len(alerts) == 1
    assert "2026-03-31" in alerts[0]
    assert "сохранённый лог" in alerts[0]


def test_run_evening_alerts_on_stale_inputs_and_still_posts(monkeypatch, tmp_path):
    alerts: list[str] = []
    posted: list[tuple[object, str]] = []

    def run_log(_slate, **_k):
        pc.freshness.note("MoneyPuck 2026 заканчивается на 20261018")
        return {"games": []}

    monkeypatch.setattr(pc.log_predictions, "run_log", run_log)
    monkeypatch.setattr(
        pc.pub,
        "resolve_games",
        lambda *_a, **_k: [{"home": "CHI", "away": "FLA", "p_home": 0.42}],
    )
    monkeypatch.setattr(pc.evening_card, "render_evening_card", lambda games, path: path)
    monkeypatch.setattr(
        pc.pub,
        "send_telegram_photo",
        lambda path, caption, **_k: posted.append((path, caption)) or True,
    )
    monkeypatch.setattr(pc, "send_alert", lambda text, **_k: alerts.append(text) or True)

    code = pc.run_evening(date(2026, 10, 25), data_dir=tmp_path, post=True)
    assert code == 0
    assert len(posted) == 1
    assert len(alerts) == 1
    assert "старому кэшу" in alerts[0]
    assert "20261018" in alerts[0]


def test_run_evening_continues_when_stale_alert_fails(monkeypatch, tmp_path):
    posted: list[str] = []

    def run_log(_slate, **_k):
        pc.freshness.note("таблица на 2026-10-24 не обновилась, взята из кэша")
        return {"games": []}

    def boom(*_a, **_k):
        raise RuntimeError("alert chat down")

    monkeypatch.setattr(pc.log_predictions, "run_log", run_log)
    monkeypatch.setattr(
        pc.pub,
        "resolve_games",
        lambda *_a, **_k: [{"home": "VAN", "away": "MIN", "p_home": 0.33}],
    )
    monkeypatch.setattr(pc.evening_card, "render_evening_card", lambda games, path: path)
    monkeypatch.setattr(
        pc.pub,
        "send_telegram_photo",
        lambda path, caption, **_k: posted.append(caption) or True,
    )
    monkeypatch.setattr(pc, "send_alert", boom)

    code = pc.run_evening(date(2026, 10, 25), data_dir=tmp_path, post=True)
    assert code == 0
    assert len(posted) == 1


def test_main_alerts_on_failure(monkeypatch):
    monkeypatch.setattr(pc, "load_dotenv", lambda _p: None)
    monkeypatch.setattr(pc, "refuse_root_on_vps", lambda: None)

    def boom(*_a, **_k):
        raise RuntimeError("telegram down")

    monkeypatch.setattr(pc, "run_evening", boom)
    posted: dict = {}

    def fake_post(url, json=None, timeout=30):
        posted["json"] = json
        resp = MagicMock()
        resp.raise_for_status = MagicMock()
        return resp

    monkeypatch.setattr(pc, "send_alert", lambda text, **_k: posted.setdefault("text", text))
    monkeypatch.setenv("PIPELINE_DATE", "2026-03-31")

    assert pc.main(["evening", "--post"]) == 1
    assert "BOT-3" in posted["text"]
    assert "telegram down" in posted["text"]
