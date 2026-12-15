#!/usr/bin/env bash
# Git Bash: upload scripts/ and restore www-data-readable permissions on VPS.
set -euo pipefail

APP_DIR="$(cd "$(dirname "$0")/.." && pwd)"
HOST="${DEPLOY_HOST:-root@104.238.27.218}"
REMOTE="${DEPLOY_REMOTE:-/opt/hockeynumbers}"

echo "==> scp scripts/ -> ${HOST}:${REMOTE}/"
scp -r "${APP_DIR}/scripts" "${HOST}:${REMOTE}/"
scp "${APP_DIR}/deploy/fix-data-perms.sh" "${HOST}:${REMOTE}/deploy/"
scp "${APP_DIR}/deploy/hockeynumbers-channel-evening.service" "${HOST}:${REMOTE}/deploy/"
scp "${APP_DIR}/deploy/hockeynumbers-channel-morning.service" "${HOST}:${REMOTE}/deploy/"

echo "==> fix-data-perms + reinstall channel units"
ssh "${HOST}" "sed -i 's/\r$//' ${REMOTE}/deploy/*.sh
bash ${REMOTE}/deploy/fix-data-perms.sh
for f in hockeynumbers-channel-evening.service hockeynumbers-channel-morning.service; do
  install -m 644 ${REMOTE}/deploy/\$f /etc/systemd/system/\$f
done
systemctl daemon-reload
sudo -u www-data test -r ${REMOTE}/scripts/pipeline_channel.py && echo OK: www-data can read pipeline_channel.py"