#!/usr/bin/env python
"""Download MoneyPuck on a home connection and copy the two cache files to the VPS.

The datacenter address gets 403 from Cloudflare, so the evening job only reads
files this script has already placed in /opt/hockeynumbers/data/. Schedule: 14:00
Europe/Moscow. The SSH key may only run deploy/receive-moneypuck.sh.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import nhl_predict as np

MOSCOW = ZoneInfo("Europe/Moscow")
DEFAULT_SSH = "root@104.238.27.218"
DEFAULT_KEY = Path.home() / ".ssh" / "hockeynumbers_moneypuck"
PUT_PATTERN = re.compile(r"^put (mp_team_games|en_goals)_\d{4}\.csv$")


def season_today(now: datetime | None = None) -> int:
    now = now or datetime.now(MOSCOW)
    if now.tzinfo is None:
        now = now.replace(tzinfo=MOSCOW)
    return np.season_for(now.astimezone(MOSCOW).date())


def put_command(filename: str) -> str:
    command = f"put {filename}"
    if PUT_PATTERN.fullmatch(command) is None:
        raise ValueError(f"refusing to send {filename}")
    return command


def ssh_program() -> str:
    """Scheduled tasks do not inherit a shell PATH, so prefer the Windows OpenSSH binary."""
    system = os.environ.get("SystemRoot")
    if system:
        candidate = Path(system) / "System32" / "OpenSSH" / "ssh.exe"
        if candidate.is_file():
            return str(candidate)
    return "ssh"


def ssh_argv(host: str, key: Path, command: str, program: str | None = None) -> list[str]:
    return [
        program or ssh_program(),
        "-i",
        str(key),
        "-o",
        "BatchMode=yes",
        "-o",
        "IdentitiesOnly=yes",
        host,
        command,
    ]


def cache_paths(season: int) -> tuple[Path, Path]:
    return (
        np.DATA_DIR / f"mp_team_games_{season}.csv",
        np.DATA_DIR / f"en_goals_{season}.csv",
    )


def _ready(path: Path) -> bool:
    return path.is_file() and path.stat().st_size > 0


def refresh_caches(season: int) -> list[Path]:
    """Download the current season. A failed download keeps the previous file."""
    team_path, en_path = cache_paths(season)
    mp = np.load_moneypuck_season(season, refresh=True)
    ready = [team_path] if _ready(team_path) else []
    try:
        np.load_en_goals(season, mp, refresh=True)
    except RuntimeError as exc:
        print(f"[mp] empty-net goals: {exc}", file=sys.stderr)
    if _ready(en_path):
        ready.append(en_path)
    return ready


def push_files(paths: list[Path], *, host: str, key: Path, run=subprocess.run) -> int:
    if not key.is_file():
        print(f"[mp] no SSH key at {key}", file=sys.stderr)
        return 1
    failed = 0
    for path in paths:
        command = put_command(path.name)
        with path.open("rb") as source:
            result = run(ssh_argv(host, key, command), stdin=source, check=False)
        if result.returncode != 0:
            failed = 1
            print(f"[mp] push failed: {path.name}", file=sys.stderr)
        else:
            print(f"[mp] pushed {path.name}", file=sys.stderr)
    return failed


def run_refresh(season: int, *, push: bool, host: str, key: Path, run=subprocess.run) -> int:
    paths = refresh_caches(season)
    if not paths:
        print(f"[mp] season {season}: nothing to send", file=sys.stderr)
        return 2
    for path in paths:
        print(f"[mp] local {path.name}", file=sys.stderr)
    if not push:
        return 0
    return push_files(paths, host=host, key=key, run=run)


def _log_path() -> Path:
    path = np.DATA_DIR / "moneypuck-refresh.log"
    path.parent.mkdir(exist_ok=True)
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Refresh MoneyPuck caches and copy them to the VPS.")
    parser.add_argument("--season", type=int, default=None)
    parser.add_argument("--no-push", action="store_true")
    parser.add_argument("--host", default=DEFAULT_SSH)
    parser.add_argument("--key", type=Path, default=DEFAULT_KEY)
    args = parser.parse_args(argv)
    season = args.season if args.season is not None else season_today()
    stamp = datetime.now(MOSCOW).strftime("%Y-%m-%d %H:%M:%S %Z")
    log = _log_path().open("a", encoding="utf-8")
    try:
        print(f"[mp] {stamp} season {season}", file=log)
        tee = _Tee(sys.stderr, log)
        old = sys.stderr
        sys.stderr = tee
        try:
            code = run_refresh(
                season,
                push=not args.no_push,
                host=args.host,
                key=args.key,
            )
        finally:
            sys.stderr = old
        print(f"[mp] exit {code}", file=log)
    finally:
        log.close()
    return code


class _Tee:
    def __init__(self, *streams):
        self.streams = streams

    def write(self, data: str) -> int:
        for stream in self.streams:
            stream.write(data)
        return len(data)

    def flush(self) -> None:
        for stream in self.streams:
            stream.flush()


if __name__ == "__main__":
    raise SystemExit(main())
