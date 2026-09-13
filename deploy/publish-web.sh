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

echo "==> nginx favicon MIME"
scp "${APP_DIR}/deploy/nginx-hockeynumbers.app.conf" "${HOST}:${REMOTE}/deploy/"
ssh "${HOST}" "sed -i 's/\r$//' ${REMOTE}/deploy/nginx-hockeynumbers.app.conf; install -m 644 ${REMOTE}/deploy/nginx-hockeynumbers.app.conf /etc/nginx/sites-available/hockeynumbers.app; nginx -t && systemctl reload nginx"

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

echo "==> verify sitemap lastmod and favicon"
curl -fsS "https://hockeynumbers.app/sitemap.xml" | grep -q '2026-09-11'
curl -fsS -o /dev/null -w "favicon.png %{http_code}\n" "https://hockeynumbers.app/favicon.png"
curl -fsS -o /dev/null -w "favicon.ico %{http_code}\n" "https://hockeynumbers.app/favicon.ico"

echo "==> IndexNow ping"
python "${APP_DIR}/scripts/indexnow_ping.py"

echo "Done."
