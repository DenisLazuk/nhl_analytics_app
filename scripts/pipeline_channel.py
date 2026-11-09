"""BOT-3: cron chain ETL → model log → publisher → Telegram channel.

Morning recap is off since 02.10: `--post` does not send.
Evening (MSK): prediction log (BOT-2), then evening preview from that log.

Default is dry-run (stdout). Pass --post to send to TELEGRAM_CHANNEL.
"""

from __future__ import annotations

import argparse
import os
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

_SCRIPTS = Path(__file__).resolve().parent
PROJECT_DIR = _SCRIPTS.parent
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

import channel_format as fmt
import evening_card
import freshness
import log_predictions
import pred_log
import public_tracking as trk
import publish_channel as pub
from pipeline_daily import (
    PROJECT_DIR as _PD,
    load_dotenv,
    refuse_root_on_vps,
    run_pipeline,
    send_alert,
)

MSK = ZoneInfo("Europe/Moscow")
assert PROJECT_DIR == _PD


def maybe_sync_tracking(data_dir: Path, *, push: bool) -> None:
    if os.environ.get("TRACKING_SYNC", "1").strip().lower() in ("0", "false", "no"):
        return
    try:
        report = trk.sync_and_maybe_push(data_dir=data_dir, push=push)
        print(
            f"[tracking] {report.rows} rows ({report.pending} pending, {report.resolved} resolved)",
            file=sys.stderr,
        )
    except Exception as exc:
        print(f"[tracking] sync skipped: {exc}", file=sys.stderr)


def format_alert(slot: str, err: BaseException | str) -> str:
    detail = str(err).strip() or type(err).__name__
    return f"Пайплайн канала упал (BOT-3, {slot})\n{detail}"


def format_stale_alert(slate_date: date, notes: list[str]) -> str:
    lines = "\n".join(f"- {item}" for item in notes)
    return f"Вечерний слайт {slate_date.isoformat()} собран по старому кэшу\n{lines}"


def _alert_stale(slate_date: date, notes: list[str]) -> None:
    if not notes:
        return
    text = format_stale_alert(slate_date, notes)
    print(f"[alert] {text}", file=sys.stderr)
    try:
        send_alert(text)
    except Exception as exc:
        print(f"[alert] failed: {exc}", file=sys.stderr)


def moscow_today(now: datetime | None = None) -> date:
    return (now or datetime.now(MSK)).date()


def default_slate_date(slot: str, now: datetime | None = None) -> date:
    """NHL calendar date for the publisher slot (see PRD §6: NA date vs MSK morning)."""
    today = moscow_today(now)
    if slot == "morning":
        return today - timedelta(days=1)
    return today


def refresh_moneypuck(slate_date: date) -> None:
    """Скачать game-by-game за сезон слайта. Ошибка не отменяет пост."""
    try:
        from nhl_predict import load_moneypuck_season, season_for

        load_moneypuck_season(season_for(slate_date), refresh=True)
    except Exception as exc:
        print(f"[channel] MoneyPuck refresh skipped: {exc}", file=sys.stderr)


def refresh_scores(slate_date: date) -> None:
    """Подтянуть финальные счета перед утренним постом.

    ETL в 07:00 часто видит западные матчи ещё живыми, а кэш табло до этого
    мог застыть на статусе «не начался».
    """
    from nhl_store.loaders import refresh_game_results

    updated = refresh_game_results(slate_date)
    print(f"[channel] scores {slate_date.isoformat()}: {updated}", file=sys.stderr)


def run_morning(
    slate_date: date,
    *,
    data_dir: Path,
    run_etl: bool,
    post: bool,
    today_msk: date | None = None,
) -> int:
    if run_etl:
        run_pipeline(today_msk or moscow_today())
    refresh_scores(slate_date)
    refresh_moneypuck(slate_date)
    games = pub.resolve_games(
        "morning",
        slate_date,
        from_json=None,
        predict=False,
        data_dir=data_dir,
    )
    text = pub.format_post("morning", games, preseason=False)
    maybe_sync_tracking(data_dir, push=False)
    if not text:
        print(fmt.SKIP_POST)
        return 0
    print(text)
    if not post:
        return 0
    if not pub.send_telegram(text, parse_mode="HTML"):
        return 1
    print("[channel] morning sent -> channel", file=sys.stderr)
    return 0


