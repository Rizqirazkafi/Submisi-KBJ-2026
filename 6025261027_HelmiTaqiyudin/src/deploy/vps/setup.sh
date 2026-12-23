#!/usr/bin/env bash
# Runs ON the VPS as root, from /opt/edge-breakeven. deploy.sh (on the laptop) uploads the repo,
# writes deploy/vps/.env and then calls:  bash deploy/vps/setup.sh <hostname> <git sha>
# Safe to run again: each step skips what is already done.
set -euo pipefail

HOSTNAME_FQDN="${1:?usage: setup.sh <hostname> <git sha>}"
GIT_SHA="${2:-unknown}"
cd "$(dirname "$0")/../.."

echo "== packages"
export DEBIAN_FRONTEND=noninteractive
if ! command -v docker >/dev/null || ! docker compose version >/dev/null 2>&1 || ! command -v certbot >/dev/null; then
  apt-get update -q
  apt-get install -y -q docker.io docker-compose-v2 certbot ufw
fi
systemctl enable --now docker >/dev/null

echo "== swap"
# The Next.js build needs more than the 1-2 GB of RAM a small VPS has.
if ! swapon --show | grep -q /swapfile; then
  fallocate -l 2G /swapfile
  chmod 600 /swapfile
  mkswap /swapfile >/dev/null
  swapon /swapfile
  grep -q /swapfile /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi

echo "== firewall"
ufw allow 22/tcp >/dev/null
ufw allow 80/tcp >/dev/null
ufw allow 443/tcp >/dev/null
ufw --force enable >/dev/null

echo "== certificate for $HOSTNAME_FQDN"
# Port 80 is free here: nginx in compose only listens on 443.
if [ ! -f "/etc/letsencrypt/live/$HOSTNAME_FQDN/fullchain.pem" ]; then
  docker compose -f deploy/vps/docker-compose.yml stop nginx >/dev/null 2>&1 || true
  certbot certonly --standalone --non-interactive --agree-tos --register-unsafely-without-email -d "$HOSTNAME_FQDN"
fi

echo "== nginx config"
sed "s/__VPS_HOSTNAME__/$HOSTNAME_FQDN/g" deploy/vps/nginx.conf > deploy/vps/nginx.generated.conf

echo "== build and start (the first build takes a few minutes)"
GIT_SHA="$GIT_SHA" docker compose -f deploy/vps/docker-compose.yml up -d --build

echo "== round trip from this server to the database (TCP connect to port 5432)"
DB_HOST=$(grep '^DATABASE_URL=' deploy/vps/.env | sed -E 's#^DATABASE_URL=["'"'"']?[a-z]+://[^@]+@([^/:?"'"'"']+).*#\1#')
# Resolved once, timed in one process: a shell loop would add DNS and process start to each sample.
python3 - "$DB_HOST" <<'PY'
import socket, sys, time
ip = socket.gethostbyname(sys.argv[1])
times = []
for _ in range(8):
    s = socket.socket()
    t = time.perf_counter()
    s.connect((ip, 5432))
    times.append(round((time.perf_counter() - t) * 1000, 1))
    s.close()
print("  ms:", times)
PY

echo "== local check"
sleep 3
curl -s -m 10 --resolve "$HOSTNAME_FQDN:443:127.0.0.1" "https://$HOSTNAME_FQDN/meta" && echo
