#!/usr/bin/env bash
# Runs on the HOME SERVER (AT-261): mirrors the newest ENCRYPTED production backup into the test
# environment, anonymized. Flow (PII inventory D15/D16, docs: the private operations documentation):
#   1. lock, preflight (test DB carries the marker 'tombola-test-environment', containers belong
#      to the test compose project)
#   2. start a throwaway STAGING Postgres (data dir on tmpfs), stream age -d | gunzip into it
#      (no decrypted file ever touches the disk), mark it 'anonymize-staging'
#   3. flask anonymize-db --yes --report (inside the test backend container, key from env)
#   4. verify staging (marker state=done, tables, alembic_version)
#   5. copy the anonymized staging DB into <testdb>__mirror_new on the test server, mark it
#   6. swap: stop backend, rename <testdb> -> <testdb>__mirror_prev and new -> <testdb> in ONE
#      transaction, start backend, flask db upgrade, flask create-test-accounts
#      any failure here renames back (rollback); prev is dropped only after full success
#   7. always (trap): remove staging container (+volumes), temp files, the new DB if not swapped
# Fails closed: before step 6 the test DB is never touched. Output: metrics only.
#
# Required env: AGE_IDENTITY, TEST_SUPER_ADMIN_*/TEST_ORG_ADMIN_* (see create-test-accounts).
# Optional env: BACKUP_DEST (/srv/backups/tombola), ANONYMIZE_PSEUDONYM_KEY (per_run default),
#   TEST_DB_CONTAINER (advent-db), TEST_BACKEND_CONTAINER (advent-backend),
#   TEST_COMPOSE_PROJECT (tombola-test), TEST_DB_NAME (container's POSTGRES_DB),
#   MIRROR_NETWORK (network of the backend container, auto), MIRROR_LOCK (/run/lock/tombola-mirror.lock),
#   MIRROR_REPORT_DIR (/var/lib/tombola-mirror), MIRROR_STAGING_IMAGE (postgres:16-alpine),
#   MIRROR_STAGING_TMPFS_SIZE (4g; empty = no tmpfs), MIRROR_READY_TIMEOUT (90), HC_PING_URL.
# Usage: mirror_test_env.sh [--dry-run]
# Exit codes: 0 ok, 1 failure, 3 k-anonymity violated (no swap), 75 another run holds the lock.
set -euo pipefail

DRY_RUN=0
case "${1:-}" in
  --dry-run) DRY_RUN=1 ;;
  "") ;;
  *) echo "Usage: $0 [--dry-run]" >&2; exit 2 ;;
esac

DEST="${BACKUP_DEST:-/srv/backups/tombola}"
TEST_DB="${TEST_DB_CONTAINER:-advent-db}"
BACKEND="${TEST_BACKEND_CONTAINER:-advent-backend}"
PROJECT="${TEST_COMPOSE_PROJECT:-tombola-test}"
LOCK="${MIRROR_LOCK:-/run/lock/tombola-mirror.lock}"
REPORT_DIR="${MIRROR_REPORT_DIR:-/var/lib/tombola-mirror}"
IMAGE="${MIRROR_STAGING_IMAGE:-postgres:16-alpine}"
TMPFS_SIZE="${MIRROR_STAGING_TMPFS_SIZE-4g}"
READY_TIMEOUT="${MIRROR_READY_TIMEOUT:-90}"
TEST_MARKER="tombola-test-environment"
STAGING_MARKER="anonymize-staging"
STAGING="tombola-mirror-staging-$$"
STAGING_DB="staging_copy"

log() { echo "[mirror] $*"; }
die() { echo "❌ [mirror] $*" >&2; exit "${2:-1}"; }

STEP="init"
TMP=""
NEW_DB=""
PREV_DB=""
SWAPPED=0
BACKEND_STOPPED=0
started="$(date +%s)"

# psql against the test environment's server, as its superuser (from the container env).
test_psql() { docker exec -i "$TEST_DB" sh -c 'exec psql -U "$POSTGRES_USER" -v ON_ERROR_STOP=1 -qtA "$@"' psql "$@"; }
staging_psql() { docker exec -i "$STAGING" psql -U tombola -v ON_ERROR_STOP=1 -qtA "$@"; }
db_comment() { test_psql -d postgres -c "select coalesce(shobj_description(oid,'pg_database'),'') from pg_database where datname='$1'"; }
db_exists() { [ "$(test_psql -d postgres -c "select count(*) from pg_database where datname='$1'")" = 1 ]; }

