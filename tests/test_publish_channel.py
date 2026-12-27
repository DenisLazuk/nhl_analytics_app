from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from unittest.mock import MagicMock

import channel_format as fmt
import publish_channel as pub

VAN_EDM = {
    "home": "EDM",
    "away": "VAN",
    "home_score": 4,
    "away_score": 2,
    "state": "OFF",
    "p_home": 0.57,
}

WSH_PHI = {
    "home": "WSH",
    "away": "PHI",
    "home_score": 4,
    "away_score": 3,
    "state": "OFF",
    "outcome": "OT",
    "xg_home": 2.8,
    "xg_away": 2.1,
    "p_home": 0.54,
    "why": ["WSH stronger 5v5 xG", "PHI on back-to-back"],
}

MIN_COL = {
    "home": "COL",
    "away": "MIN",
    "home_score": 3,
    "away_score": 1,
    "state": "FINAL",
    "xg_home": 1.5,
    "xg_away": 3.2,
    "p_home": 0.61,
}

TOR_WSH = {
    "home": "TOR",
    "away": "WSH",
    "home_score": 2,
    "away_score": 5,
    "state": "OFF",
}


def test_filter_drops_non_top6():
    mtl = {"home": "MTL", "away": "BOS"}
    kept = fmt.filter_top6([VAN_EDM, WSH_PHI, MIN_COL, mtl])
    pairs = {(g["home"], g["away"]) for g in kept}
    assert ("EDM", "VAN") not in pairs
    assert ("WSH", "PHI") in pairs
    assert ("COL", "MIN") in pairs
    assert ("MTL", "BOS") in pairs


def test_filter_orders_anchors_first():
    tbl = {"home": "TBL", "away": "BOS"}
    kept = fmt.filter_top6([MIN_COL, tbl, WSH_PHI])
    assert [fmt.hero_abbrev(g) for g in kept] == ["WSH", "MIN", "TBL"]


def test_morning_one_post_anchors_first():
    tbl = {
        "home": "TBL",
        "away": "BOS",
        "home_score": 3,
        "away_score": 1,
        "state": "OFF",
    }
    text = fmt.format_morning([tbl, MIN_COL, WSH_PHI, VAN_EDM])
    assert text.count("🚨 Счёт на табло:") == 3
    assert text.index("<b>Вашингтон</b>") < text.index("<b>Миннесота</b>") < text.index("<b>Тампа</b>")
    assert "⚡ Колорадо 3:1 <b>Миннесота</b> ⚡" in text
    assert "VAN" not in text
    assert "EDM" not in text


def test_preseason_mark_same_body():
    body = fmt.format_morning([WSH_PHI])
    marked = fmt.with_preseason(body, True)
    assert marked.startswith(fmt.PRESEASON_MARK + "\n\n")
    assert marked.endswith(body)
    assert fmt.with_preseason("", True) == ""
    assert fmt.with_preseason(body, False) == body


def test_both_top6_hero_is_anchor():
    assert fmt.hero_abbrev(TOR_WSH) == "WSH"


def test_morning_skips_unfinished():
    pending = {**WSH_PHI, "home_score": None, "away_score": None, "state": "FUT"}
    assert fmt.filter_morning([pending, VAN_EDM]) == []


def test_morning_lead_has_score_no_percent_no_prognoz():
    text = fmt.format_morning([WSH_PHI, VAN_EDM])
    assert "VAN" not in text
    assert "EDM" not in text
    lead = fmt.morning_lead(text)
    assert "⚡ <b>Вашингтон</b> 4:3 Филадельфия (ОТ) ⚡" in lead
    assert "%" not in lead
    assert "прогноз" not in lead.lower()
    assert "54%" not in text
    assert "Модель до матча" not in text
    assert "MoneyPuck" in text
    assert "Не финансовый совет" not in text


def test_morning_uses_xG_verdict_and_ot_suffix():
    text = fmt.format_morning([WSH_PHI])
    assert "ОТ" in text
    assert "продавили" in text
    assert "2,8–2,1" in text


def test_morning_loss_better_xG():
    text = fmt.format_morning([MIN_COL])
    lead = fmt.morning_lead(text)
    assert "<b>поражение</b>" in lead
    assert "Для Уайлд это значит, что табло обмануло" in text
    assert "%" not in lead
    assert "играли лучше, чем счёт на табло" in text
    assert "табло обмануло" in text


