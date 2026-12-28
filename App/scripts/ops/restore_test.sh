#!/usr/bin/env bash
# Runs on the HOME SERVER: proves the newest encrypted backup is restorable by
# restoring it into a throwaway Postgres 16 container and sanity-checking it.
# Required env: AGE_IDENTITY (path to the age private key).
# Optional env: BACKUP_DEST (default /srv/backups/tombola), HC_PING_URL.
set -euo pipefail
: "${AGE_IDENTITY:?AGE_IDENTITY is required}"
DEST="${BACKUP_DEST:-/srv/backups/tombola}"
name="restore-test-$$"
# -v: the image declares an anonymous data volume that would otherwise keep a decrypted copy of production data
cleanup() { docker rm -fv "$name" >/dev/null 2>&1 || true; }
on_fail() { [ -z "${HC_PING_URL:-}" ] || curl -fsS -m 10 "${HC_PING_URL%/}/fail" >/dev/null 2>&1 || true; }
trap cleanup EXIT
trap on_fail ERR

dump="$(find "$DEST/daily" -name 'tombola_*.sql.gz.age' -type f | sort | tail -1)"
[ -n "$dump" ] || { echo "❌ No encrypted dump found in $DEST/daily." >&2; false; }
dump_name="$(basename "$dump")"
globals="$(dirname "$dump")/${dump_name/tombola_/globals_}"
[ -e "$globals" ] || { echo "❌ Matching globals file missing: $globals" >&2; false; }

# Random per run and passed by name only, so it never shows up in the process list.
POSTGRES_PASSWORD="$(head -c 24 /dev/urandom | od -An -tx1 | tr -d ' \n')"
export POSTGRES_PASSWORD
docker run -d --name "$name" -e POSTGRES_USER=tombola -e POSTGRES_PASSWORD -e POSTGRES_DB=tombola \
  postgres:16-alpine >/dev/null
# The image first runs a temporary socket-only server; TCP on 127.0.0.1 exists only on the final one.
ready=0
for _ in $(seq 1 90); do
  if docker exec "$name" pg_isready -h 127.0.0.1 -U tombola >/dev/null 2>&1; then ready=1; break; fi
  [ "$(docker inspect -f '{{.State.Running}}' "$name" 2>/dev/null)" = true ] || break
  sleep 1
done
[ "$ready" = 1 ] || { echo "❌ Throwaway Postgres did not become ready." >&2; false; }

# Roles first (the bootstrap role already exists: tolerate that error), then the database.
age -d -i "$AGE_IDENTITY" "$globals" | gunzip | docker exec -i "$name" psql -U tombola -d postgres -q >/dev/null 2>&1 || true
age -d -i "$AGE_IDENTITY" "$dump" | gunzip | docker exec -i "$name" psql -U tombola -d tombola -q -v ON_ERROR_STOP=1 >/dev/null

uploads="$(dirname "$dump")/${dump_name/tombola_/backend_data_}"
uploads="${uploads%.sql.gz.age}.tar.gz.age"
age -d -i "$AGE_IDENTITY" "$uploads" | tar -tzf - >/dev/null || { echo "❌ backend_data archive unreadable." >&2; false; }

tables="$(docker exec "$name" psql -U tombola -d tombola -tAc \
  "select count(*) from pg_tables where schemaname not in ('pg_catalog','information_schema')")"
[ "$tables" -ge 10 ] || { echo "❌ Restore test: only $tables tables restored." >&2; false; }
revs="$(docker exec "$name" psql -U tombola -d tombola -tAc 'select count(*) from alembic_version')"
[ "$revs" -ge 1 ] || { echo "❌ Restore test: alembic_version is empty." >&2; false; }

[ -z "${HC_PING_URL:-}" ] || curl -fsS -m 10 "$HC_PING_URL" >/dev/null
echo "✅ Restore test passed for $(basename "$dump")."
