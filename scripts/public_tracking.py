"""TRK-1: public prediction tracking CSV (+ optional Google Sheet push)."""

from __future__ import annotations

import csv
import os
import sqlite3
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

_SCRIPTS = Path(__file__).resolve().parent
PROJECT_DIR = _SCRIPTS.parent

PUBLIC_SHEET_ID = "1M31sb4BrVShDnP8vDQ5Uu8XVO5QlsAJz_UFvcX7i_oc"
TRACKING_FIELDS = (
    "дата",
    "матч",
    "прогноз",
    "вероятность",
    "confidence",
    "факт",
    "hit_miss",
    "сезон",
    "опубликовано_до_матча",
    "топ6",
    "комментарий",
)

GetResult = Callable[[date, str, str], dict[str, Any] | None]

_SETTLED = frozenset({"OFF", "FINAL", "OFFICIAL"})


@dataclass
class SyncReport:
    rows: int
    pending: int
    resolved: int
    path: Path
    pushed: bool


def default_tracking_path(data_dir: Path | None = None) -> Path:
    root = data_dir or (PROJECT_DIR / "data")
    return root / "tracking" / "Публичный трекинг.csv"


def season_label(slate_date: date) -> str:
    start = slate_date.year if slate_date.month >= 9 else slate_date.year - 1
    return f"{start}-{start + 1}"


def match_label(home: str, away: str) -> str:
    return f"{away} @ {home}"


def probability_label(p_home: float, p_away: float) -> str:
    p = max(p_home, p_away)
    return f"{p * 100:.1f}%".replace(".", ",")


def forecast_team(row: dict[str, str]) -> str:
    lean = (row.get("lean") or "").strip()
    if lean:
        return lean
    p_home = float(row["p_home"])
    return row["home"] if p_home >= 0.5 else row["away"]


def _winner(home: str, away: str, home_score: int, away_score: int) -> str:
    if home_score > away_score:
        return home
    if away_score > home_score:
        return away
    return ""


def decisive_outcome(outcome: dict[str, Any] | None) -> bool:
    """Итог можно закрывать только у сыгранного матча с разным счётом."""
    if not outcome:
        return False
    if str(outcome.get("state") or "").upper() not in _SETTLED:
        return False
    home_score = outcome.get("home_score")
    away_score = outcome.get("away_score")
    if home_score is None or away_score is None:
        return False
    return int(home_score) != int(away_score)


def result_labels(
    home: str,
    away: str,
    home_score: int | None,
    away_score: int | None,
    forecast: str,
) -> tuple[str, str]:
    if home_score is None or away_score is None:
        return "", "ожидание"
    # Тот же порядок, что в колонке «матч» и в протоколе НХЛ: гости слева.
    score = f"{away_score}–{home_score}"
    winner = _winner(home, away, home_score, away_score)
    if not winner:
        return score, "—"
    hit = "да" if forecast == winner else "нет"
    return score, hit


def row_key(slate_date: date, home: str, away: str) -> tuple[str, str, str]:
    return slate_date.isoformat(), home, away


def read_tracking(path: Path) -> list[dict[str, str]]:
    if not path.is_file():
        return []
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        return [dict(row) for row in reader if row.get("дата")]


def write_tracking(path: Path, rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(TRACKING_FIELDS))
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in TRACKING_FIELDS})


def read_predictions(data_dir: Path) -> list[dict[str, str]]:
    ledger = data_dir / "preds" / "predictions.csv"
    if not ledger.is_file():
        return []
    with ledger.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        return [dict(row) for row in reader if row.get("date")]


def _query_result(
    slate_date: date,
    home: str,
    away: str,
    *,
    db_path: Path,
) -> dict[str, Any] | None:
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            """
            SELECT home_score, away_score, state
            FROM games
            WHERE game_date = ? AND home_abbrev = ? AND away_abbrev = ? AND game_type = 2
            """,
            (slate_date.isoformat(), home, away),
        ).fetchone()
    if row is None:
        return None
    return {
        "home_score": row["home_score"],
        "away_score": row["away_score"],
        "state": row["state"],
    }


def result_from_db(
    slate_date: date,
    home: str,
    away: str,
    *,
    db_path: Path | None = None,
) -> dict[str, Any] | None:
    from nhl_store.db import db_path as resolve_db
    from nhl_store.loaders import refresh_game_results

    path = resolve_db(db_path)
    if not path.is_file():
        return None
    found = _query_result(slate_date, home, away, db_path=path)
    if decisive_outcome(found):
        return found
    refresh_game_results(slate_date, path=path)
    found = _query_result(slate_date, home, away, db_path=path)
    return found if decisive_outcome(found) else None


def build_tracking_row(
    pred: dict[str, str],
    *,
    existing: dict[str, str] | None,
    get_result: GetResult,
) -> dict[str, str]:
    slate_date = date.fromisoformat(pred["date"])
    home, away = pred["home"], pred["away"]
    forecast = forecast_team(pred)
    p_home = float(pred["p_home"])
    p_away = float(pred["p_away"])
    outcome = get_result(slate_date, home, away)
    fact, hit = "", "ожидание"
    if decisive_outcome(outcome):
        fact, hit = result_labels(
            home,
            away,
            int(outcome["home_score"]),
            int(outcome["away_score"]),
            forecast,
        )
    preserved = existing or {}
    return {
        "дата": slate_date.isoformat(),
        "матч": match_label(home, away),
        "прогноз": forecast,
        "вероятность": probability_label(p_home, p_away),
        "confidence": pred.get("confidence") or "",
        "факт": fact,
        "hit_miss": hit,
        "сезон": season_label(slate_date),
        "опубликовано_до_матча": preserved.get("опубликовано_до_матча") or "да",
        "топ6": "да" if pred.get("top6") == "1" else "нет",
        "комментарий": preserved.get("комментарий") or "",
    }