def test_evening_keeps_percent_and_disclaimer():
    text = fmt.format_evening([WSH_PHI, VAN_EDM])
    assert "VAN" not in text
    assert "⚡ Сегодня ночью <b>Вашингтон</b> принимает Филадельфию. ⚡" in text
    assert "🍿 <b>На что смотреть</b> 🍿" in text
    assert "<pre>" in text
    assert "показатель" in text
    assert "5 на 5" in text and "Кэпиталз сильнее" in text
    assert "💡 <b>Ориентир модели на победу:</b>" in text
    assert "<b>Вашингтон</b> 54%" in text
    assert "Филадельфия 46%" in text
    assert "ВАШИНГТОН" not in text
    assert "Кэпиталз сильнее" in text
    assert "Флайерз играют второй день подряд" in text
    assert "форма 5v5" not in text
    assert "stronger" not in text
    assert "ставь" not in text
    assert "не гарантия результата" in text


def test_evening_watch_table_names_the_metric():
    game = {
        "home": "UTA",
        "away": "CHI",
        "p_home": 0.62,
        "why": [
            "моменты при 5 на 5 — Мамонт сильнее (52,6% против 42,3% за сезон)",
            "Мамонт лучше по разнице шайб (3,12 забитых / 2,78 пропущенных за матч)",
            "доля моментов при 5 на 5 за последние 10 — Мамонт 52,3%, соперник 38,3%",
        ],
    }
    text = fmt.format_evening([game])
    assert (
        "показатель                  цифры\n"
        "xG% 5-на-5                  Мамонт 52,6%, соперник 42,3%\n"
        "Голы за матч/оценка модели  3,12 / 2,78\n"
        "5 на 5, последние 10        Мамонт 52,3%, соперник 38,3%"
    ) in text


def test_evening_bolds_top6_without_caps():
    text = fmt.format_evening([MIN_COL])
    assert "Сегодня ночью Колорадо принимает <b>Миннесоту</b>." in text
    assert "Колорадо 61%" in text
    assert "<b>Миннесота</b> 39%" in text
    assert "КОЛОРАДО" not in text
    assert "МИННЕСОТА" not in text


def test_evening_without_model_still_posts_watch_line():
    game = {"home": "TBL", "away": "CHI"}
    text = fmt.format_evening([game])
    assert "Сегодня ночью <b>Тампа</b> принимает <b>Чикаго</b>." in text
    assert "ТАМПА" not in text
    assert "ЧИКАГО" not in text
    assert fmt.WATCH_DEFAULT in text
    assert "%" not in text
    assert "не гарантия результата" in text


def test_morning_loss_weaker_xg_no_repeat():
    game = {
        "home": "CHI",
        "away": "WPG",
        "home_score": 3,
        "away_score": 4,
        "state": "OFF",
        "outcome": "OT",
        "xg_home": 1.6,
        "xg_away": 2.1,
    }
    text = fmt.format_morning([game])
    assert "По моментам — тоже слабее" in text
    assert "По моментам — по моментам" not in text
    assert "xG при 5 на 5 1,6–2,1" in text


def test_why_ru_model_factors_stay_russian():
    samples = {
        "WSH stronger 5v5 xG (51.2% vs 48.8% season)":
            "моменты при 5 на 5 — Кэпиталз сильнее (51,2% против 48,8% за сезон)",
        "WSH stronger 5v5 xG": "моменты при 5 на 5 — Кэпиталз сильнее",
        "MIN better 5v5 xG trend last 10 (54.1% vs 47.0%)":
            "доля моментов при 5 на 5 за последние 10 — Уайлд 54,1%, соперник 47,0%",
        "WSH better EN-adjusted goal differential (2.97 GF / 2.73 GA per game)":
            "Кэпиталз лучше по разнице шайб (2,97 забитых / 2,73 пропущенных за матч)",
        "BUF hotter form (6-3-1 vs 5-5-0 last 10)":
            "Баффало мощнее в последних 10 матчах (6-3-1 против 5-5-0)",
        "PHI on back-to-back": "Флайерз играют второй день подряд",
        "TBL better special teams (PP 22.1% / PK 81.3%)":
            "спецбригады — Лайтнинг сильнее (большинство 22,1%, меньшинство 81,3%)",
        "WSH goaltending edge (team Sv% 0.912 vs 0.890)":
            "вратари: Кэпиталз лучше",
        "FLA projected starter J. Markstrom (Sv% 0.901)":
            "вратари: Пантерз лучше",
        "CHI injury flag (manual)": "травмы: Блэкхокс",
        "TOR out of playoff race": "Мейпл Лифс вне гонки плей-офф",
        "FLA fading from playoff race": "Пантерз теряет шансы на плей-офф",
        "CAR playoff spot locked": "Харрикейнз уже обеспечил плей-офф",
        "MIN first game after a 8-day break": "Уайлд после паузы 8 дней",
        "home ice WSH": "домашний лёд: Кэпиталз",
        "5v5 xG": "моменты при 5 на 5",
        "B2B": "второй день подряд",
    }
    for src, expected in samples.items():
        assert fmt.why_ru(src) == expected
        assert "5v5" not in fmt.why_ru(src)
        assert "stronger" not in fmt.why_ru(src)
        assert "hotter" not in fmt.why_ru(src)


