#!/usr/bin/env bash
# Bootstrap Ubuntu 24.04 VPS: static web/ + waitlist + daily ETL (INF-1).
# Run on the server as root:
#   sudo bash deploy/setup-vps.sh
# Typical deploy is scp of web/, scripts/, deploy/ — see deploy/README.md.
set -euo pipefail

APP_DIR="${APP_DIR:-/opt/hockeynumbers}"
REPO_URL="${REPO_URL:-}"

if [[ "$(id -u)" -ne 0 ]]; then
  echo "Run as root: sudo bash deploy/setup-vps.sh" >&2
  exit 1
fi

export DEBIAN_FRONTEND=noninteractive
apt-get update -y
apt-get install -y nginx python3 python3-venv python3-pip git ufw

if [[ ! -f "$APP_DIR/scripts/waitlist_server.py" ]]; then
  if [[ -z "$REPO_URL" ]]; then
    echo "No app at $APP_DIR and REPO_URL is empty." >&2
    echo "SCP web/ scripts/ deploy/ first, or: REPO_URL=… sudo -E bash deploy/setup-vps.sh" >&2
    exit 1
  fi
  git clone "$REPO_URL" "$APP_DIR"
fi

bash "$APP_DIR/deploy/fix-data-perms.sh"
if [[ -f "$APP_DIR/deploy/receive-moneypuck.sh" ]]; then
  chmod 755 "$APP_DIR/deploy/receive-moneypuck.sh"
fi

if [[ ! -x "$APP_DIR/.venv/bin/python" ]]; then
  python3 -m venv "$APP_DIR/.venv"
fi
"$APP_DIR/.venv/bin/pip" install -q --upgrade pip
"$APP_DIR/.venv/bin/pip" install -q 'requests>=2.32' 'pandas>=2.2'

if [[ ! -f "$APP_DIR/.env" ]]; then
  if [[ -f "$APP_DIR/.env.example" ]]; then
    cp "$APP_DIR/.env.example" "$APP_DIR/.env"
  else
    touch "$APP_DIR/.env"
  fi
fi
chown root:www-data "$APP_DIR/.env"
chmod 640 "$APP_DIR/.env"

install -m 644 "$APP_DIR/deploy/hockeynumbers-waitlist.service" /etc/systemd/system/hockeynumbers-waitlist.service
install -m 644 "$APP_DIR/deploy/hockeynumbers-pipeline.service" /etc/systemd/system/hockeynumbers-pipeline.service
install -m 644 "$APP_DIR/deploy/hockeynumbers-pipeline.timer" /etc/systemd/system/hockeynumbers-pipeline.timer
install -m 644 "$APP_DIR/deploy/hockeynumbers-channel-morning.service" /etc/systemd/system/hockeynumbers-channel-morning.service
install -m 644 "$APP_DIR/deploy/hockeynumbers-channel-morning.timer" /etc/systemd/system/hockeynumbers-channel-morning.timer
install -m 644 "$APP_DIR/deploy/hockeynumbers-channel-evening.service" /etc/systemd/system/hockeynumbers-channel-evening.service
install -m 644 "$APP_DIR/deploy/hockeynumbers-channel-evening.timer" /etc/systemd/system/hockeynumbers-channel-evening.timer
install -m 644 "$APP_DIR/deploy/hockeynumbers-lineups.service" /etc/systemd/system/hockeynumbers-lineups.service
install -m 644 "$APP_DIR/deploy/hockeynumbers-lineups.timer" /etc/systemd/system/hockeynumbers-lineups.timer
systemctl daemon-reload
systemctl enable --now hockeynumbers-waitlist.service
systemctl enable --now hockeynumbers-pipeline.timer
echo "BOT-3 channel timers installed but not started. After dry-run:"
echo "  systemctl disable --now hockeynumbers-channel-morning.timer"
echo "  systemctl enable --now hockeynumbers-channel-evening.timer"
echo "  systemctl enable --now hockeynumbers-lineups.timer"

install -m 644 "$APP_DIR/deploy/nginx-hockeynumbers.app.conf" /etc/nginx/sites-available/hockeynumbers.app
ln -sfn /etc/nginx/sites-available/hockeynumbers.app /etc/nginx/sites-enabled/hockeynumbers.app
rm -f /etc/nginx/sites-enabled/default

if [[ ! -f /etc/ssl/cloudflare/hockeynumbers.app.pem ]]; then
  echo "Put Cloudflare Origin cert at:" >&2
  echo "  /etc/ssl/cloudflare/hockeynumbers.app.pem" >&2
  echo "  /etc/ssl/cloudflare/hockeynumbers.app.key" >&2
  echo "Until then nginx 443 will fail nginx -t." >&2
fi

if nginx -t; then
  systemctl reload nginx
else
  echo "nginx -t failed (usually missing Origin cert). HTTP/HTTPS not live yet." >&2
fi

ufw allow OpenSSH
ufw allow 80/tcp
ufw allow 443/tcp
ufw --force enable

echo "Done. Fill $APP_DIR/.env (TELEGRAM_BOT_TOKEN, TELEGRAM_ALERT_CHAT_ID)."
echo "Waitlist CSV: $APP_DIR/data/waitlist/signups.csv"
echo "ETL timer: systemctl status hockeynumbers-pipeline.timer"
echo "Swap: do not recreate /swapfile if /swap.img already exists."
