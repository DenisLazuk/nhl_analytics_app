#!/usr/bin/env bash
# Make data/ writable by www-data (timer + waitlist). Safe to re-run.
# Root-owned nhl.db / api_cache from a manual `python pipeline_daily.py` as root
# cause: "attempt to write a readonly database" and Permission denied on cache JSON.
set -euo pipefail

if [[ "$(id -u)" -ne 0 ]]; then
  echo "Run as root: sudo bash deploy/fix-data-perms.sh" >&2
  exit 1
fi

APP_DIR="${APP_DIR:-/opt/hockeynumbers}"
DATA_DIR="$APP_DIR/data"
SCRIPTS_DIR="$APP_DIR/scripts"

# scp from Windows leaves scripts/ root-only → www-data cannot run pipeline_channel.py
if [[ -d "$SCRIPTS_DIR" ]]; then
  chown -R root:www-data "$SCRIPTS_DIR"
  find "$SCRIPTS_DIR" -type d -exec chmod 2750 {} +
  find "$SCRIPTS_DIR" -type f -exec chmod 640 {} +
fi

mkdir -p "$DATA_DIR/waitlist" "$DATA_DIR/backups" "$DATA_DIR/api_cache" "$DATA_DIR/lineups" "$DATA_DIR/mplconfig" "$DATA_DIR/channel" "$DATA_DIR/preds"
chown -R www-data:www-data "$DATA_DIR"
chmod 750 "$DATA_DIR/waitlist"
chmod u+rwX "$DATA_DIR" "$DATA_DIR/backups" "$DATA_DIR/api_cache"
if [[ -f "$DATA_DIR/nhl.db" ]]; then
  chmod 660 "$DATA_DIR/nhl.db"
fi
# SQLite journals next to the db, if present
chmod 660 "$DATA_DIR"/nhl.db-* 2>/dev/null || true
