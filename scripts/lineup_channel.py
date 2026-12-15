"""Составы на матч из превью NHL.com (forge).

В канал не отправляются с 11.10.2026: `--post` выходит сразу и ничего не шлёт.
Таймер на сервере нужно выключить отдельно, см. deploy/README.md.

Группа по времени старта: матчи топ-7 с разрывом не больше 2 часов уходят одним
сообщением, когда звенья есть у каждого в группе. Следующая группа не ждёт предыдущую.
Повторный запуск не шлёт уже отправленные матчи.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from html import escape
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import requests

_SCRIPTS = Path(__file__).resolve().parent
PROJECT_DIR = _SCRIPTS.parent
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

import channel_format as fmt
import publish_channel as pub
from nhl_api.client import UA
from nhl_api.schedule import get_schedule

MSK = ZoneInfo("Europe/Moscow")
ET = ZoneInfo("America/New_York")
FORGE = "https://forge-dapi.d3.nhle.com/v2/content/en-us/stories"
CLUSTER_GAP = timedelta(hours=2)
UPCOMING = frozenset({"FUT", "PRE"})
NUMS = ("1️⃣", "2️⃣", "3️⃣", "4️⃣")

# Значки как в постах про шансы на плей-офф. В вечернем анонсе их нет.
TEAM_EMOJI = {
    "ANA": "🦆",
    "BOS": "🧸",
    "BUF": "⚔️",
    "CAR": "🌀",
    "CBJ": "💣",
    "CGY": "🔥",
    "CHI": "🪶",
    "COL": "⛰️",
    "DAL": "⭐",
    "DET": "🛞",
    "EDM": "🛢️",
    "FLA": "🌅",
    "LAK": "👑",
    "MIN": "🏕️",
    "MTL": "⚜️",
    "NJD": "😈",
    "NSH": "🐯",
    "NYI": "🏝️",
    "NYR": "🗽",
    "OTT": "🏛️",
    "PHI": "🪽",
    "PIT": "🐧",
    "SEA": "🐙",
    "SJS": "🦈",
    "STL": "🎵",
    "TBL": "⚡",
    "TOR": "🍁",
    "UTA": "🦣",
    "VAN": "🐋",
    "VGK": "🛡️",
    "WPG": "✈️",
    "WSH": "🌆",
}

# Как клуб назван в заголовке «Canadiens projected lineup».
TEAM_MATCH = {
    "ANA": "ducks",
    "BOS": "bruins",
    "BUF": "sabres",
    "CAR": "hurricanes",
    "CBJ": "blue jackets",
    "CGY": "flames",
    "CHI": "blackhawks",
    "COL": "avalanche",
    "DAL": "stars",
    "DET": "red wings",
    "EDM": "oilers",
    "FLA": "panthers",
    "LAK": "kings",
    "MIN": "wild",
    "MTL": "canadiens",
    "NJD": "devils",
    "NSH": "predators",
    "NYI": "islanders",
    "NYR": "rangers",
    "OTT": "senators",
    "PHI": "flyers",
    "PIT": "penguins",
    "SEA": "kraken",
    "SJS": "sharks",
    "STL": "blues",
    "TBL": "lightning",
    "TOR": "maple leafs",
    "UTA": "mammoth",
    "VAN": "canucks",
    "VGK": "golden knights",
    "WPG": "jets",
    "WSH": "capitals",
}

_MATCH_ORDER = sorted(TEAM_MATCH.items(), key=lambda item: len(item[1]), reverse=True)


@dataclass(frozen=True)
class Lineup:
    forwards: tuple[tuple[str, ...], ...]
    defense: tuple[tuple[str, str], ...]
    goalies: tuple[str, ...]

    @property
    def complete(self) -> bool:
        lines_ok = (
            len(self.forwards) == 4
            and all(len(line) == 3 for line in self.forwards[:3])
            and len(self.forwards[3]) in (2, 3)
        )
        return lines_ok and len(self.defense) == 3 and len(self.goalies) >= 1


def projections_slug(slate: date) -> str:
    year = slate.year if slate.month >= 9 else slate.year - 1
    return f"nhl-lineup-projections-{year}-{str(year + 1)[-2:]}-season"


def clean_line(raw: str) -> str:
    text = raw.replace("\u00a0", " ")
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    text = text.replace("*", "")
    return re.sub(r"\s+", " ", text).strip()


def match_team(header: str) -> str | None:
    low = header.lower()
    for abbrev, token in _MATCH_ORDER:
        if token in low:
            return abbrev
    return None


def _unit_parts(line: str) -> list[str] | None:
    if "--" not in line and "—" not in line:
        return None
    # «---» в превью — тот же разделитель, что и «--». Один дефис внутри имени не трогаем.
    parts = re.split(r"\s*(?:—|-{2,})\s*", line)
    return [part.strip(" -") for part in parts if part.strip(" -")]


def _classify(lines: list[str]) -> Lineup | None:
    """Четвёртая тройка может быть из двух. Лишний полевой перед вратарями не вратарь."""
    parsed: list[tuple[str, ...]] = []
    for line in lines:
        parts = _unit_parts(line)
        if parts is None:
            if re.search(r"[A-Za-z]", line):
                parsed.append((line,))
            continue
        if len(parts) not in (2, 3):
            return None
        parsed.append(tuple(parts))

    forwards: list[tuple[str, ...]] = []
    defense: list[tuple[str, str]] = []
    singles: list[str] = []
    seen_pair = False
    for index, parts in enumerate(parsed):
        if len(parts) == 1:
            singles.append(parts[0])
            continue
        if singles or (len(parts) == 3 and seen_pair):
            return None
        if len(parts) == 3:
            forwards.append(parts)
            continue
        pairs_after = sum(1 for later in parsed[index + 1 :] if len(later) == 2)
        if len(forwards) == 3 and not seen_pair and pairs_after >= 3:
            forwards.append(parts)
            continue
        seen_pair = True
        defense.append((parts[0], parts[1]))

    goalies = singles[1:] if len(singles) >= 3 else list(singles)
    lineup = Lineup(tuple(forwards), tuple(defense), tuple(goalies))
    return lineup if lineup.complete else None


def parse_lineups(markdown: str) -> dict[str, Lineup]:
    """Звенья из markdown превью NHL.com. Неполный блок в результат не попадает."""
    found: dict[str, Lineup] = {}
    current: str | None = None
    bucket: list[str] = []

    def flush() -> None:
        nonlocal current, bucket
        if current:
            lineup = _classify(bucket)
            if lineup is not None:
                found[current] = lineup
        current = None
        bucket = []

    for raw in markdown.splitlines():
        line = clean_line(raw)
        if not line:
            continue
        header = re.match(r"(.+?)\s+projected line(?:up|s)\b", line, re.IGNORECASE)
        if header:
            flush()
            current = match_team(header.group(1))
            continue
        if current is None:
            continue
        low = line.lower()
        if low.startswith(("scratched", "injured", "status")) or line.startswith("#"):
            flush()
            continue
        bucket.append(line)
    flush()
    return found


def story_markdown(payload: dict[str, Any]) -> str:
    parts = payload.get("parts") or []
    return "\n".join(part.get("content") or "" for part in parts if part.get("type") == "markdown")


def _get_json(session: requests.Session, url: str, params: dict | None = None) -> dict | None:
    response = session.get(url, params=params, timeout=60)
    if response.status_code == 404:
        return None
    response.raise_for_status()
    data = response.json()
    return data if isinstance(data, dict) else None


def fetch_lineups(slate: date, games: list[dict[str, Any]], session: requests.Session | None = None) -> dict[str, Lineup]:
    """Дневная сводка NHL.com, затем карточка конкретного матча, если сводка её ещё не содержит."""
    http = session or requests.Session()
    http.headers.update(UA)
    found: dict[str, Lineup] = {}
    daily = _get_json(http, f"{FORGE}/{projections_slug(slate)}")
    if daily:
        found.update(parse_lineups(story_markdown(daily)))
    for game in games:
        if _game_ready(game, found):
            continue
        listing = _get_json(http, FORGE, {"tags.slug": f"gameid-{game['game_id']}"})
        for item in (listing or {}).get("items") or []:
            slug = item.get("slug")
            if not slug:
                continue
            story = _get_json(http, f"{FORGE}/{slug}")
            if story:
                found.update(parse_lineups(story_markdown(story)))
    return found


def parse_start(game: dict[str, Any]) -> datetime:
    raw = str(game.get("start_time_utc") or "")
    return datetime.fromisoformat(raw.replace("Z", "+00:00"))


def focus_games(slate: date) -> list[dict[str, Any]]:
    rows = []
    for game in get_schedule(slate):
        if not fmt.involves_top6(game):
            continue
        state = str(game.get("state") or "FUT").upper()
        if state not in UPCOMING:
            continue
        if not game.get("start_time_utc") or not game.get("game_id"):
            continue
        rows.append(game)
    return sorted(rows, key=parse_start)


def cluster_games(games: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    clusters: list[list[dict[str, Any]]] = []
    for game in sorted(games, key=parse_start):
        if not clusters or parse_start(game) - parse_start(clusters[-1][-1]) > CLUSTER_GAP:
            clusters.append([game])
        else:
            clusters[-1].append(game)
    return clusters


def _game_ready(game: dict[str, Any], lineups: dict[str, Lineup]) -> bool:
    return game["home"] in lineups and game["away"] in lineups


def _b(text: str) -> str:
    return f"<b>{escape(text)}</b>"


def _player_key(name: str) -> str:
    return re.sub(r"[^a-z]", "", name.lower())


def _roster_season(today: date | None = None) -> str:
    day = today or datetime.now(ET).date()
    year = day.year if day.month >= 9 else day.year - 1
    return f"{year}{year + 1}"


def _roster_players(payload: dict) -> list[dict]:
    rows: list[dict] = []
    for group in ("forwards", "defensemen", "goalies"):
        rows.extend(payload.get(group) or [])
    return rows


def russian_keys(abbrevs: set[str], session: requests.Session | None = None) -> set[str]:
    """Ключи имён игроков с birthCountry RUS. Сбой ростера не ломает пост."""
    from nhl_api.client import API_WEB, get_json

    found: set[str] = set()
    season = _roster_season()
    for abbrev in sorted(abbrevs):
        url = f"{API_WEB}/roster/{abbrev}/{season}"
        try:
            if session is None:
                payload = get_json(url)
            else:
                response = session.get(url, timeout=60)
                response.raise_for_status()
                payload = response.json()
        except Exception as exc:
            print(f"[lineups] ростер {abbrev} недоступен: {exc}", file=sys.stderr)
            continue
        if not isinstance(payload, dict):
            continue
        for player in _roster_players(payload):
            if str(player.get("birthCountry") or "").upper() != "RUS":
                continue
            first = ((player.get("firstName") or {}).get("default") or "").strip()
            last = ((player.get("lastName") or {}).get("default") or "").strip()
            full = f"{first} {last}".strip()
            if full:
                found.add(_player_key(full))
            if last:
                found.add(_player_key(last))
    return found


def _format_player(name: str, russian: set[str]) -> str:
    if _player_key(name) in russian:
        return _b(name.upper())
    return escape(name)


def _format_unit(index: int, names: tuple[str, ...], russian: set[str]) -> str:
    body = " -- ".join(_format_player(name, russian) for name in names)
    return f"{NUMS[index]}: {body}"


def _format_team(abbrev: str, lineup: Lineup, russian: set[str] | None = None) -> str:
    marked = russian or set()
    city = fmt.TEAM_CITY.get(abbrev, (fmt.team_ru(abbrev),))[0]
    mark = TEAM_EMOJI.get(abbrev, "")
    title = f"{mark} {city} {mark}".strip()
    rows = [_b(title), "", _b("🎯 ТРОЙКИ НАПАДЕНИЯ 🎯"), ""]
    for index, trio in enumerate(lineup.forwards):
        rows.append(_format_unit(index, trio, marked))
    rows += ["", _b("🛡️ ПАРЫ ЗАЩИТНИКОВ 🛡️"), ""]
    for index, pair in enumerate(lineup.defense):
        rows.append(_format_unit(index, pair, marked))
    rows += ["", _b("🥅 БРИГАДА ВРАТАРЕЙ 🥅"), ""]
    for index, goalie in enumerate(lineup.goalies):
        rows.append(_format_unit(index, (goalie,), marked))
    return "\n".join(rows)


def format_game(
    game: dict[str, Any],
    lineups: dict[str, Lineup],
    russian: set[str] | None = None,
) -> str:
    marked = russian or set()
    head = _b(f"🏒 СОСТАВ НА МАТЧ {game['away']} @ {game['home']} 🏒")
    away = _format_team(game["away"], lineups[game["away"]], marked)
    home = _format_team(game["home"], lineups[game["home"]], marked)
    return f"{head}\n\n{away}\n\n{home}"


def ready_posts(
    games: list[dict[str, Any]],
    lineups: dict[str, Lineup],
    *,
    already_sent: set[int] | None = None,
    russian: set[str] | None = None,
) -> tuple[list[tuple[list[dict[str, Any]], str]], list[dict[str, Any]]]:
    """Сообщения к отправке и матчи, по которым звеньев ещё нет."""
    sent = already_sent or set()
    pending = [game for game in games if int(game["game_id"]) not in sent]
    posts: list[tuple[list[dict[str, Any]], str]] = []
    waiting: list[dict[str, Any]] = []
    for cluster in cluster_games(pending):
        if all(_game_ready(game, lineups) for game in cluster):
            text = "\n\n".join(format_game(game, lineups, russian) for game in cluster)
            posts.append((cluster, text))
        else:
            waiting.extend(game for game in cluster if not _game_ready(game, lineups))
    return posts, waiting


def nhl_slate_date(now: datetime | None = None) -> date:
    """Дата табло NHL — календарь Нью-Йорка.

    В 03:00 МСК уже наступили следующие сутки, а матч в 05:30 ещё на вчерашнем слайте.
    """
    current = now or datetime.now(ET)
    if current.tzinfo is None:
        current = current.replace(tzinfo=ET)
    return current.astimezone(ET).date()


def sent_path(data_dir: Path, slate: date) -> Path:
    return data_dir / "lineups" / f"sent-{slate.isoformat()}.json"


def load_sent(path: Path) -> set[int]:
    if not path.is_file():
        return set()
    data = json.loads(path.read_text(encoding="utf-8"))
    return {int(item) for item in data.get("game_ids") or []}


def save_sent(path: Path, game_ids: set[int]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    merged = load_sent(path) | {int(item) for item in game_ids}
    path.write_text(json.dumps({"game_ids": sorted(merged)}, ensure_ascii=False), encoding="utf-8")


def _clock(game: dict[str, Any]) -> str:
    return parse_start(game).astimezone(MSK).strftime("%H:%M")


def run(slate: date, *, data_dir: Path, post: bool, target: str) -> int:
    games = focus_games(slate)
    if not games:
        print("нет матчей топ-7 — составы не отправляем")
        return 0
    lineups = fetch_lineups(slate, games)
    clubs = {side for game in games for side in (game["home"], game["away"])}
    marked = russian_keys(clubs)
    posts, waiting = ready_posts(
        games,
        lineups,
        already_sent=load_sent(sent_path(data_dir, slate)),
        russian=marked,
    )
    for cluster, text in posts:
        clocks = ", ".join(f"{game['away']}@{game['home']} {_clock(game)}" for game in cluster)
        print(f"--- {clocks} ---")
        print(text)
        print()
    for game in waiting:
        print(
            f"[lineups] {_clock(game)} {game['away']}@{game['home']}: превью NHL.com ещё без звеньев",
            file=sys.stderr,
        )
    if not posts:
        print("готовых групп нет")
        return 0
    if not post:
        return 0
    chat_id = pub.resolve_chat_id(target)
    ledger = sent_path(data_dir, slate)
    for cluster, text in posts:
        if not pub.send_telegram(text, chat_id=chat_id, parse_mode="HTML"):
            return 1
        save_sent(ledger, {int(game["game_id"]) for game in cluster})
    where = "бота" if target == "alert" else "канал"
    print(f"[lineups] отправлено в {where}: {len(posts)}", file=sys.stderr)
    return 0


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Составы топ-7 из превью NHL.com")
    parser.add_argument("--date", help="дата табло NHL YYYY-MM-DD (по умолчанию сегодня в Нью-Йорке)")
    parser.add_argument("--post", action="store_true", help="отправить; без флага — только текст")
    parser.add_argument("--to", choices=("alert", "channel"), default="alert")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    pub.load_dotenv(PROJECT_DIR / ".env")
    args = parse_args(argv)
    if args.post:
        print("составы сняты с расписания — в канал не отправляем")
        return 0
    slate = date.fromisoformat(args.date) if args.date else nhl_slate_date()
    return run(slate, data_dir=PROJECT_DIR / "data", post=False, target=args.to)


if __name__ == "__main__":
    sys.exit(main())
