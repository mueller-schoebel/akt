#!/usr/bin/env bash
# Run `docker compose` for the production stack with the environment the deploy
# workflow uses. docker-compose.yml builds DATABASE_URL from the *shell*
# environment (POSTGRES_*), so a bare `docker compose up` aborts on the missing
# POSTGRES_PASSWORD (there is no default).
#
# Usage (on the host, any directory): compose_prod.sh <compose args>, e.g.
#   compose_prod.sh ps
#   compose_prod.sh stop backend frontend customer-pwa caddy
set -euo pipefail
APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$APP_DIR"

[ -f Backend/.env ] || { echo "❌ $APP_DIR/Backend/.env missing (written by the deploy)." >&2; exit 1; }
[ -f .env.prod ] || { echo "❌ $APP_DIR/.env.prod missing (written by the production deploy)." >&2; exit 1; }

# Both files escape '$' as '$$' for compose's env_file parser: undo that here.
load() {
  local k v
  while IFS='=' read -r k v; do
    case "$k" in "" | "#"*) continue ;; esac
    export "$k=${v//\$\$/\$}"
  done < "$1"
}
load .env.prod
while IFS='=' read -r k v; do
  case "$k" in POSTGRES_USER | POSTGRES_PASSWORD | POSTGRES_DB) export "$k=${v//\$\$/\$}" ;; esac
done < Backend/.env

: "${SITE_ADDRESS:?SITE_ADDRESS missing in .env.prod}"
export LEGACY_ADDRESS="${LEGACY_ADDRESS:-http://legacy.invalid}"
export DOCKER_NETWORK="${DOCKER_NETWORK:-proxy-tier}"
DOCKER_GID="$(getent group docker | cut -d: -f3)"
export DOCKER_GID

exec docker compose -f docker-compose.yml -f docker-compose.prod.yml "$@"
