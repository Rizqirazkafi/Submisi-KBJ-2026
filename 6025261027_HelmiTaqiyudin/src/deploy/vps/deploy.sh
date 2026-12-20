#!/usr/bin/env bash
# Runs on the laptop (Git Bash is fine). Sets up one VPS from scratch in a few minutes:
#   bash deploy/vps/deploy.sh <server ip> <hostname> <sg|us>
#   bash deploy/vps/deploy.sh 203.0.113.10 vps-sg.example.com sg
# Needs: root SSH login with your key, and an A record for <hostname> pointing at the server
# with the Cloudflare proxy OFF (grey cloud), or the setup stops being a plain VPS.
set -euo pipefail

IP="${1:?usage: deploy.sh <server ip> <hostname> <sg|us>}"
HOST="${2:?usage: deploy.sh <server ip> <hostname> <sg|us>}"
REGION="${3:?usage: deploy.sh <server ip> <hostname> <sg|us>}"
cd "$(dirname "$0")/../.."

case "$REGION" in
  sg) ENV_FILE=.env.local ;;
  us) ENV_FILE=.env.us.local ;;
  *) echo "region must be sg or us"; exit 1 ;;
esac
[ -f "$ENV_FILE" ] || { echo "$ENV_FILE not found"; exit 1; }

echo "== DNS: $HOST should point at $IP"
# Asks Google's public DNS over HTTPS: a local resolver may still cache "no such name" from a
# lookup made before the record existed. Let's Encrypt checks from public resolvers too.
RESOLVED=$(curl -s "https://dns.google/resolve?name=$HOST&type=A" \
  | node -e "let s='';process.stdin.on('data',d=>s+=d).on('end',()=>{try{console.log((JSON.parse(s).Answer||[]).filter(a=>a.type===1).map(a=>a.data).join(' '))}catch{console.log('')}})")
if [ "$RESOLVED" != "$IP" ]; then
  echo "   $HOST resolves to '${RESOLVED:-nothing}'. Add an A record $HOST -> $IP (DNS only) and try again."
  exit 1
fi

# On Windows, use the system OpenSSH: it talks to the Windows ssh-agent, which holds the unlocked
# key. Git Bash's own ssh cannot reach that agent and would ask for the key's passphrase.
SSH_BIN=ssh
[ -x /c/Windows/System32/OpenSSH/ssh.exe ] && SSH_BIN=/c/Windows/System32/OpenSSH/ssh.exe
SSH="$SSH_BIN -o BatchMode=yes -o StrictHostKeyChecking=accept-new root@$IP"
GIT_SHA=$(git rev-parse --short HEAD)

echo "== upload the committed code ($GIT_SHA)"
git archive --format=tar HEAD | $SSH 'rm -rf /opt/edge-breakeven && mkdir -p /opt/edge-breakeven && tar -x -C /opt/edge-breakeven'

echo "== write deploy/vps/.env (the database URL is piped, never printed)"
URL=$(grep '^DATABASE_URL=' "$ENV_FILE" | cut -d= -f2- | sed -e 's/^["'"'"']//' -e 's/["'"'"']$//')
printf 'PLATFORM=O\nDB_REGION=%s\nDB_MODE=pool\nDATABASE_URL=%s\n' "$REGION" "$URL" \
  | $SSH 'umask 077 && cat > /opt/edge-breakeven/deploy/vps/.env'
unset URL

echo "== run setup on the server"
$SSH "bash /opt/edge-breakeven/deploy/vps/setup.sh $HOST $GIT_SHA"

echo "== check from this laptop"
curl -s -m 15 "https://$HOST/meta" && echo
