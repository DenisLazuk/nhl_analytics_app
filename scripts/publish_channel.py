"""BOT-1: format a top-7 morning/evening post and optionally send it to Telegram.

Default is dry-run (stdout). Cron chain: `pipeline_channel.py` (BOT-3). Prediction log is BOT-2
(`pred_log` / `log_predictions.py`). Do not post archive recaps as today's morning.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import Any

import requests

_SCRIPTS = Path(__file__).resolve().parent
PROJECT_DIR = _SCRIPTS.parent
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

import channel_format as fmt
import evening_card
import pred_log

Poster = Callable[..., Any]


def load_dotenv(path: Path) -> None:
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip("'").strip('"')
        if key:
            os.environ.setdefault(key, value)


def season_for(slate_date: date) -> int:
    return slate_date.year - 1 if slate_date.month < 9 else slate_date.year


def load_slate_json(path: Path) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if isinstance(data, list):
        return data
    games = data.get("games")
    if not isinstance(games, list):
        raise ValueError(f"{path}: expected a list or an object with 'games'")
    return games


def load_slate_from_store(slate_date: date) -> list[dict[str, Any]]:
    try:
        from nhl_store import db_exists
        from nhl_store.readers import get_slate as store_get_slate

        if db_exists():
            rows = store_get_slate(slate_date)
            if rows:
                return rows
    except Exception as exc:
        print(f"[publish] sqlite slate skipped: {exc}", file=sys.stderr)
    from nhl_api import get_slate as api_get_slate

    return api_get_slate(slate_date)


def attach_xg_from_mp_cache(
    games: list[dict[str, Any]],
    slate_date: date,
    *,
    cache_path: Path | None = None,
) -> list[dict[str, Any]]:
    path = cache_path or (PROJECT_DIR / "data" / f"mp_team_games_{season_for(slate_date)}.csv")
    if not path.is_file():
        return games
    wanted = {(g["home"], g["away"]) for g in games}
    found: dict[tuple[str, str], dict[str, float]] = {}
    day = int(slate_date.strftime("%Y%m%d"))
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            if row.get("situation") != "5on5":
                continue
            try:
                if int(float(row["gameDate"])) != day:
                    continue
            except (KeyError, TypeError, ValueError):
                continue
            team = row.get("team") or ""
            opp = row.get("opposingTeam") or ""
            try:
                xgf = float(row["xGoalsFor"])
            except (KeyError, TypeError, ValueError):
                continue
            loc = (row.get("home_or_away") or "").upper()
            if loc == "H" and (team, opp) in wanted:
                found.setdefault((team, opp), {})["xg_home"] = xgf
            elif loc == "A" and (opp, team) in wanted:
                found.setdefault((opp, team), {})["xg_away"] = xgf
    out = []
    for game in games:
        extra = found.get((game["home"], game["away"]), {})
        merged = dict(game)
        if "xg_home" in extra and merged.get("xg_home") is None:
            merged["xg_home"] = extra["xg_home"]
        if "xg_away" in extra and merged.get("xg_away") is None:
            merged["xg_away"] = extra["xg_away"]
        out.append(merged)
    return out


def games_from_predict(
    slate_date: date,
    *,
    get_slate=None,
    load_context=None,
    predict_game=None,
    why_factors=None,
) -> list[dict[str, Any]]:
    rows = pred_log.predict_slate(
        slate_date,
        get_slate=get_slate,
        load_context=load_context,
        predict_game=predict_game,
        why_factors=why_factors,
    )
    return fmt.filter_top6(rows)


def resolve_games(
    slot: str,
    slate_date: date,
    *,
    from_json: Path | None,
    predict: bool,
    data_dir: Path | None = None,
) -> list[dict[str, Any]]:
    if from_json is not None:
        games = load_slate_json(from_json)
    elif predict:
        if slot != "evening":
            raise ValueError("--predict только для evening")
        games = pred_log.predict_slate(slate_date)
        pred_log.write_log(slate_date, games, data_dir=data_dir)
    else:
        logged = pred_log.read_log(slate_date, data_dir=data_dir)
        if slot == "evening" and logged is not None:
            games = logged["games"]
        else:
            games = load_slate_from_store(slate_date)
            if slot == "morning":
                games = attach_xg_from_mp_cache(games, slate_date)
                if logged is not None:
                    games = pred_log.merge_predictions(games, logged["games"])
    if slot == "morning":
        return fmt.filter_morning(games)
    return fmt.filter_top6(games)


def format_post(
    slot: str,
    games: list[dict[str, Any]],
    *,
    preseason: bool = False,
) -> str:
    if slot == "morning":
        text = fmt.format_morning(games)
    else:
        text = fmt.format_evening(games)
    return fmt.with_preseason(text, preseason)


def resolve_chat_id(target: str) -> str:
    if target == "alert":
        return os.environ.get("TELEGRAM_ALERT_CHAT_ID", "").strip()
    return os.environ.get("TELEGRAM_CHANNEL", "").strip()


def send_telegram_photo(
    photo: Path,
    caption: str,
    *,
    token: str | None = None,
    chat_id: str | None = None,
    post: Poster | None = None,
) -> bool:
    token = token if token is not None else os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = chat_id if chat_id is not None else os.environ.get("TELEGRAM_CHANNEL", "").strip()
    if not token or not chat_id:
        print("[publish] skip: TELEGRAM_BOT_TOKEN or chat id missing", file=sys.stderr)
        return False
    poster = post or requests.post
    url = f"https://api.telegram.org/bot{token}/sendPhoto"
    with photo.open("rb") as handle:
        resp = poster(
            url,
            data={"chat_id": chat_id, "caption": caption},
            files={"photo": handle},
            timeout=60,
        )
    resp.raise_for_status()
    return True


def send_telegram(
    text: str,
    *,
    token: str | None = None,
    chat_id: str | None = None,
    post: Poster | None = None,
    parse_mode: str | None = None,
) -> bool:
    token = token if token is not None else os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = chat_id if chat_id is not None else os.environ.get("TELEGRAM_CHANNEL", "").strip()
    if not token or not chat_id:
        print("[publish] skip: TELEGRAM_BOT_TOKEN or chat id missing", file=sys.stderr)
        return False
    poster = post or requests.post
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    for chunk in fmt.split_telegram(text):
        payload: dict[str, Any] = {"chat_id": chat_id, "text": chunk}
        if parse_mode:
            payload["parse_mode"] = parse_mode
        resp = poster(url, json=payload, timeout=30)
        resp.raise_for_status()
    return True


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="Publisher утро/вечер в канал (BOT-1)")
    ap.add_argument("slot", choices=("morning", "evening"))
    ap.add_argument("--date", required=True, help="дата календаря NHL/ET YYYY-MM-DD")
    ap.add_argument("--from-json", type=Path, help="слайт JSON (контракт ARCHITECTURE §5)")
    ap.add_argument("--predict", action="store_true", help="вечер: посчитать слайт и записать лог BOT-2")
    ap.add_argument("--post", action="store_true", help="отправить; без флага — dry-run")
    ap.add_argument("--to", choices=("channel", "alert"), default="channel")
    ap.add_argument(
        "--preseason",
        action="store_true",
        help="CH-10a: тот же каркас + пометка «экспериментально, предсезонка»",
    )
    return ap.parse_args(argv)


def _configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            try:
                reconfigure(encoding="utf-8")
            except Exception:
                pass


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    load_dotenv(PROJECT_DIR / ".env")
    args = parse_args(argv)
    slate_date = date.fromisoformat(args.date)
    try:
        games = resolve_games(
            args.slot,
            slate_date,
            from_json=args.from_json,
            predict=args.predict,
            data_dir=PROJECT_DIR / "data",
        )
        if args.slot == "evening":
            if not games:
                text = ""
                photo = None
            else:
                text = evening_card.evening_caption(len(games), preseason=args.preseason)
                photo = evening_card.render_evening_card(
                    games,
                    PROJECT_DIR / "data" / "channel" / f"evening-{slate_date.isoformat()}.png",
                )
        else:
            text = format_post(args.slot, games, preseason=args.preseason)
            photo = None
    except ValueError as exc:
        print(f"[publish] {exc}", file=sys.stderr)
        return 1
    if not text:
        print(fmt.SKIP_POST)
        return 0
    print(text)
    if photo is not None:
        print(photo)
    if not args.post:
        return 0
    chat_id = resolve_chat_id(args.to)
    if photo is not None:
        ok = send_telegram_photo(photo, text, chat_id=chat_id)
    else:
        ok = send_telegram(text, chat_id=chat_id, parse_mode="HTML")
    if not ok:
        return 1
    print(f"[publish] sent -> {args.to}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
