#!/usr/bin/env bash
# Publish web/ to VPS + IndexNow ping. Git Bash, любая текущая папка:
#   bash "/c/Users/denis/Software/NHL Analytics App/deploy/publish-web.sh"
set -euo pipefail

APP_DIR="${HOCKEYNUMBERS_APP_DIR:-/c/Users/denis/Software/NHL Analytics App}"
HOST="${HOCKEYNUMBERS_HOST:-root@104.238.27.218}"
REMOTE="${HOCKEYNUMBERS_REMOTE:-/opt/hockeynumbers}"
KEY_URL="https://hockeynumbers.app/a7f3e9c2b84d6015.txt"

echo "==> scp web/ -> ${HOST}:${REMOTE}/"
scp -r "${APP_DIR}/web" "${HOST}:${REMOTE}/"

echo "==> scp scripts/indexnow_ping.py"
scp "${APP_DIR}/scripts/indexnow_ping.py" "${HOST}:${REMOTE}/scripts/"

echo "==> verify key file on prod (retry up to 30s)"
for i in 1 2 3 4 5 6; do
  if body="$(curl -fsS "$KEY_URL")" && grep -q 'a7f3e9c2b84d6015' <<<"$body"; then
    break
  fi
  if [[ "$i" -eq 6 ]]; then
    echo "Key file not reachable at $KEY_URL" >&2
    exit 1
  fi
  sleep 5
done

echo "==> verify sitemap lastmod"
curl -fsS "https://hockeynumbers.app/sitemap.xml" | grep -q '2026-09-03'

echo "==> IndexNow ping"
python "${APP_DIR}/scripts/indexnow_ping.py"

echo "Done."
