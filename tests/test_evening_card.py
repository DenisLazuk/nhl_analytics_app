from pathlib import Path

import evening_card as card


def test_caption_names_one_game_and_keeps_disclaimer():
    text = card.evening_caption(1)
    assert "один матч топ-6" in text
    assert "не гарантия результата" in text
    assert "<pre>" not in text


def test_caption_preseason_mark():
    text = card.evening_caption(2, preseason=True)
    assert text.startswith("экспериментально, предсезонка")
    assert "матчи топ-6" in text


def test_card_puts_home_on_the_left_and_names_goal_diff():
    game = {
        "home": "TBL",
        "away": "WSH",
        "p_home": 0.55,
        "why": [
            "TBL stronger 5v5 xG (54.2% vs 50.0% season)",
            "WSH better EN-adjusted goal differential (3.34 GF / 2.65 GA per game)",
            "WSH hotter form (8-2-0 vs 5-5-0 last 10)",
        ],
    }
    block = card.card_blocks([game])[0]
    assert block["home"] == "Тампа"
    assert block["away"] == "Вашингтон"
    assert (block["p_home"], block["p_away"]) == (55, 45)
    assert ("5 на 5, сезон", "54,2%", "50,0%") in block["rows"]
    assert ("форма, 10 матчей", "5-5-0", "8-2-0") in block["rows"]
    assert any("Кэпиталз" in note and "3,34" in note for note in block["notes"])


def test_card_assigns_away_favorite_and_special_teams():
    games = [
        {
            "home": "TOR",
            "away": "OTT",
            "p_home": 0.41,
            "why": ["OTT stronger 5v5 xG (56.0% vs 45.3% season)"],
        },
        {
            "home": "MIN",
            "away": "BOS",
            "p_home": 0.57,
            "why": ["MIN better special teams (PP 25.2% / PK 79.8%)"],
        },
        {
            "home": "PIT",
            "away": "MTL",
            "p_home": 0.54,
            "why": [
                "PIT better 5v5 xG trend last 10 (52.4% vs 42.4%)",
                "MTL hotter form (7-3-0 vs 6-4-0 last 10)",
            ],
        },
        {"home": "EDM", "away": "VAN", "p_home": 0.7},
    ]
    blocks = card.card_blocks(games)
    assert [block["home"] for block in blocks] == ["Миннесота", "Торонто", "Питтсбург"]
    ottawa = blocks[1]
    assert (ottawa["p_home"], ottawa["p_away"]) == (41, 59)
    assert ("5 на 5, сезон", "45,3%", "56,0%") in ottawa["rows"]
    wild = blocks[0]
    assert any("Уайлд" in note and "25,2%" in note and "79,8%" in note for note in wild["notes"])
    pens = blocks[2]
    assert ("5 на 5, 10 матчей", "52,4%", "42,4%") in pens["rows"]
    assert ("форма, 10 матчей", "6-4-0", "7-3-0") in pens["rows"]


def test_render_writes_png(tmp_path: Path):
    dest = tmp_path / "evening.png"
    card.render_evening_card(
        [{"home": "CHI", "away": "BUF", "p_home": 0.37, "why": ["BUF hotter form (6-3-1 vs 2-7-1 last 10)"]}],
        dest,
    )
    assert dest.is_file()
    assert dest.stat().st_size > 10_000
    assert dest.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