def test_watch_line_dedupes_and_skips_english():
    game = {
        "why": [
            "WSH stronger 5v5 xG",
            "CHI stronger 5v5 xG",
            "unknown English leftover",
            "PHI on back-to-back",
        ]
    }
    line = fmt.watch_line(game)
    assert line == (
        "моменты при 5 на 5 — Кэпиталз сильнее; "
        "моменты при 5 на 5 — Блэкхокс сильнее; "
        "Флайерз играют второй день подряд"
    )
    skipped = {"why": ["unknown English leftover", "PHI on back-to-back"]}
    assert fmt.watch_line(skipped) == "Флайерз играют второй день подряд"
    assert fmt.watch_line({"why": ["5v5 xG", "5v5 xG", "B2B"]}) == (
        "моменты при 5 на 5; второй день подряд"
    )
    assert "unknown" not in line
    assert "unknown" not in fmt.watch_line(skipped)



def test_empty_slate_formats_blank():
    assert fmt.format_morning([VAN_EDM]) == ""
    assert fmt.format_evening([VAN_EDM]) == ""


def test_split_telegram_respects_limit():
    block = "A" * 3000
    text = f"{block}\n\n{block}"
    chunks = fmt.split_telegram(text, limit=4096)
    assert len(chunks) == 2
    assert all(len(c) <= 4096 for c in chunks)


def _write_json(tmp_path: Path, games: list[dict]) -> Path:
    path = tmp_path / "slate.json"
    path.write_text(json.dumps({"date": "2026-03-31", "games": games}), encoding="utf-8")
    return path


def test_main_dry_run_prints_evening_and_skips_http(tmp_path, capsys, monkeypatch):
    path = _write_json(tmp_path, [WSH_PHI, VAN_EDM])
    posted: list = []

    def boom(*_a, **_k):
        posted.append(1)
        raise AssertionError("dry-run must not POST")

    monkeypatch.setattr(pub.requests, "post", boom)
    code = pub.main(
        ["evening", "--date", "2026-03-31", "--from-json", str(path)],
    )
    assert code == 0
    out = capsys.readouterr().out
    assert "матч" in out
    assert "не гарантия результата" in out
    assert "<pre>" not in out
    assert "VAN" not in out
    assert posted == []


def test_main_empty_slate_exits_zero_without_send(tmp_path, capsys, monkeypatch):
    path = _write_json(tmp_path, [VAN_EDM])
    monkeypatch.setattr(pub, "send_telegram", lambda *_a, **_k: True)
    code = pub.main(
        ["morning", "--date", "2026-03-31", "--from-json", str(path), "--post"],
    )
    assert code == 0
    assert fmt.SKIP_POST in capsys.readouterr().out


def test_main_evening_skips_without_top6(tmp_path, capsys, monkeypatch):
    path = _write_json(tmp_path, [VAN_EDM])
    posted: list = []
    monkeypatch.setattr(pub, "send_telegram", lambda *_a, **_k: posted.append(1) or True)
    code = pub.main(
        ["evening", "--date", "2026-03-31", "--from-json", str(path), "--post"],
    )
    assert code == 0
    assert posted == []
    assert fmt.SKIP_POST in capsys.readouterr().out


def test_main_preseason_prints_mark(tmp_path, capsys):
    path = _write_json(tmp_path, [WSH_PHI])
    code = pub.main(
        [
            "evening",
            "--date",
            "2026-09-22",
            "--from-json",
            str(path),
            "--preseason",
        ],
    )
    assert code == 0
    out = capsys.readouterr().out
    assert out.startswith(fmt.PRESEASON_MARK)
    assert "матч топ-7" in out