def sync_tracking(
    *,
    data_dir: Path | None = None,
    tracking_path: Path | None = None,
    get_result: GetResult | None = None,
) -> SyncReport:
    root = data_dir or (PROJECT_DIR / "data")
    path = tracking_path or default_tracking_path(root)
    get_result = get_result or result_from_db

    existing_rows = read_tracking(path)
    existing_by_key: dict[tuple[str, str, str], dict[str, str]] = {}
    for r in existing_rows:
        match = r.get("матч", "")
        if " @ " not in match:
            continue
        away, home = match.split(" @ ", 1)
        existing_by_key[row_key(date.fromisoformat(r["дата"]), home, away)] = r

    preds = read_predictions(root)
    preds.sort(key=lambda r: (r["date"], r["home"], r["away"]))

    out: list[dict[str, str]] = []
    pending = resolved = 0
    for pred in preds:
        key = row_key(date.fromisoformat(pred["date"]), pred["home"], pred["away"])
        row = build_tracking_row(
            pred,
            existing=existing_by_key.get(key),
            get_result=get_result,
        )
        out.append(row)
        if row["hit_miss"] == "ожидание":
            pending += 1
        elif row["hit_miss"] in ("да", "нет"):
            resolved += 1

    write_tracking(path, out)
    return SyncReport(rows=len(out), pending=pending, resolved=resolved, path=path, pushed=False)


def sheet_values(rows: list[dict[str, str]]) -> list[list[str]]:
    header = list(TRACKING_FIELDS)
    body = [[row.get(col, "") for col in header] for row in rows]
    return [header] + body


def push_to_google_sheet(
    rows: list[dict[str, str]],
    *,
    spreadsheet_id: str | None = None,
    credentials_file: Path | None = None,
) -> None:
    cred_path = credentials_file
    if cred_path is None:
        raw = os.environ.get("GOOGLE_SERVICE_ACCOUNT_FILE", "").strip()
        if raw:
            cred_path = Path(raw)
    if cred_path is None or not cred_path.is_file():
        raise FileNotFoundError(
            "GOOGLE_SERVICE_ACCOUNT_FILE не задан или файл не найден. "
            "Дайте сервисному аккаунту доступ редактором к таблице, либо импортируйте CSV вручную."
        )
    try:
        from google.auth.transport.requests import Request
        from google.oauth2 import service_account
    except ImportError as exc:
        raise ImportError(
            "Для --push нужен пакет google-auth: pip install google-auth"
        ) from exc

    import requests

    sheet_id = (spreadsheet_id or os.environ.get("GOOGLE_SHEETS_ID") or PUBLIC_SHEET_ID).strip()
    scopes = ["https://www.googleapis.com/auth/spreadsheets"]
    creds = service_account.Credentials.from_service_account_file(str(cred_path), scopes=scopes)
    creds.refresh(Request())
    values = sheet_values(rows)
    url = (
        f"https://sheets.googleapis.com/v4/spreadsheets/{sheet_id}/values/A1"
        f"?valueInputOption=USER_ENTERED"
    )
    resp = requests.put(
        url,
        headers={"Authorization": f"Bearer {creds.token}"},
        json={"values": values},
        timeout=60,
    )
    resp.raise_for_status()


def push_webhook(rows: list[dict[str, str]], url: str) -> None:
    import requests

    resp = requests.post(url, json={"values": sheet_values(rows)}, timeout=60)
    resp.raise_for_status()


def sync_and_maybe_push(
    *,
    data_dir: Path | None = None,
    tracking_path: Path | None = None,
    push: bool = False,
    get_result: GetResult | None = None,
) -> SyncReport:
    report = sync_tracking(data_dir=data_dir, tracking_path=tracking_path, get_result=get_result)
    rows = read_tracking(report.path)
    if not push:
        return report
    webhook = os.environ.get("GOOGLE_SHEETS_WEBHOOK_URL", "").strip()
    if webhook:
        if "docs.google.com/spreadsheets" in webhook:
            raise ValueError(
                "GOOGLE_SHEETS_WEBHOOK_URL — это URL Web App (https://script.google.com/macros/s/…/exec), "
                "не ссылка на открытие таблицы в браузере."
            )
        push_webhook(rows, webhook)
        report.pushed = True
        return report
    cred_raw = os.environ.get("GOOGLE_SERVICE_ACCOUNT_FILE", "").strip()
    if not cred_raw or not Path(cred_raw).is_file():
        raise FileNotFoundError(
            "Для --push задайте в .env GOOGLE_SHEETS_WEBHOOK_URL (Deploy → Web app → exec URL) "
            "или GOOGLE_SERVICE_ACCOUNT_FILE с JSON-ключом service account."
        )
    push_to_google_sheet(rows, credentials_file=Path(cred_raw))
    report.pushed = True
    return report
