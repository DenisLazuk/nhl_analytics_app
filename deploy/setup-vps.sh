#!/usr/bin/env bash
# Bootstrap Ubuntu 24.04 VPS for hockeynumbers.app (static web/ + waitlist).
# Run on the server as root:
#   sudo bash deploy/setup-vps.sh
set -euo pipefail

APP_DIR="${APP_DIR:-/opt/hockeynumbers}"
REPO_URL="${REPO_URL:-}"

if [[ "$(id -u)" -ne 0 ]]; then
  echo "Run as root: sudo bash deploy/setup-vps.sh" >&2
  exit 1
fi

export DEBIAN_FRONTEND=noninteractive
apt-get update -y
apt-get install -y nginx python3 git ufw

if [[ ! -f "$APP_DIR/scripts/waitlist_server.py" ]]; then
  if [[ -z "$REPO_URL" ]]; then
    echo "No app at $APP_DIR and REPO_URL is empty." >&2
    echo "Clone first, or: REPO_URL=https://github.com/YOU/REPO.git sudo -E bash deploy/setup-vps.sh" >&2
    exit 1
  fi
  git clone "$REPO_URL" "$APP_DIR"
fi

mkdir -p "$APP_DIR/data/waitlist"
chown -R www-data:www-data "$APP_DIR/data"
chmod 750 "$APP_DIR/data/waitlist"

install -m 644 "$APP_DIR/deploy/hockeynumbers-waitlist.service" /etc/systemd/system/hockeynumbers-waitlist.service
systemctl daemon-reload
systemctl enable --now hockeynumbers-waitlist.service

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

if [[ ! -f /swapfile ]]; then
  fallocate -l 2G /swapfile
  chmod 600 /swapfile
  mkswap /swapfile
  swapon /swapfile
  echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi

ufw allow OpenSSH
ufw allow 80/tcp
ufw allow 443/tcp
ufw --force enable

echo "Done. Next: Cloudflare A record + Origin cert + SSL Full (strict)."
echo "Waitlist CSV: $APP_DIR/data/waitlist/signups.csv"
