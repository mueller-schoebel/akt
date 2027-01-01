#!/usr/bin/env bash
# Restore a production Postgres backup produced by backup_db.sh (AT-202).
#
# Usage: ./restore_db.sh /var/backups/adventskalender-tombola/tombola_20260902_120000.sql.gz
#
# Encrypted dumps (*.sql.gz.age, AT-209) need the PRIVATE age key, never stored on the prod host:
#   AGE_IDENTITY=/path/to/age.key ./restore_db.sh /path/to/tombola_<ts>.sql.gz.age
#
# DESTRUCTIVE: drops and recreates the target database before restoring.
# Reads Postgres credentials from Backend/.env, same as backup_db.sh (POSTGRES_PASSWORD is required).
set -euo pipefail

if [ $# -ne 1 ]; then
  echo "Usage: [AGE_IDENTITY=<key>] $0 <path-to-backup.sql.gz[.age]>" >&2
  exit 1
fi

dump_file="$1"
if [ ! -f "$dump_file" ]; then
  echo "❌ Backup file not found: $dump_file" >&2
  exit 1
fi

# Decompressed SQL on stdout; decrypts first for *.age (fail closed without the key).
dump_stream() {
  case "$dump_file" in
    *.age) age -d -i "$AGE_IDENTITY" "$dump_file" | gunzip -c ;;
    *) gunzip -c "$dump_file" ;;
  esac
}
case "$dump_file" in
  *.age)
    if ! command -v age >/dev/null 2>&1; then
      echo "❌ Encrypted backup but 'age' is not installed." >&2
      exit 1
    fi
    if [ -z "${AGE_IDENTITY:-}" ] || [ ! -f "$AGE_IDENTITY" ]; then
      echo "❌ Encrypted backup: set AGE_IDENTITY to the path of the age private key." >&2
      exit 1
    fi
    ;;
esac

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="$APP_DIR/Backend/.env"

if [ -f "$ENV_FILE" ]; then
  # See backup_db.sh's identical block for why this isn't `source`d.
  while IFS='=' read -r key value; do
    case "$key" in '' | '#'*) continue ;; esac
    value="${value//\$\$/\$}"
    export "$key=$value"
  done < "$ENV_FILE"
fi

POSTGRES_USER="${POSTGRES_USER:-tombola}"
POSTGRES_PASSWORD="${POSTGRES_PASSWORD:?POSTGRES_PASSWORD must be set (App/Backend/.env or environment)}"
POSTGRES_DB="${POSTGRES_DB:-tombola}"
CONTAINER_NAME="${DB_CONTAINER_NAME:-advent-db}"

if ! docker ps --format '{{.Names}}' | grep -qx "$CONTAINER_NAME"; then
  echo "❌ Container '$CONTAINER_NAME' is not running — aborting restore." >&2
  exit 1
fi

echo "⚠️  This will DROP and recreate database '$POSTGRES_DB' in container '$CONTAINER_NAME'."
echo "⚠️  Recommended: stop the backend first (docker compose stop backend) — this script"
echo "   terminates its existing connections before dropping, but a live backend can"
echo "   reconnect and race the drop if left running."
echo "⚠️  Retention: a restored database brings back old retention periods and people who were already"
echo "   anonymized, and the daily run can start minutes after the backend. Set RETENTION_EXECUTE=false"
echo "   and recreate the backend container BEFORE restoring; turn it on again only after a new dry run."
echo "   Uploads (donor logos) are not in this dump: restore backend_data_<timestamp> of the same set."
echo "   Steps: Docs/documentation/ops/security/scheduled-retention.md, section 'Restore a backup'."
read -r -p "Type the database name to confirm: " confirm
if [ "$confirm" != "$POSTGRES_DB" ]; then
  echo "❌ Confirmation did not match '$POSTGRES_DB' — aborting." >&2
  exit 1
fi

echo "🔍 Verifying archive integrity..."
# pipefail: a wrong key or a corrupt archive fails here, before the database is dropped.
dump_stream > /dev/null

echo "🔍 Terminating other connections to '$POSTGRES_DB' (the backend keeps a persistent pool open, which would otherwise make DROP DATABASE fail)..."
docker exec -e PGPASSWORD="$POSTGRES_PASSWORD" "$CONTAINER_NAME" \
  psql -U "$POSTGRES_USER" -d postgres -c \
  "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = '$POSTGRES_DB' AND pid <> pg_backend_pid();"

echo "🔍 Dropping and recreating '$POSTGRES_DB'..."
docker exec -e PGPASSWORD="$POSTGRES_PASSWORD" "$CONTAINER_NAME" \
  psql -U "$POSTGRES_USER" -d postgres -c "DROP DATABASE IF EXISTS \"$POSTGRES_DB\";"
docker exec -e PGPASSWORD="$POSTGRES_PASSWORD" "$CONTAINER_NAME" \
  psql -U "$POSTGRES_USER" -d postgres -c "CREATE DATABASE \"$POSTGRES_DB\" OWNER \"$POSTGRES_USER\";"

echo "🔍 Restoring from $dump_file..."
dump_stream | docker exec -i -e PGPASSWORD="$POSTGRES_PASSWORD" "$CONTAINER_NAME" \
  psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"

echo "✅ Restore complete. Run 'flask db current' in the backend container to verify migration state."
