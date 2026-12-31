#!/usr/bin/env bash
# Tests the server, builds it here and puts it on the VPS. Only the Arena restarts: Parresia, on the same machine,
# is not touched.
#   server/deploy.sh [host]     GCA_SSH_KEY picks the ssh key
set -euo pipefail
cd "$(dirname "$0")"
DOMAIN=arena.paulroussel.fr
HOST="deploy@${1:-$DOMAIN}"
DIR=/srv/ghost-core-arena
export RSYNC_RSH="ssh ${GCA_SSH_KEY:+-i $GCA_SSH_KEY}"

./gradle.sh test installDist --console=plain -q
$RSYNC_RSH "$HOST" "mkdir -p $DIR/app $DIR/data && chmod 700 $DIR/data"
rsync -a --delete build/install/arena-server/ "$HOST:$DIR/app/"
rsync -a deploy/compose.yaml deploy/arena.caddy "$HOST:$DIR/"

$RSYNC_RSH "$HOST" bash -s "$DIR" "$DOMAIN" <<'REMOTE'
set -euo pipefail
cd "$1"
docker compose up -d --force-recreate --wait
docker compose logs --tail 3

site=/srv/caddy-sites/arena.caddy
cmp -s arena.caddy "$site" && exit 0
# Without the DNS record, Caddy would ask for a certificate again and again.
if ! getent ahostsv4 "$2" >/dev/null; then
    echo "NOT PUBLIC YET: $2 has no DNS record. Add it, then run this again." >&2
    exit 1
fi
caddy() { docker exec parresia-caddy-1 caddy "$1" --config /etc/caddy/Caddyfile; }
old="$(mktemp)"
cp "$site" "$old" 2>/dev/null || rm "$old"
cp arena.caddy "$site"
# A broken file here would stop Parresia's site at Caddy's next restart.
if ! caddy validate >/dev/null 2>/tmp/caddy-check || ! caddy reload 2>/tmp/caddy-check; then
    cat /tmp/caddy-check >&2
    if [[ -f "$old" ]]; then mv "$old" "$site"; else rm "$site"; fi
    echo "Caddy refused the new site file; the old one is back" >&2
    exit 1
fi
rm -f "$old"
REMOTE

for _ in $(seq 20); do
    if [[ "$(curl -fsS --tls-max 1.2 --max-time 5 "https://$DOMAIN/health" 2>/dev/null)" == ok ]]; then
        echo "OK https://$DOMAIN"
        exit 0
    fi
    sleep 3
done
echo "https://$DOMAIN/health does not answer" >&2
exit 1
