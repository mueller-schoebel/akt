#!/usr/bin/env bash
# Run `docker compose` for the production stack with the environment the deploy
# workflow uses. docker-compose.yml interpolates DATABASE_URL (POSTGRES_*) and the
# frontend build args (VITE_*) from the *shell* environment, so a bare
# `docker compose up` aborts on the missing POSTGRES_PASSWORD and
# VITE_API_BASE_URL (there are no defaults).
#
# Usage (on the host, any directory): compose_prod.sh <compose args>, e.g.
#   compose_prod.sh ps
#   compose_prod.sh stop backend frontend customer-pwa caddy
set -euo pipefail
APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$APP_DIR"

[ -f Backend/.env ] || { echo "❌ $APP_DIR/Backend/.env missing (written by the deploy)." >&2; exit 1; }
[ -f Frontend/.env ] || { echo "❌ $APP_DIR/Frontend/.env missing (written by the deploy)." >&2; exit 1; }
[ -f .env.prod ] || { echo "❌ $APP_DIR/.env.prod missing (written by the production deploy)." >&2; exit 1; }

# These files escape '$' as '$$' for compose's env_file parser: undo that here.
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
# Like the deploy workflow: every VITE_* build variable.
while IFS='=' read -r k v; do
  case "$k" in VITE_*) export "$k=${v//\$\$/\$}" ;; esac
done < Frontend/.env

: "${SITE_ADDRESS:?SITE_ADDRESS missing in .env.prod}"
export LEGACY_ADDRESS="${LEGACY_ADDRESS:-http://legacy.invalid}"
export DOCKER_NETWORK="${DOCKER_NETWORK:-proxy-tier}"
DOCKER_GID="$(getent group docker | cut -d: -f3)"
export DOCKER_GID

exec docker compose -f docker-compose.yml -f docker-compose.prod.yml "$@"