def run_evening(
    slate_date: date,
    *,
    data_dir: Path,
    post: bool,
    run_log=None,
    skip_log: bool = False,
) -> int:
    run_log = run_log or log_predictions.run_log
    notes: list[str] = []
    if skip_log:
        if pred_log.read_log(slate_date, data_dir=data_dir) is None:
            raise ValueError(f"no prediction log for {slate_date.isoformat()}")
        maybe_sync_tracking(data_dir, push=False)
    else:
        freshness.arm()
        try:
            try:
                run_log(slate_date, data_dir=data_dir)
                maybe_sync_tracking(data_dir, push=False)
            except Exception as exc:
                existing = pred_log.read_log(slate_date, data_dir=data_dir)
                if existing and existing.get("games"):
                    print(
                        f"[channel] BOT-2 refresh failed ({exc}); using existing log",
                        file=sys.stderr,
                    )
                    freshness.note(
                        f"модель на {slate_date.isoformat()} не пересчиталась ({exc}); "
                        "в пост ушёл сохранённый лог"
                    )
                    maybe_sync_tracking(data_dir, push=False)
                else:
                    raise
        finally:
            notes = freshness.drain()
    _alert_stale(slate_date, notes)
    games = pub.resolve_games(
        "evening",
        slate_date,
        from_json=None,
        predict=False,
        data_dir=data_dir,
    )
    if not games:
        print(fmt.SKIP_POST)
        return 0
    caption = evening_card.evening_caption(len(games))
    photo = evening_card.render_evening_card(
        games,
        data_dir / "channel" / f"evening-{slate_date.isoformat()}.png",
    )
    print(caption)
    print(photo)
    if not post:
        return 0
    if not pub.send_telegram_photo(photo, caption):
        return 1
    print("[channel] evening sent -> channel", file=sys.stderr)
    return 0


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="Пайплайн канала утро/вечер (BOT-3)")
    ap.add_argument("slot", choices=("morning", "evening"))
    ap.add_argument(
        "--date",
        help="дата слайта NHL YYYY-MM-DD (по умолчанию: вчера для утра, сегодня МСК для вечера)",
    )
    ap.add_argument("--post", action="store_true", help="отправить в TELEGRAM_CHANNEL")
    ap.add_argument(
        "--skip-etl",
        action="store_true",
        help="утро: не вызывать ETL (если уже отработал INF-1 в 07:00)",
    )
    ap.add_argument(
        "--skip-log",
        action="store_true",
        help="вечер: не пересчитывать модель, читать готовый лог BOT-2",
    )
    return ap.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    load_dotenv(PROJECT_DIR / ".env")
    args = parse_args(argv)
    slot = args.slot
    now = datetime.now(MSK)
    try:
        refuse_root_on_vps()
        raw = (args.date or os.environ.get("PIPELINE_DATE", "")).strip()
        slate_date = date.fromisoformat(raw) if raw else default_slate_date(slot, now)
        data_dir = PROJECT_DIR / "data"
        if slot == "morning" and args.post:
            print("утренний разбор снят с расписания — в канал не отправляем")
            return 0
        if slot == "morning":
            code = run_morning(
                slate_date,
                data_dir=data_dir,
                run_etl=not args.skip_etl,
                post=args.post,
                today_msk=moscow_today(now),
            )
        else:
            code = run_evening(
                slate_date,
                data_dir=data_dir,
                post=args.post,
                skip_log=args.skip_log,
            )
        if code == 0 and args.post:
            push = os.environ.get("TRACKING_PUSH", "").strip() == "1"
            maybe_sync_tracking(data_dir, push=push)
        return code
    except Exception as exc:
        print(f"[channel] failed: {exc}", file=sys.stderr)
        try:
            send_alert(format_alert(slot, exc))
        except Exception as alert_exc:
            print(f"[alert] failed: {alert_exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
