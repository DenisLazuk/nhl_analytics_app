#!/usr/bin/env python
"""Download MoneyPuck on a home connection and copy the two cache files to the VPS.

The datacenter address gets 403 from Cloudflare, so the evening job only reads
files this script has already placed in /opt/hockeynumbers/data/. The Windows task
«HockeyNumbers MoneyPuck» runs this with --from-downloads at 16:00 Europe/Moscow.
The SSH key may only run deploy/receive-moneypuck.sh.

Cloudflare also blocks scripted downloads from home. Then save all_teams.csv and
shots_{season}.zip from moneypuck.com/data.htm in a browser and run with
--from-downloads: the caches are built from those files, checked and pushed.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import zipfile
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

import nhl_predict as np

MOSCOW = ZoneInfo("Europe/Moscow")
DEFAULT_SSH = "root@104.238.27.218"
DEFAULT_KEY = Path.home() / ".ssh" / "hockeynumbers_moneypuck"
DEFAULT_DOWNLOADS = Path.home() / "Downloads"
ROWS_PER_GAME = 4  # two teams x ("all", "5on5")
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


def newest_download(folder: Path, pattern: str) -> Path | None:
    """Latest match; the browser saves repeats as 'all_teams (1).csv'."""
    files = [path for path in folder.glob(pattern) if path.is_file()]
    return max(files, key=lambda path: path.stat().st_mtime, default=None)


def _cached_latest(path: Path) -> int | None:
    if not _ready(path):
        return None
    frame = pd.read_csv(path, usecols=["gameDate"])
    return int(frame["gameDate"].max()) if not frame.empty else None


def _shot_game_ids(zip_path: Path, season: int) -> set[int]:
    with zipfile.ZipFile(zip_path) as zf, zf.open(zf.namelist()[0]) as f:
        shots = pd.read_csv(f, usecols=["game_id", "isPlayoffGame"])
    regular = shots[shots["isPlayoffGame"] == 0]
    return {season * 1_000_000 + int(game) for game in regular["game_id"].unique()}


def build_from_downloads(season: int, folder: Path) -> list[Path]:
    """Build both caches from browser downloads. Raises ValueError and keeps old files."""
    bulk = newest_download(folder, "all_teams*.csv")
    shots = newest_download(folder, f"shots_{season}*.zip")
    missing = [name for name, path in (("all_teams.csv", bulk), (f"shots_{season}.zip", shots))
               if path is None]
    if missing:
        raise ValueError(
            f"нет файлов в {folder}: {', '.join(missing)}. "
            "Скачай их в браузере на moneypuck.com/data.htm"
        )
    print(f"[mp] source {bulk.name}, {shots.name}", file=sys.stderr)

    mp = np.mp_team_games_from_bulk(bulk, season)
    if mp.empty:
        raise ValueError(f"{bulk.name}: нет матчей сезона {season}")
    per_game = mp.groupby("gameId").size()
    broken = per_game[per_game != ROWS_PER_GAME]
    if len(broken):
        raise ValueError(f"{bulk.name}: {len(broken)} матчей без полного набора строк")
    latest = int(mp["gameDate"].max())
    team_path, en_path = cache_paths(season)
    cached = _cached_latest(team_path)
    if cached is not None and latest < cached:
        raise ValueError(
            f"{bulk.name} заканчивается {latest}, а кэш уже до {cached}: файл старый"
        )
    if cached == latest:
        print(f"[mp] no new games after {cached}", file=sys.stderr)

    games = set(mp["gameId"].astype(int))
    absent = games - _shot_game_ids(shots, season)
    if absent:
        raise ValueError(
            f"{shots.name}: нет бросков для {len(absent)} матчей из {bulk.name}; "
            "скачай оба файла заново"
        )
    en = np.en_goals_from_shots_zip(shots, season, mp)

    mp.to_csv(team_path, index=False)
    print(
        f"[data] built {team_path.name} from {bulk.name}: {len(mp)} rows, "
        f"{len(games)} games, through {latest}",
        file=sys.stderr,
    )
    en.to_csv(en_path, index=False)
    print(
        f"[data] built {en_path.name} from {shots.name}: "
        f"{int(en['en_for'].sum())} EN goals in {en['gameId'].nunique()} games",
        file=sys.stderr,
    )
    return [team_path, en_path]


def run_from_downloads(
    season: int, folder: Path, *, push: bool, host: str, key: Path, run=subprocess.run
) -> int:
    try:
        paths = build_from_downloads(season, folder)
    except ValueError as exc:
        print(f"[mp] {exc}", file=sys.stderr)
        return 2
    if not push:
        return 0
    return push_files(paths, host=host, key=key, run=run)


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
    parser.add_argument(
        "--from-downloads",
        nargs="?",
        const=DEFAULT_DOWNLOADS,
        type=Path,
        default=None,
        metavar="DIR",
        help="build from all_teams.csv and shots_<season>.zip saved by a browser "
        f"(default folder: {DEFAULT_DOWNLOADS})",
    )
    args = parser.parse_args(argv)
    season = args.season if args.season is not None else season_today()
    stamp = datetime.now(MOSCOW).strftime("%Y-%m-%d %H:%M:%S %Z")
    mode = f"season {season}" + (" from browser downloads" if args.from_downloads else "")
    log = _log_path().open("a", encoding="utf-8")
    try:
        print(f"[mp] {stamp} {mode}", file=log)
        tee = _Tee(sys.stderr, log)
        old = sys.stderr
        sys.stderr = tee
        try:
            if args.from_downloads:
                code = run_from_downloads(
                    season,
                    args.from_downloads,
                    push=not args.no_push,
                    host=args.host,
                    key=args.key,
                )
            else:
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
