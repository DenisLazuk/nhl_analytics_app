"""BOT-2: day prediction log (JSON + CSV). Publisher reads; model writes once."""

from __future__ import annotations

import csv
import json
import sys
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

_SCRIPTS = Path(__file__).resolve().parent
PROJECT_DIR = _SCRIPTS.parent
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from channel_format import TOP6

CSV_FIELDS = (
    "date",
    "home",
    "away",
    "p_home",
    "p_away",
    "total_goals",
    "confidence",
    "lean",
    "why",
    "top6",
)


def default_data_dir() -> Path:
    return PROJECT_DIR / "data"


def preds_dir(data_dir: Path | None = None) -> Path:
    return (data_dir or default_data_dir()) / "preds"


def json_path(slate_date: date, *, data_dir: Path | None = None) -> Path:
    return preds_dir(data_dir) / f"{slate_date.isoformat()}.json"


def csv_path(*, data_dir: Path | None = None) -> Path:
    return preds_dir(data_dir) / "predictions.csv"


def _why_list(raw: Any) -> list[str]:
    if raw is None:
        return []
    if isinstance(raw, list):
        return [str(item).strip() for item in raw if str(item).strip()]
    return [part.strip() for part in str(raw).split(";") if part.strip()]


def normalize_game(game: dict[str, Any]) -> dict[str, Any]:
    home = str(game["home"])
    away = str(game["away"])
    if game.get("p_home") is None:
        raise ValueError(f"prediction missing p_home for {away}@{home}")
    p_home = float(game["p_home"])
    p_away = game.get("p_away")
    p_away_f = float(p_away) if p_away is not None else 1.0 - p_home
    total = game.get("total_goals")
    if total is None:
        total = game.get("total")
    lean = game.get("lean") or (home if p_home >= 0.5 else away)
    return {
        "home": home,
        "away": away,
        "p_home": p_home,
        "p_away": p_away_f,
        "total_goals": None if total is None else float(total),
        "confidence": str(game.get("confidence") or ""),
        "why": _why_list(game.get("why")),
        "lean": str(lean),
    }


def _csv_row(slate_date: date, game: dict[str, Any]) -> dict[str, str]:
    # Column name stays top6 so the public sheet schema does not change.
    # From 2026-11-21 the flag is the seven-team slate, including MTL.
    top6 = game["home"] in TOP6 or game["away"] in TOP6
    total = game.get("total_goals")
    return {
        "date": slate_date.isoformat(),
        "home": game["home"],
        "away": game["away"],
        "p_home": f"{game['p_home']:.6f}",
        "p_away": f"{game['p_away']:.6f}",
        "total_goals": "" if total is None else f"{total:.2f}",
        "confidence": game.get("confidence") or "",
        "lean": game.get("lean") or "",
        "why": "; ".join(game.get("why") or []),
        "top6": "1" if top6 else "0",
    }


def _read_csv_rows(path: Path) -> list[dict[str, str]]:
    if not path.is_file():
        return []
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        return [dict(row) for row in reader if row.get("date")]


def _write_csv_rows(path: Path, rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(CSV_FIELDS))
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in CSV_FIELDS})


def write_log(
    slate_date: date,
    games: list[dict[str, Any]],
    *,
    data_dir: Path | None = None,
    generated_at: str | None = None,
) -> dict[str, Any]:
    normalized = [normalize_game(game) for game in games]
    stamp = generated_at or datetime.now(UTC).isoformat()
    payload = {
        "date": slate_date.isoformat(),
        "generated_at": stamp,
        "games": normalized,
    }
    day_path = json_path(slate_date, data_dir=data_dir)
    day_path.parent.mkdir(parents=True, exist_ok=True)
    day_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    ledger = csv_path(data_dir=data_dir)
    kept = [row for row in _read_csv_rows(ledger) if row.get("date") != slate_date.isoformat()]
    kept.extend(_csv_row(slate_date, game) for game in normalized)
    _write_csv_rows(ledger, kept)
    return payload


def read_log(slate_date: date, *, data_dir: Path | None = None) -> dict[str, Any] | None:
    path = json_path(slate_date, data_dir=data_dir)
    if not path.is_file():
        return None
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    games = data.get("games")
    if not isinstance(games, list):
        raise ValueError(f"{path}: expected object with 'games'")
    data["games"] = [normalize_game(game) for game in games]
    return data


def merge_predictions(
    games: list[dict[str, Any]],
    logged: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    by_pair = {(row["home"], row["away"]): row for row in logged}
    out: list[dict[str, Any]] = []
    keys = ("p_home", "p_away", "confidence", "why", "lean", "total_goals")
    for game in games:
        extra = by_pair.get((game["home"], game["away"])) or by_pair.get((game["away"], game["home"]))
        merged = dict(game)
        if extra:
            for key in keys:
                if extra.get(key) is not None:
                    merged[key] = extra[key]
        out.append(merged)
    return out


def predict_slate(
    slate_date: date,
    *,
    get_slate=None,
    load_context=None,
    predict_game=None,
    why_factors=None,
) -> list[dict[str, Any]]:
    import nhl_predict as model

    get_slate = get_slate or model.get_slate
    load_context = load_context or model.load_context
    predict_game = predict_game or model.predict_game
    why_factors = why_factors or model.why_factors
    slate = get_slate(slate_date)
    if not slate:
        return []
    ctx = load_context(slate_date)
    out: list[dict[str, Any]] = []
    for game in slate:
        result = predict_game(ctx, game["home"], game["away"])
        pred = result["pred"]
        why = why_factors(result["h"], result["a"], pred["contribs"])
        row = {
            "home": game["home"],
            "away": game["away"],
            "p_home": pred["p_home"],
            "p_away": 1.0 - pred["p_home"],
            "total_goals": pred.get("total"),
            "confidence": pred["confidence"],
            "why": why[:4],
            "lean": result["lean"],
        }
        out.append(row)
    return out
