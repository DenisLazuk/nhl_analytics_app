from __future__ import annotations

from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

import lineup_channel as lu

MTL_TOR = """
## CANADIENS (0-0-0) at MAPLE LEAFS (0-0-0)

**Canadiens projected lineup**

Chris Kreider -- Nick Suzuki -- Cole Caufield

Juraj Slafkovsky -- Alex Newhook -- Ivan Demidov

Alexandre Texier -- Phillip Danault -- Kirby Dach

Zachary Bolduc -- Jake Evans -- Josh Anderson

Mike Matheson -- Noah Dobson

Lane Hutson -- Alexandre Carrier

Jayden Struble -- Arber Xhekaj

Jakub Dobes

Samuel Montembeault

***Scratched:** Florian Xhekaj, Adam Engstrom*

**Maple Leafs projected lineup**

Kirill Marchenko -- Auston Matthews -- Jack Roslovic

Gavin McKenna -- John Tavares -- William Nylander

Easton Cowan -- Nick Paul -- Colton Sissons

Brandon Duhaime -- Teddy Blueger -- Zack MacEwen

Morgan Rielly -- Darren Raddysh

Jake McCabe -- Chris Tanev

Oliver Ekman-Larsson -- Troy Stecher

Sergei Bobrovsky

Anthony Stolarz

***Injured:** Dakota Joshua (core)*
"""


def _game(away: str, home: str, hour_utc: int, minute: int = 0, game_id: int = 1) -> dict:
    start = datetime(2026, 9, 30, hour_utc, minute, tzinfo=UTC)
    return {
        "game_id": game_id,
        "away": away,
        "home": home,
        "start_time_utc": start.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "state": "FUT",
    }


def test_parse_lineups_keeps_four_lines_three_pairs_two_goalies():
    found = lu.parse_lineups(MTL_TOR)
    assert set(found) == {"MTL", "TOR"}
    assert found["MTL"].forwards[0] == ("Chris Kreider", "Nick Suzuki", "Cole Caufield")
    assert found["MTL"].defense[2] == ("Jayden Struble", "Arber Xhekaj")
    assert found["MTL"].goalies == ("Jakub Dobes", "Samuel Montembeault")
    assert found["TOR"].forwards[0][1] == "Auston Matthews"
    assert "Florian Xhekaj" not in found["MTL"].goalies


def test_incomplete_block_is_dropped():
    text = """
**Blackhawks projected lineup**

Patrick Kane -- Connor Bedard -- Tyler Bertuzzi

**Golden Knights projected lineup**
"""
    assert lu.parse_lineups(text) == {}


def test_format_puts_away_team_then_home_in_one_post():
    lineups = lu.parse_lineups(MTL_TOR)
    text = lu.format_game(_game("MTL", "TOR", 23, game_id=2), lineups)
    assert text.startswith("<b>🏒 СОСТАВ НА МАТЧ MTL @ TOR 🏒</b>")
    assert text.index("<b>⚜️ Монреаль ⚜️</b>") < text.index("<b>🍁 Торонто 🍁</b>")
    assert "<b>🎯 ТРОЙКИ НАПАДЕНИЯ 🎯</b>" in text
    assert "<b>🛡️ ПАРЫ ЗАЩИТНИКОВ 🛡️</b>" in text
    assert "<b>🥅 БРИГАДА ВРАТАРЕЙ 🥅</b>" in text
    assert "1️⃣: Chris Kreider -- Nick Suzuki -- Cole Caufield" in text
    assert "1️⃣: Sergei Bobrovsky" in text
    assert "Scratched" not in text


def test_two_hour_gap_is_one_message_later_gap_splits():
    early = _game("PIT", "WSH", 0, game_id=10)
    mid = _game("MTL", "TOR", 2, game_id=11)
    late = _game("CHI", "VGK", 5, minute=30, game_id=12)
    clusters = lu.cluster_games([late, early, mid])
    assert [[game["game_id"] for game in cluster] for cluster in clusters] == [[10, 11], [12]]


def test_ready_cluster_posts_without_waiting_for_the_next_window():
    tor = _game("MTL", "TOR", 23, game_id=2)
    vegas = _game("CHI", "VGK", 2, minute=30, game_id=5)
    lineups = lu.parse_lineups(MTL_TOR)
    posts, waiting = lu.ready_posts([tor, vegas], lineups)
    assert len(posts) == 1
    assert posts[0][0][0]["game_id"] == 2
    assert "МОНРЕАЛЬ" not in posts[0][1]
    assert waiting[0]["game_id"] == 5


def test_slate_after_moscow_midnight_stays_on_the_nhl_night():
    late = datetime(2026, 9, 30, 3, 0, tzinfo=ZoneInfo("Europe/Moscow"))
    evening = datetime(2026, 9, 29, 19, 44, tzinfo=ZoneInfo("Europe/Moscow"))
    assert lu.nhl_slate_date(late) == date(2026, 9, 29)
    assert lu.nhl_slate_date(evening) == date(2026, 9, 29)


def test_same_window_waits_until_every_game_has_lines():
    first = _game("PIT", "WSH", 21, game_id=1)
    second = _game("MTL", "TOR", 23, game_id=2)
    lineups = lu.parse_lineups(MTL_TOR)
    posts, waiting = lu.ready_posts([first, second], lineups)
    assert posts == []
    assert [game["game_id"] for game in waiting] == [1]
