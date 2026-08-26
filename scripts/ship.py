#!/usr/bin/env python
"""Lint + tests, then git add / commit / push.

Usage (from anywhere in the repo, Git Bash or PowerShell):

    python scripts/ship.py "короткое сообщение коммита"
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

SECRET_NAMES = {".env", ".pem", ".key", "credentials.json", "signups.csv"}


def repo_root() -> Path:
    result = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"],
        check=True,
        capture_output=True,
        text=True,
    )
    return Path(result.stdout.strip())


def run(args: list[str], cwd: Path) -> None:
    print("+", *args)
    subprocess.run(args, check=True, cwd=cwd)


def staged_files(cwd: Path) -> list[str]:
    result = subprocess.run(
        ["git", "diff", "--cached", "--name-only"],
        check=True,
        capture_output=True,
        text=True,
        cwd=cwd,
    )
    return [line.strip() for line in result.stdout.splitlines() if line.strip()]


def looks_secret(path: str) -> bool:
    name = Path(path).name.lower()
    return name in SECRET_NAMES or name.endswith(".pem") or name.endswith(".key")


def main() -> int:
    message = " ".join(sys.argv[1:]).strip()
    if not message:
        print('Usage: python scripts/ship.py "commit message"', file=sys.stderr)
        return 2

    root = repo_root()
    py = sys.executable

    run([py, "-m", "ruff", "check", "scripts", "tests"], root)
    run([py, "-m", "pytest"], root)
    run(["git", "add", "-A"], root)

    staged = staged_files(root)
    secrets = [path for path in staged if looks_secret(path)]
    if secrets:
        print("Refusing to commit possible secrets:", *secrets, sep="\n  ", file=sys.stderr)
        return 1
    if not staged:
        print("Nothing to commit.")
        return 0

    run(["git", "commit", "-m", message], root)

    upstream = subprocess.run(
        ["git", "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}"],
        cwd=root,
        capture_output=True,
        text=True,
    )
    if upstream.returncode == 0:
        run(["git", "push"], root)
    else:
        run(["git", "push", "-u", "origin", "HEAD"], root)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except subprocess.CalledProcessError as error:
        print(f"Stopped: command failed ({error.returncode})", file=sys.stderr)
        raise SystemExit(error.returncode) from None
