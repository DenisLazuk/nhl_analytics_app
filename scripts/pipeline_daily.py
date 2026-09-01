"""Daily ETL heartbeat (INF-1): NHL API → SQLite. No model, no channel post."""

from __future__ import annotations

import os
import sys
import tarfile
from datetime import date, datetime, timedelta
from pathlib import Path

import requests

_SCRIPTS = Path(__file__).resolve().parent
PROJECT_DIR = _SCRIPTS.parent
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from nhl_store import db_exists, init_schema, sync_date, table_counts

BACKUP_KEEP = 7
BACKUP_DIRNAME = "backups"
VPS_APP_DIR = Path("/opt/hockeynumbers")


def refuse_root_on_vps(project_dir: Path | None = None) -> None:
    """Timer runs as www-data; root-owned data/ makes SQLite and api_cache read-only."""
    candidate = project_dir or PROJECT_DIR
    if candidate.as_posix().rstrip("/") != VPS_APP_DIR.as_posix().rstrip("/"):
        return
    geteuid = getattr(os, "geteuid", None)
    if geteuid is None or geteuid() != 0:
        return
    raise PermissionError(
        "ETL от root сломает права: www-data не сможет писать в data/. "
        "Запуск: sudo -u www-data /opt/hockeynumbers/.venv/bin/python "
        "/opt/hockeynumbers/scripts/pipeline_daily.py"
    )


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


def slate_dates(today: date) -> tuple[date, date]:
    """Yesterday (boxscores) then today (schedule)."""
    return today - timedelta(days=1), today


def format_alert(err: BaseException | str) -> str:
    detail = str(err).strip() or type(err).__name__
    return f"Пайплайн упал (INF-1 ETL)\n{detail}"


def send_alert(
    text: str,
    *,
    token: str | None = None,
    chat_id: str | None = None,
    post=None,
) -> bool:
    token = token if token is not None else os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = chat_id if chat_id is not None else os.environ.get("TELEGRAM_ALERT_CHAT_ID", "").strip()
    if not token or not chat_id:
        print("[alert] skip: TELEGRAM_BOT_TOKEN or TELEGRAM_ALERT_CHAT_ID missing", file=sys.stderr)
        return False
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    poster = post or requests.post
    resp = poster(url, json={"chat_id": chat_id, "text": text}, timeout=30)
    resp.raise_for_status()
    return True


def rotate_backups(backup_dir: Path, *, keep: int = BACKUP_KEEP) -> None:
    archives = sorted(backup_dir.glob("nhl-*.tar.gz"), key=lambda p: p.name)
    extra = len(archives) - keep
    if extra <= 0:
        return
    for path in archives[:extra]:
        path.unlink(missing_ok=True)


def backup_data(
    data_dir: Path,
    backup_dir: Path,
    *,
    now: datetime | None = None,
    keep: int = BACKUP_KEEP,
) -> Path | None:
    db = data_dir / "nhl.db"
    if not db.is_file():
        return None
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = (now or datetime.now()).strftime("%Y%m%d-%H%M%S")
    tar_path = backup_dir / f"nhl-{stamp}.tar.gz"
    csv_path = data_dir / "waitlist" / "signups.csv"
    with tarfile.open(tar_path, "w:gz") as tar:
        tar.add(db, arcname="nhl.db")
        if csv_path.is_file():
            tar.add(csv_path, arcname="waitlist/signups.csv")
    rotate_backups(backup_dir, keep=keep)
    return tar_path


def run_pipeline(
    today: date,
    *,
    data_dir: Path = PROJECT_DIR / "data",
    ensure_schema=init_schema,
    exists=db_exists,
    sync=sync_date,
    counts=table_counts,
    do_backup=backup_data,
) -> None:
    if not exists():
        path = ensure_schema()
        print(f"[etl] schema ready -> {path}")
    yesterday, today_d = slate_dates(today)
    for day in (yesterday, today_d):
        stats = sync(day)
        print(f"[etl] synced {day}: {stats}")
    print("[etl] status:")
    for table, n in counts().items():
        print(f"  {table}: {n}")
    tar_path = do_backup(data_dir, data_dir / BACKUP_DIRNAME)
    if tar_path is not None:
        print(f"[etl] backup -> {tar_path}")


def main() -> int:
    load_dotenv(PROJECT_DIR / ".env")
    raw = os.environ.get("PIPELINE_DATE", "").strip()
    try:
        refuse_root_on_vps()
        today = date.fromisoformat(raw) if raw else date.today()
        run_pipeline(today)
        return 0
    except Exception as exc:
        print(f"[etl] failed: {exc}", file=sys.stderr)
        try:
            send_alert(format_alert(exc))
        except Exception as alert_exc:
            print(f"[alert] failed: {alert_exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