rollback_swap() {
  log "rollback: restoring the previous test database"
  docker stop "$BACKEND" >/dev/null 2>&1 || true
  test_psql -d postgres -c "select pg_terminate_backend(pid) from pg_stat_activity where datname in ('$TEST_DB_NAME','$PREV_DB') and pid<>pg_backend_pid()" >/dev/null || true
  if test_psql -d postgres -c "begin; alter database \"$TEST_DB_NAME\" rename to \"$NEW_DB\"; alter database \"$PREV_DB\" rename to \"$TEST_DB_NAME\"; commit;" >/dev/null; then
    SWAPPED=0
    log "rollback: previous test database is active again"
  else
    echo "❌ [mirror] ROLLBACK FAILED: check databases '$TEST_DB_NAME' / '$PREV_DB' on $TEST_DB by hand (runbook)." >&2
  fi
  docker start "$BACKEND" >/dev/null 2>&1 || true
  BACKEND_STOPPED=0
}

on_exit() {
  local rc=$?
  set +e
  if [ "$rc" -ne 0 ] && [ "$DRY_RUN" = 0 ]; then
    echo "❌ [mirror] failed in step '$STEP' (exit $rc); the test environment keeps its previous database." >&2
    [ "$SWAPPED" != 1 ] || rollback_swap
  fi
  [ "$BACKEND_STOPPED" = 0 ] || docker start "$BACKEND" >/dev/null 2>&1
  # -v: the image declares an anonymous volume that would otherwise keep data
  docker rm -fv "$STAGING" >/dev/null 2>&1
  if [ -n "$NEW_DB" ] && [ "$SWAPPED" = 0 ]; then
    test_psql -d postgres -c "drop database if exists \"$NEW_DB\" with (force)" >/dev/null 2>&1
  fi
  docker exec "$BACKEND" rm -f "/tmp/$STAGING-report.json" >/dev/null 2>&1
  [ -z "$TMP" ] || rm -rf "$TMP"
  if [ "$rc" -ne 0 ] && [ "$DRY_RUN" = 0 ] && [ -n "${HC_PING_URL:-}" ]; then
    curl -fsS -m 10 "${HC_PING_URL%/}/fail" >/dev/null 2>&1
  fi
  exit "$rc"
}

# ---- lock -------------------------------------------------------------------------------------
mkdir -p "$(dirname "$LOCK")"
exec 9>"$LOCK"
flock -n 9 || die "another mirror run holds $LOCK" 75
trap on_exit EXIT

# ---- preflight (read-only) --------------------------------------------------------------------
STEP="preflight"
[ "$DRY_RUN" = 1 ] || : "${AGE_IDENTITY:?AGE_IDENTITY is required}"
for v in TEST_SUPER_ADMIN_USERNAME TEST_SUPER_ADMIN_EMAIL TEST_SUPER_ADMIN_PASSWORD \
  TEST_ORG_ADMIN_USERNAME TEST_ORG_ADMIN_EMAIL TEST_ORG_ADMIN_PASSWORD; do
  [ -n "${!v:-}" ] || [ "$DRY_RUN" = 1 ] || die "$v is required"
done
dump="$(find "$DEST/daily" -name 'tombola_*.sql.gz.age' -type f 2>/dev/null | sort | tail -1)"
[ -n "$dump" ] || die "no encrypted dump found in $DEST/daily"
dump_name="$(basename "$dump")"
globals="$(dirname "$dump")/${dump_name/tombola_/globals_}"
[ -e "$globals" ] || die "matching globals file missing: $globals"

for c in "$TEST_DB" "$BACKEND"; do
  owner="$(docker inspect -f '{{ index .Config.Labels "com.docker.compose.project" }}' "$c" 2>/dev/null)" ||
    die "container '$c' not found"
  [ "$owner" = "$PROJECT" ] || die "container '$c' belongs to compose project '$owner', not '$PROJECT'"
