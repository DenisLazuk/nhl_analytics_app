"""BOT-2: run the model once for an NHL slate date and persist the prediction log."""

from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parent
PROJECT_DIR = _SCRIPTS.parent
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

import pred_log


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="Записать лог прогнозов дня (BOT-2)")
    ap.add_argument("--date", required=True, help="дата календаря NHL/ET YYYY-MM-DD")
    ap.add_argument(
        "--data-dir",
        type=Path,
        default=None,
        help="корень data/ (по умолчанию data/ в корне репозитория)",
    )
    return ap.parse_args(argv)


def run_log(
    slate_date: date,
    *,
    data_dir: Path | None = None,
    predict_slate=None,
    write_log=None,
) -> dict:
    predict_slate = predict_slate or pred_log.predict_slate
    write_log = write_log or pred_log.write_log
    games = predict_slate(slate_date)
    return write_log(slate_date, games, data_dir=data_dir)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    slate_date = date.fromisoformat(args.date)
    data_dir = args.data_dir or pred_log.default_data_dir()
    try:
        payload = run_log(slate_date, data_dir=data_dir)
    except Exception as exc:
        print(f"[log] {exc}", file=sys.stderr)
        return 1
    n = len(payload.get("games") or [])
    day = pred_log.json_path(slate_date, data_dir=data_dir)
    print(f"[log] {n} games -> {day}")
    try:
        import public_tracking as trk

        report = trk.sync_tracking(data_dir=data_dir)
        print(
            f"[tracking] {report.rows} rows -> {report.path.name} "
            f"({report.pending} pending)",
            file=sys.stderr,
        )
    except Exception as exc:
        print(f"[tracking] sync skipped: {exc}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
