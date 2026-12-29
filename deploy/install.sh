#!/usr/bin/env bash
set -euo pipefail
[[ ${EUID} -eq 0 ]] || { echo "Run once as sudo on a fresh Ubuntu VM."; exit 1; }
HOST="${1:-}"
[[ "$HOST" =~ ^[A-Za-z0-9][A-Za-z0-9.-]*\.[A-Za-z0-9]+$ ]] || { echo "Usage: sudo bash deploy/install.sh music.example.com"; exit 1; }
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
APP=/opt/auto-music-factory
DATA=/var/lib/auto-music-factory
if [[ -e /etc/caddy/Caddyfile && ! -e /etc/systemd/system/amf-dashboard.service ]]; then
  echo "Existing Caddy installation detected. Use a fresh dedicated VM; existing service not changed."
  exit 1
fi
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y --no-install-recommends python3 python3-numpy python3-pil ffmpeg fonts-dejavu-core caddy ca-certificates
id -u musicfactory >/dev/null 2>&1 || useradd --system --home-dir "$DATA" --shell /usr/sbin/nologin musicfactory
install -d -m 755 "$APP"
install -d -o musicfactory -g musicfactory -m 700 "$DATA"
cp -a "$ROOT/musicfactory" "$APP/"
chown -R root:root "$APP"
chmod -R go-w "$APP"
cd "$APP"
if [[ ! -f "$DATA/admin.json" ]]; then
  sudo -u musicfactory env AMF_DATA="$DATA" python3 -m musicfactory.admin "$HOST"
else
  echo "Existing password and hostname retained; reset manually if needed."
fi
install -m 644 "$ROOT/deploy/amf-dashboard.service" /etc/systemd/system/
install -m 644 "$ROOT/deploy/amf-worker.service" /etc/systemd/system/
cat >/etc/caddy/Caddyfile <<EOF
$HOST {
    encode gzip
    reverse_proxy 127.0.0.1:8765
    header {
        Strict-Transport-Security "max-age=31536000"
        X-Content-Type-Options "nosniff"
        X-Frame-Options "DENY"
    }
}
EOF
caddy validate --config /etc/caddy/Caddyfile
systemctl daemon-reload
systemctl enable --now amf-dashboard amf-worker
systemctl restart amf-dashboard amf-worker
systemctl enable --now caddy
systemctl reload caddy
echo "Install complete. Open https://$HOST after DNS and HTTPS are ready."
echo "Production is paused by default on new installs."
