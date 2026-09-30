"""TRK-1: rebuild public tracking CSV from BOT-2 logs + NHL results; optional Sheet push."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parent
PROJECT_DIR = _SCRIPTS.parent
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from pipeline_daily import load_dotenv
from public_tracking import sync_and_maybe_push


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="Синхронизация публичного трекинга (TRK-1)")
    ap.add_argument(
        "--data-dir",
        type=Path,
        default=None,
        help="корень data/ (по умолчанию data/ в корне репозитория)",
    )
    ap.add_argument(
        "--push",
        action="store_true",
        help="отправить в Google Sheet (GOOGLE_SHEETS_WEBHOOK_URL или GOOGLE_SERVICE_ACCOUNT_FILE)",
    )
    return ap.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    load_dotenv(PROJECT_DIR / ".env")
    args = parse_args(argv)
    data_dir = args.data_dir or (PROJECT_DIR / "data")
    try:
        report = sync_and_maybe_push(data_dir=data_dir, push=args.push)
    except Exception as exc:
        print(f"[tracking] {exc}", file=sys.stderr)
        return 1
    print(
        f"[tracking] {report.rows} rows -> {report.path} "
        f"(ожидание: {report.pending}, с фактом: {report.resolved})"
    )
    if report.pushed:
        print("[tracking] pushed to Google Sheet", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