done
TEST_DB_NAME="${TEST_DB_NAME:-$(docker exec "$TEST_DB" printenv POSTGRES_DB)}"
case "$TEST_DB_NAME" in "" | *[!a-zA-Z0-9_]*) die "invalid test database name '$TEST_DB_NAME'" ;; esac
NET="${MIRROR_NETWORK:-$(docker inspect -f '{{range $k, $v := .NetworkSettings.Networks}}{{$k}} {{end}}' "$BACKEND" | awk '{print $1}')}"
[ -n "$NET" ] || die "cannot determine the backend container's network"
# The marker must already be on the CURRENT test DB: proves this server is the test environment.
[ "$(db_comment "$TEST_DB_NAME")" = "$TEST_MARKER" ] ||
  die "database '$TEST_DB_NAME' on $TEST_DB is not marked '$TEST_MARKER' (refusing; see runbook)"
new_name="${TEST_DB_NAME}__mirror_new"
PREV_DB="${TEST_DB_NAME}__mirror_prev"
for d in "$new_name" "$PREV_DB"; do
  ! db_exists "$d" || die "leftover database '$d' exists from an earlier run (runbook: recovery)"
done

log "source: $dump_name; target: $TEST_DB/$TEST_DB_NAME (project $PROJECT); network: $NET"
if [ "$DRY_RUN" = 1 ]; then
  log "dry run: preflight passed, nothing changed"
  exit 0
fi

# ---- staging ----------------------------------------------------------------------------------
STEP="staging"
TMP="$(mktemp -d)"
chmod 700 "$TMP"
export POSTGRES_PASSWORD
POSTGRES_PASSWORD="$(head -c 24 /dev/urandom | od -An -tx1 | tr -d ' \n')"
tmpfs_args=()
[ -z "$TMPFS_SIZE" ] || tmpfs_args=(--tmpfs "/var/lib/postgresql/data:rw,size=$TMPFS_SIZE")
docker run -d --name "$STAGING" --network "$NET" "${tmpfs_args[@]}" \
  -e POSTGRES_USER=tombola -e POSTGRES_PASSWORD -e POSTGRES_DB="$STAGING_DB" \
  "$IMAGE" >/dev/null
ready=0
for _ in $(seq 1 "$READY_TIMEOUT"); do
  if docker exec "$STAGING" pg_isready -h 127.0.0.1 -U tombola >/dev/null 2>&1; then ready=1; break; fi
  [ "$(docker inspect -f '{{.State.Running}}' "$STAGING" 2>/dev/null)" = true ] || break
  sleep 1
done
[ "$ready" = 1 ] || die "staging Postgres did not become ready"

STEP="decrypt-restore"
# Roles first (the bootstrap role exists already: tolerate that error), then the database.
age -d -i "$AGE_IDENTITY" "$globals" | gunzip | docker exec -i "$STAGING" psql -U tombola -d postgres -q >/dev/null 2>&1 || true
age -d -i "$AGE_IDENTITY" "$dump" | gunzip | docker exec -i "$STAGING" psql -U tombola -d "$STAGING_DB" -q -v ON_ERROR_STOP=1 >/dev/null
staging_psql -d postgres -c "comment on database $STAGING_DB is '$STAGING_MARKER'" >/dev/null

# ---- anonymize --------------------------------------------------------------------------------
STEP="anonymize"
export ANONYMIZE_TARGET_URL="postgresql://tombola:$POSTGRES_PASSWORD@$STAGING:5432/$STAGING_DB"
env_args=(-e ANONYMIZE_TARGET_URL)
[ -z "${ANONYMIZE_PSEUDONYM_KEY:-}" ] || env_args+=(-e ANONYMIZE_PSEUDONYM_KEY)
report_in="/tmp/$STAGING-report.json"
if ! docker exec "${env_args[@]}" "$BACKEND" flask anonymize-db --yes --report "$report_in" >"$TMP/anon.log" 2>&1; then
  if grep -q 'anonymize.k_anonymity_violated' "$TMP/anon.log"; then
    echo "❌ [mirror] k-anonymity violated (an organization has fewer than 5 customers or groups too small)." >&2
    echo "   OPEN DECISION (runbook): such organizations block the mirror; nothing was swapped." >&2
    grep -o '\[anonymize\.[a-z_]*\]' "$TMP/anon.log" | sort -u >&2 || true
    exit 3
  fi
  # Error codes only: the CLI never prints data values, but keep the log terse anyway.
  grep -o '\[anonymize\.[a-z_]*\]' "$TMP/anon.log" | sort -u >&2 || true
  die "flask anonymize-db failed"
