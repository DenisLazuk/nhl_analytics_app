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

PHI_TBL = """
## FLYERS (0-1-2) at LIGHTNING (1-1-0)

**Flyers projected lineup**

Travis Konecny -- Christian Dvorak -- Matvei Michkov

Tyson Foerster -- Noah Cates -- Porter Martone

Carl Grundstrom -- Trevor Zegras -- Owen Tippett

Denver Barkey -- Sean Couturier -- Noel Acciari

Cam York -- Travis Sanheim

Simon Benoit  -- Jamie Drysdale

Nick Seeler -- David Jiricek

Dan Vladar

Joseph Woll

***Scratched:** Garrett Wilson, Alex Bump*

***Injured:** Nikita Grebenkin (upper body), Rasmus Ristolainen (undisclosed)*

**Lightning projected lineup**

Gage Goncalves -- Brayden Point -- Nikita Kucherov

Jake Guentzel -- Anthony Cirelli -- Brandon Hagel

Ilya Mikheyev -- Zemgus Girgensons -- Pontus Holmberg

Jeffrey Viel -- Conor Geekie

J.J. Moser -- John Carlson

Ryan McDonagh -- Erik Cernak

Victor Hedman -- Charle-Edouard D'Astous

Max Crozier

Andrei Vasilevskiy

Dennis Hildeby

***Scratched:** Scott Sabourin, Jansen Harkins*

***Injured:** Emil Lilleberg (undisclosed), Dominic James (hand), Yanni Gourde (hip)*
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


def test_short_fourth_line_and_extra_skater_still_parse():
    found = lu.parse_lineups(PHI_TBL)
    assert set(found) == {"PHI", "TBL"}
    lightning = found["TBL"]
    assert lightning.forwards[3] == ("Jeffrey Viel", "Conor Geekie")
    assert lightning.defense[2] == ("Victor Hedman", "Charle-Edouard D'Astous")
    assert lightning.goalies == ("Andrei Vasilevskiy", "Dennis Hildeby")
    assert "Max Crozier" not in lightning.goalies
    assert found["PHI"].goalies == ("Dan Vladar", "Joseph Woll")
    assert all(len(line) == 3 for line in found["PHI"].forwards)

    game = _game("PHI", "TBL", 23, game_id=7)
    posts, waiting = lu.ready_posts([game], found)
    assert waiting == []
    assert len(posts) == 1
    text = posts[0][1]
    assert "4️⃣: Jeffrey Viel -- Conor Geekie" in text
    assert "Max Crozier" not in text
    assert "1️⃣: Andrei Vasilevskiy" in text
    assert "2️⃣: Dennis Hildeby" in text


MIN_TBL = """
## **WILD (2-0-1) at LIGHTNING (2-1-0)**

### **7 p.m. ET; Wild+, MINNHL, The Spot**

**Wild projected lines**

Kirill Kaprizov -- Danila Yurov -- Maxim Shabanov

Blake Coleman -- Joel Eriksson Ek -- Matt Boldy

Marcus Foligno -- Ryan Hartman -- Bobby Brink

Yakov Trenin -- Michael McCarron -- Nico Sturm

Quinn Hughes -- Jared Spurgeon

Olli Maatta -- Jonas Brodin

Daemon Hunt -- Zach Bogosian

Jesper Wallstedt

Calvin Pickard

***Scratched:** David Spacek*

***Injured:** Brock Faber (skull fracture), Filip Gustavsson (lower body), Nick Foligno (upper body)*

**Lightning projected lines**

Gage Goncalves -- Brayden Point -- Nikita Kucherov

Jake Guentzel -- Anthony Cirelli -- Brandon Hagel

Ilya Mikheyev -- Zemgus Girgensons -- Pontus Holmberg

Jeffrey Viel --- Conor Geekie

J.J. Moser -- John Carlson

Ryan McDonagh -- Erik Cernak

Victor Hedman -- Charle-Edouard D'Astous

Max Crozier

Dennis Hildeby

Andrei Vasilevskiy

***Scratched:** Scott Sabourin*

***Injured:** Emil Lilleberg (undisclosed), Dominic James (hand), Yanni Gourde (hip)*

**Status report**

Hildeby will make his season debut.
"""


def test_projected_lines_header_and_triple_dash_still_parse():
    found = lu.parse_lineups(MIN_TBL)
    assert set(found) == {"MIN", "TBL"}
    assert found["MIN"].forwards[0] == ("Kirill Kaprizov", "Danila Yurov", "Maxim Shabanov")
    assert found["MIN"].goalies == ("Jesper Wallstedt", "Calvin Pickard")
    lightning = found["TBL"]
    assert lightning.forwards[3] == ("Jeffrey Viel", "Conor Geekie")
    assert lightning.defense[0] == ("J.J. Moser", "John Carlson")
    assert lightning.defense[2] == ("Victor Hedman", "Charle-Edouard D'Astous")
    assert lightning.goalies == ("Dennis Hildeby", "Andrei Vasilevskiy")
    assert "Max Crozier" not in lightning.goalies
    assert "David Spacek" not in found["MIN"].goalies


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


def test_russian_players_are_bold_caps():
    lineups = lu.parse_lineups(MTL_TOR)
    marked = {lu._player_key("Ivan Demidov"), lu._player_key("Kirill Marchenko")}
    text = lu.format_game(_game("MTL", "TOR", 23, game_id=2), lineups, marked)
    assert "2️⃣: Juraj Slafkovsky -- Alex Newhook -- <b>IVAN DEMIDOV</b>" in text
    assert "1️⃣: <b>KIRILL MARCHENKO</b> -- Auston Matthews -- Jack Roslovic" in text
    assert "Chris Kreider" in text
    assert "<b>CHRIS KREIDER</b>" not in text


def test_russian_keys_keep_only_rus_birth_country(monkeypatch):
    def fake(url, use_cache=True):
        assert "TOR/20262027" in url
        return {
            "forwards": [
                {
                    "birthCountry": "RUS",
                    "firstName": {"default": "Kirill"},
                    "lastName": {"default": "Marchenko"},
                },
                {
                    "birthCountry": "CAN",
                    "firstName": {"default": "Auston"},
                    "lastName": {"default": "Matthews"},
                },
            ]
        }

    monkeypatch.setattr("nhl_api.client.get_json", fake)
    monkeypatch.setattr(lu, "_roster_season", lambda today=None: "20262027")
    found = lu.russian_keys({"TOR"})
    assert lu._player_key("Kirill Marchenko") in found
    assert lu._player_key("Auston Matthews") not in found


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


def test_post_flag_does_not_send(capsys, monkeypatch):
    def fail_send(*_args, **_kwargs):
        raise AssertionError("send")

    monkeypatch.setattr(lu.pub, "send_telegram", fail_send)
    assert lu.main(["--post", "--to", "channel"]) == 0
    assert "составы сняты с расписания" in capsys.readouterr().out


def test_same_window_waits_until_every_game_has_lines():
    first = _game("PIT", "WSH", 21, game_id=1)
    second = _game("MTL", "TOR", 23, game_id=2)
    lineups = lu.parse_lineups(MTL_TOR)
    posts, waiting = lu.ready_posts([first, second], lineups)
    assert posts == []
    assert [game["game_id"] for game in waiting] == [1]