def test_main_post_uses_channel_chat_id(tmp_path, monkeypatch):
    path = _write_json(tmp_path, [WSH_PHI])
    seen: dict = {}

    def fake_post(url, data=None, files=None, timeout=60):
        seen["url"] = url
        seen["data"] = data
        seen["files"] = files
        resp = MagicMock()
        resp.raise_for_status = MagicMock()
        return resp

    monkeypatch.setattr(pub, "load_dotenv", lambda _path: None)
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "test-token")
    monkeypatch.setenv("TELEGRAM_CHANNEL", "@hockey_v_cifrah")
    monkeypatch.setattr(pub.requests, "post", fake_post)
    code = pub.main(
        ["evening", "--date", "2026-03-31", "--from-json", str(path), "--post"],
    )
    assert code == 0
    assert seen["url"] == "https://api.telegram.org/bottest-token/sendPhoto"
    assert seen["data"]["chat_id"] == "@hockey_v_cifrah"
    assert "не гарантия результата" in seen["data"]["caption"]
    assert "photo" in seen["files"]


def test_main_post_to_alert(tmp_path, monkeypatch):
    path = _write_json(tmp_path, [WSH_PHI])
    seen: dict = {}

    def fake_post(url, json=None, timeout=30):
        seen["json"] = json
        resp = MagicMock()
        resp.raise_for_status = MagicMock()
        return resp

    monkeypatch.setattr(pub, "load_dotenv", lambda _path: None)
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "test-token")
    monkeypatch.setenv("TELEGRAM_CHANNEL", "@hockey_v_cifrah")
    monkeypatch.setenv("TELEGRAM_ALERT_CHAT_ID", "12345")
    monkeypatch.setattr(pub.requests, "post", fake_post)
    code = pub.main(
        [
            "morning",
            "--date",
            "2026-03-31",
            "--from-json",
            str(path),
            "--post",
            "--to",
            "alert",
        ],
    )
    assert code == 0
    assert seen["json"]["chat_id"] == "12345"
    lead = fmt.morning_lead(seen["json"]["text"])
    assert "%" not in lead
    assert "прогноз" not in lead.lower()


def test_attach_xg_from_mp_cache(tmp_path):
    cache = tmp_path / "mp.csv"
    cache.write_text(
        "season,team,opposingTeam,home_or_away,gameDate,situation,xGoalsFor\n"
        "2025,WSH,PHI,H,20260331,5on5,2.8\n"
        "2025,PHI,WSH,A,20260331,5on5,2.1\n"
        "2025,WSH,PHI,H,20260331,all,9.9\n",
        encoding="utf-8",
    )
    game = {"home": "WSH", "away": "PHI", "home_score": 4, "away_score": 3, "state": "OFF"}
    out = pub.attach_xg_from_mp_cache([game], date(2026, 3, 31), cache_path=cache)
    assert out[0]["xg_home"] == 2.8
    assert out[0]["xg_away"] == 2.1


def test_games_from_predict_filters_and_maps(monkeypatch):
    def get_slate(_d):
        return [VAN_EDM, {**WSH_PHI, "home_score": None, "state": "FUT"}]

    def load_context(_d):
        return {"ok": True}

    def predict_game(_ctx, home, away):
        return {
            "h": "H",
            "a": "A",
            "pred": {
                "p_home": 0.6 if home == "WSH" else 0.57,
                "total": 6.1,
                "confidence": "medium",
                "contribs": {"xg5v5": 1},
            },
            "lean": home,
        }

    def why_factors(_h, _a, _c):
        return ["WSH stronger 5v5 xG", "PHI on back-to-back", "home ice WSH"]

    rows = pub.games_from_predict(
        date(2026, 3, 31),
        get_slate=get_slate,
        load_context=load_context,
        predict_game=predict_game,
        why_factors=why_factors,
    )
    assert len(rows) == 1
    assert rows[0]["home"] == "WSH"
    assert rows[0]["p_home"] == 0.6
    assert rows[0]["why"][:2] == ["WSH stronger 5v5 xG", "PHI on back-to-back"]


def test_predict_rejected_for_morning(tmp_path, capsys):
    code = pub.main(["morning", "--date", "2026-03-31", "--predict"])
    assert code == 1
    assert "evening" in capsys.readouterr().err