fi
unset ANONYMIZE_TARGET_URL POSTGRES_PASSWORD
mkdir -p "$REPORT_DIR"
report="$REPORT_DIR/report-$(date -u +%Y%m%dT%H%M%SZ).json"
docker exec "$BACKEND" cat "$report_in" >"$report"
chmod 640 "$report"

# ---- verify staging ---------------------------------------------------------------------------
STEP="verify"
state="$(staging_psql -d postgres -c "select shobj_description(oid,'pg_database') from pg_database where datname='$STAGING_DB'")"
[ "$state" = "$STAGING_MARKER;state=done" ] || die "staging marker is '$state', expected state=done"
tables="$(staging_psql -d "$STAGING_DB" -c "select count(*) from pg_tables where schemaname not in ('pg_catalog','information_schema')")"
[ "$tables" -ge 10 ] || die "only $tables tables in staging"
rev="$(staging_psql -d "$STAGING_DB" -c 'select version_num from alembic_version limit 1')"
[ -n "$rev" ] || die "alembic_version is empty in staging"

# ---- copy into the test server ----------------------------------------------------------------
STEP="copy"
NEW_DB="$new_name"  # from here on, the trap drops it unless it was swapped in
test_psql -d postgres -c "create database \"$NEW_DB\"" >/dev/null
docker exec "$STAGING" pg_dump -U tombola --no-owner --no-acl "$STAGING_DB" |
  test_psql -d "$NEW_DB" >/dev/null
copied="$(test_psql -d "$NEW_DB" -c "select count(*) from pg_tables where schemaname not in ('pg_catalog','information_schema')")"
[ "$copied" = "$tables" ] || die "copy has $copied tables, staging $tables"
docker rm -fv "$STAGING" >/dev/null  # anonymized data is copied; the staging copy goes now
test_psql -d postgres -c "comment on database \"$NEW_DB\" is '$TEST_MARKER'" >/dev/null

# ---- swap -------------------------------------------------------------------------------------
STEP="swap"
docker stop "$BACKEND" >/dev/null
BACKEND_STOPPED=1
test_psql -d postgres -c "select pg_terminate_backend(pid) from pg_stat_activity where datname='$TEST_DB_NAME' and pid<>pg_backend_pid()" >/dev/null
test_psql -d postgres -c "begin; alter database \"$TEST_DB_NAME\" rename to \"$PREV_DB\"; alter database \"$NEW_DB\" rename to \"$TEST_DB_NAME\"; commit;" >/dev/null
SWAPPED=1
docker start "$BACKEND" >/dev/null
BACKEND_STOPPED=0

STEP="post-swap"
docker exec "$BACKEND" flask db upgrade >"$TMP/upgrade.log" 2>&1 || { tail -5 "$TMP/upgrade.log" >&2; die "flask db upgrade failed"; }
docker exec -e TEST_SUPER_ADMIN_USERNAME -e TEST_SUPER_ADMIN_EMAIL -e TEST_SUPER_ADMIN_PASSWORD \
  -e TEST_ORG_ADMIN_USERNAME -e TEST_ORG_ADMIN_EMAIL -e TEST_ORG_ADMIN_PASSWORD \
  "$BACKEND" flask create-test-accounts --confirm-database "$TEST_DB_NAME" --replace-existing >"$TMP/accounts.log" 2>&1 ||
  { die "flask create-test-accounts failed"; }

STEP="cleanup"
NEW_DB=""
SWAPPED=2  # committed: no rollback any more
test_psql -d postgres -c "drop database \"$PREV_DB\" with (force)" >/dev/null ||
  echo "⚠️ [mirror] could not drop '$PREV_DB'; drop it by hand" >&2

log "done in $(($(date +%s) - started))s: source $dump_name, $tables tables, alembic $rev, report $report"
[ -z "${HC_PING_URL:-}" ] || curl -fsS -m 10 "$HC_PING_URL" >/dev/null || true
