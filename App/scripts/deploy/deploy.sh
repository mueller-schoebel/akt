#!/usr/bin/env bash
# Deploy helpers for .github/deploy.yml.template (AT-244). Run from the App/ directory.
#
#   deploy.sh snapshot   tag the running images as rollback targets (tombola-rollback/<project>-<service>:previous)
#                        and save the running Caddyfile (.deploy-rollback/Caddyfile, #91)
#   deploy.sh pull       (pull mode, #72) fetch the published images of commit IMAGE_TAG instead of building
#   deploy.sh backup     pg_dump (+globals, uploads) via ../backup_db.sh before any migration
#   deploy.sh migrate    run the DB migrations in a one-off container; the old backend keeps serving
#   deploy.sh release    start the new backend/frontend/customer-pwa(/caddy) and health-check them
#   deploy.sh rollback   recreate the services from the snapshot images and restore the saved
#                        Caddyfile (NOT the database, NOT the compose files)
#
# Pull mode is on when IMAGE_TAG (full commit SHA) is set, for every command of the deploy. It adds
# docker-compose.images.yml to COMPOSE and needs APP_VERSION, because one image serves every
# environment and cannot know its display version. Unset IMAGE_TAG = images built on the host.
#
# Environment: COMPOSE (compose command incl. -f files, default "docker compose"), DEPLOY_ENV
# (production|test), DEPLOY_BACKUP_DIR, DEPLOY_BACKUP_RETENTION_DAYS (default 7), HEALTH_TIMEOUT
# (seconds, default 120), HEALTH_INTERVAL (default 5), BACKUP_SCRIPT (override, for tests).
# Backup encryption (#913): BACKUP_AGE_RECIPIENT, BACKUP_ENCRYPTION. Production is fail closed:
# BACKUP_ENCRYPTION_FAIL_CLOSED=1 is forced (auto -> required, off refused) and a missing recipient
# fails the step before anything is dumped.
# Migrations are forward-only: see Docs/documentation/ops/devops/github-actions/deploy-gate/deploy-hardening.md.
set -euo pipefail

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$APP_DIR"

read -r -a COMPOSE_CMD <<< "${COMPOSE:-docker compose}"
IMAGE_TAG="${IMAGE_TAG:-}"
if [ -n "$IMAGE_TAG" ]; then
  # An explicit -f disables the default file, so name it when COMPOSE is not set.
  [ -n "${COMPOSE:-}" ] || COMPOSE_CMD+=(-f docker-compose.yml)
  COMPOSE_CMD+=(-f docker-compose.images.yml)
fi
DEPLOY_ENV="${DEPLOY_ENV:-test}"
SERVICES=(backend frontend customer-pwa)
HEALTH_TIMEOUT="${HEALTH_TIMEOUT:-120}"
HEALTH_INTERVAL="${HEALTH_INTERVAL:-5}"
BACKUP_SCRIPT="${BACKUP_SCRIPT:-$APP_DIR/scripts/backup_db.sh}"
# Inside the checkout (gitignored). With the deploy's umask 077 only the deploy user and root can
# read it.
CADDYFILE_SNAPSHOT="$APP_DIR/.deploy-rollback/Caddyfile"
# <service>.version: display version of the running container, saved by snapshot (#72).
VERSION_SNAPSHOT_DIR="$APP_DIR/.deploy-rollback"

compose() { "${COMPOSE_CMD[@]}" "$@"; }
log() { echo "[deploy] $*"; }

# Container id of a service in this compose project, empty if it was never created.
cid() { compose ps -a -q "$1" 2>/dev/null | head -n1 || true; }
running() { [ "$(docker inspect -f '{{.State.Running}}' "$1" 2>/dev/null || echo false)" = true ]; }
label() { docker inspect -f "{{ index .Config.Labels \"$2\" }}" "$1"; }
# Environment variable that carries the display version of a service, empty if it shows none.
version_key() {
  case "$1" in
    backend) echo APP_VERSION ;;
    frontend) echo VITE_APP_VERSION ;;
  esac
}
rollback_tag() { echo "tombola-rollback/$1-$2:previous"; }
file_sha() { sha256sum "$1" 2>/dev/null | cut -d' ' -f1; }
# Hash of the Caddyfile the container sees, empty if it cannot be read.
caddy_sha() { docker exec "$1" sha256sum /etc/caddy/Caddyfile 2>/dev/null | cut -d' ' -f1 || true; }

# Save the Caddyfile of the RUNNING container (the checkout already holds the new one, #91).
snapshot_caddyfile() {
  local id
  id="$(cid caddy)"
  mkdir -p "$(dirname "$CADDYFILE_SNAPSHOT")"
  # Never keep a copy from an earlier deploy: rollback must not restore an outdated edge config.
  rm -f "$CADDYFILE_SNAPSHOT"
  [ -n "$id" ] || return 0
  if docker exec "$id" cat /etc/caddy/Caddyfile >"$CADDYFILE_SNAPSHOT.tmp" 2>/dev/null \
    && [ -s "$CADDYFILE_SNAPSHOT.tmp" ]; then
    mv -f "$CADDYFILE_SNAPSHOT.tmp" "$CADDYFILE_SNAPSHOT"
    log "snapshot: saved the running Caddyfile as rollback target."
  else
    rm -f "$CADDYFILE_SNAPSHOT.tmp"
    log "snapshot: WARNING cannot read the Caddyfile of the caddy container, no rollback target for it" >&2
  fi
}

# Save the display version of a running container. The checkout's env files already hold the new one.
snapshot_version() { # <service> <container id>
  local key
  key="$(version_key "$1")"
  [ -n "$key" ] || return 0
  docker inspect -f '{{range .Config.Env}}{{println .}}{{end}}' "$2" \
    | sed -n "s/^$key=\([A-Za-z0-9.+_-]*\)\$/\1/p" > "$VERSION_SNAPSHOT_DIR/$1.version"
}

cmd_snapshot() {
  local svc id project image n=0
  # The production health check needs curl on the host; fail before anything changes.
  if [ "$DEPLOY_ENV" = production ] && ! command -v curl >/dev/null 2>&1; then
    log "snapshot: ERROR curl is not installed on this host (needed for the Caddy health check)."
    return 1
  fi
  snapshot_caddyfile
  for svc in "${SERVICES[@]}"; do
    rm -f "$VERSION_SNAPSHOT_DIR/$svc.version"
    id="$(cid "$svc")"
    [ -n "$id" ] || continue
    project="$(label "$id" com.docker.compose.project)"
    image="$(docker inspect -f '{{.Image}}' "$id")"
    if ! docker image inspect "$image" >/dev/null 2>&1; then
      # The container still runs, but its image is gone from the image store. Skip this service
      # rather than abort the deploy (the rollback is a safety net). Drop an older :previous too,
      # so rollback cannot restore an image from an earlier deploy for this service.
      log "snapshot: WARNING image $image of service $svc is missing, no rollback target for this service" >&2
      docker image rm "$(rollback_tag "$project" "$svc")" >/dev/null 2>&1 || true
      continue
    fi
    docker tag "$image" "$(rollback_tag "$project" "$svc")"
    snapshot_version "$svc" "$id"
    n=$((n + 1))
  done
  log "snapshot: tagged $n running image(s) as rollback targets."
}

# Fetch the images the pipeline built, checked and published for this commit (publish-images.yml).
cmd_pull() {
  local svc ref revision
  if ! [[ "$IMAGE_TAG" =~ ^[0-9a-f]{40}$ ]]; then
    log "pull: ERROR IMAGE_TAG must be the full commit SHA (40 hex characters), got '$IMAGE_TAG'." >&2
    return 1
  fi
  if [ -z "${APP_VERSION:-}" ]; then
    log "pull: ERROR APP_VERSION is required, the images do not know their display version." >&2
    return 1
  fi
  if ! compose pull "${SERVICES[@]}"; then
    log "pull: ERROR no images for $IMAGE_TAG (not published yet, not public, or registry down). Nothing was changed." >&2
    return 1
  fi
  for svc in "${SERVICES[@]}"; do
    ref="${IMAGE_REGISTRY:-ghcr.io/mueller-schoebel}/akt-$svc:$IMAGE_TAG"
    revision="$(docker image inspect -f '{{index .Config.Labels "org.opencontainers.image.revision"}}' "$ref")"
    if [ "$revision" != "$IMAGE_TAG" ]; then
      log "pull: ERROR $ref was built from '$revision', not from $IMAGE_TAG." >&2
      return 1
    fi
    log "pull: $(docker image inspect -f '{{join .RepoDigests " "}}' "$ref")"
  done
}

# Warn (GitHub annotation) if the nightly backup unit installed on this host is not the fail-closed
# one from the repo (#913). Warning only: reinstalling the unit is a manual host step (backup.md).
check_backup_unit() {
  local unit=tombola-db-backup.service envs exec_start
  command -v systemctl >/dev/null 2>&1 || return 0
  if ! systemctl cat "$unit" >/dev/null 2>&1; then
    echo "::warning::$unit is not installed on this host - no nightly backup (see backup.md)."
    return 0
  fi
  if ! systemctl cat 'tombola-db-backup-alert@.service' >/dev/null 2>&1; then
    echo "::warning::tombola-db-backup-alert@.service is not installed - a failing nightly backup raises no alert (backup.md)."
  fi
  envs="$(systemctl show -p Environment --value "$unit" 2>/dev/null || true)"
  exec_start="$(systemctl show -p ExecStart --value "$unit" 2>/dev/null || true)"
  case " $envs " in
    *" BACKUP_ENCRYPTION=required "*) ;;
    *) echo "::warning::$unit lacks Environment=BACKUP_ENCRYPTION=required - reinstall it from App/scripts/systemd (backup.md)." ;;
  esac
  case "$exec_start" in
    *BACKUP_ENCRYPTION_FAIL_CLOSED=1*) ;;
    *) echo "::warning::$unit ExecStart lacks BACKUP_ENCRYPTION_FAIL_CLOSED=1 - reinstall it from App/scripts/systemd (backup.md)." ;;
  esac
}

cmd_backup() {
  local db project dir name fail_closed="${BACKUP_ENCRYPTION_FAIL_CLOSED:-0}"
  if [ "$DEPLOY_ENV" = production ]; then
    fail_closed=1
    if [ -z "${BACKUP_AGE_RECIPIENT:-}" ]; then
      log "BACKUP ENCRYPTION ERROR: production deploy without BACKUP_AGE_RECIPIENT - aborting before any dump or migration."
      return 1
    fi
    check_backup_unit
  fi
  db="$(cid db)"
  if [ -z "$db" ] || ! running "$db"; then
    log "backup: no running database container (first deploy?) - nothing to back up."
    return 0
  fi
  project="$(label "$db" com.docker.compose.project)"
  name="$(docker inspect -f '{{.Name}}' "$db")"
  dir="${DEPLOY_BACKUP_DIR:-}"
  if [ -z "$dir" ]; then
    # Same directory as the systemd backup timer when the runner may write there.
    dir=/var/backups/adventskalender-tombola
    { mkdir -p "$dir" 2>/dev/null && [ -w "$dir" ]; } || dir="$HOME/tombola-deploy-backups/$DEPLOY_ENV"
  fi
  log "backup: pg_dump of ${name#/} before migration -> $dir (BACKUP_ENCRYPTION=${BACKUP_ENCRYPTION:-auto}, fail closed: $fail_closed)"
  BACKUP_ENCRYPTION_FAIL_CLOSED="$fail_closed" \
  DB_CONTAINER_NAME="${name#/}" BACKEND_DATA_VOLUME="${project}_backend_data" DB_BACKUP_DIR="$dir" \
    DB_BACKUP_RETENTION_DAYS="${DEPLOY_BACKUP_RETENTION_DAYS:-7}" "$BACKUP_SCRIPT"
}

cmd_migrate() {
  # The new image runs the migration as a one-off container while the old backend keeps serving,
  # so a failed migration never leaves a new backend running on a half-migrated schema.
  # A config change (e.g. `logging`, #1070) recreates these services; the migration must not start
  # before Postgres accepts connections again. Only db is awaited: clamav's healthcheck can take
  # minutes (signature load) and the migration does not need it; docker-proxy has no healthcheck.
  compose up -d --wait --wait-timeout "$HEALTH_TIMEOUT" db
  compose up -d docker-proxy clamav
  compose run --rm -T --no-deps backend sh -lc '
    set -eu
    echo "Upgrading schema with flask db upgrade..."
    flask db upgrade default@head

    echo "Applying org-schema migrations for all organizations..."
    flask migrate-org-schemas

    if [ -f "/data/adventskalender.db" ]; then
      echo "Existing SQLite database found. Running migration to PostgreSQL..."
      export SQLITE_DATABASE_URL=sqlite:////data/adventskalender.db
      python scripts/migrate_sqlite_to_postgres.py

      echo "Creating backup of SQLite database..."
      cp /data/adventskalender.db /data/adventskalender.db.bak

      echo "Removing old SQLite database file..."
      rm /data/adventskalender.db
      echo "Migration and cleanup completed successfully!"
    fi
  '
}

# Request the site through Caddy and TLS (#91). The host name comes from the running container, so
# a manual healthcheck needs no SITE_ADDRESS. A running Caddy that routes wrongly must fail: the
# nginx SPA fallbacks answer 200 for any path, so the bodies are checked, not only the status.
# Certificates are verified (CURL_CA_BUNDLE for a private CA). Called from a condition, so
# `set -e` is off: every failure returns explicitly.
probe_caddy() {
  local id site scheme=https port host body want pair path svc get
  id="$(cid caddy)"
  { [ -n "$id" ] && running "$id"; } || { echo "caddy: not running"; return 1; }
  site="$(docker exec "$id" printenv SITE_ADDRESS 2>/dev/null)" || site=""
  site="${site%%[, ]*}" # first address if there are several
  case "$site" in
    http://*) scheme=http ;;
  esac
  site="${site#*://}"
  site="${site%%/*}"
  [ -n "$site" ] || { echo "caddy: SITE_ADDRESS of the container is unknown"; return 1; }
  host="${site%:*}"
  if [ "$host" != "$site" ]; then
    port="${site##*:}"
  elif [ "$scheme" = http ]; then
    port=80
  else
    port=443
  fi
  get=(curl -fsS --noproxy '*' --max-time 10 --resolve "$host:$port:127.0.0.1")
  body="$("${get[@]}" "$scheme://$host:$port/api/health" 2>/dev/null)" \
    || { echo "caddy: /api/health not reachable through $scheme://$host:$port"; return 1; }
  grep -Eq '"status"[[:space:]]*:[[:space:]]*"healthy"' <<<"$body" \
    || { echo "caddy: /api/health is not answered by the backend"; return 1; }
  for pair in /:frontend /kunde/:customer-pwa; do
    path="${pair%:*}" svc="${pair#*:}"
    want="$(compose exec -T "$svc" wget -q -O - -T 5 http://127.0.0.1/ 2>/dev/null)" \
      || { echo "$svc: not reachable"; return 1; }
    body="$("${get[@]}" "$scheme://$host:$port$path" 2>/dev/null)" \
      || { echo "caddy: $path not reachable"; return 1; }
    [ "$body" = "$want" ] || { echo "caddy: $path is not served by $svc"; return 1; }
  done
}

# One probe per service; returns non-zero on the first failing one.
probe_once() {
  local svc
  compose exec -T backend python -c \
    "import urllib.request as u; u.urlopen('http://127.0.0.1:5000/api/health', timeout=5)" >/dev/null 2>&1 \
    || { echo "backend: /api/health not healthy"; return 1; }
  for svc in frontend customer-pwa; do
    compose exec -T "$svc" wget -q -O /dev/null -T 5 http://127.0.0.1/ >/dev/null 2>&1 \
      || { echo "$svc: not reachable"; return 1; }
  done
  if [ "$DEPLOY_ENV" = production ]; then
    probe_caddy || return 1
  fi
}

cmd_healthcheck() {
  local waited=0 why=""
  while ! why="$(probe_once)"; do
    if [ "$waited" -ge "$HEALTH_TIMEOUT" ]; then
      log "health check FAILED after ${HEALTH_TIMEOUT}s: $why"
      compose ps || true
      compose logs --tail 50 backend || true
      return 1
    fi
    sleep "$HEALTH_INTERVAL"
    waited=$((waited + HEALTH_INTERVAL))
  done
  log "health check passed (backend /api/health, frontend, customer-pwa$([ "$DEPLOY_ENV" = production ] && echo ', caddy'))."
}

# The Caddyfile is a single-file bind mount: compose does not recreate Caddy when only the file
# changes, and a checkout that replaces the file leaves the container on the old inode (so a
# `caddy reload` would read the old content too). Compare what the container sees with the
# checkout and recreate Caddy only if they differ (#1070).
sync_caddyfile() {
  local id want have
  id="$(cid caddy)"
  [ -n "$id" ] || return 0
  want="$(sha256sum Caddyfile | cut -d' ' -f1)"
  have="$(caddy_sha "$id")"
  if [ "$want" != "$have" ]; then
    log "release: Caddyfile changed, recreating caddy."
    compose up -d --no-deps --force-recreate caddy
  fi
}

# Optional collector for security events (profile `security-log`, docs: security-event-log.md): a deploy
# never starts it, but updates it where it is in use. Same single-file mount as the Caddyfile. A failure
# is only a warning: the app does not depend on it, and its own timer reports a stopped collector.
sync_vector() {
  local id args=()
  id="$(compose --profile security-log ps -a -q vector 2>/dev/null | head -n1)"
  [ -n "$id" ] || return 0
  case "$(docker inspect -f '{{.State.Status}}' "$id")" in
    running | restarting) ;;
    *) log "release: the security event collector is stopped, left as is."; return 0 ;;
  esac
  chmod a+r vector/vector.yaml || return 1
  [ "$(docker exec "$id" sha256sum /etc/vector/vector.yaml 2>/dev/null | cut -d' ' -f1)" = "$(file_sha vector/vector.yaml)" ] \
    || args=(--force-recreate)
  compose --profile security-log up -d --no-deps ${args[@]+"${args[@]}"} vector
}

cmd_release() {
  compose up -d backend
  if [ "$DEPLOY_ENV" = production ]; then
    # Caddy has no capability to bypass file modes: a checkout made with umask 077 must stay readable.
    chmod a+r Caddyfile
    compose up -d frontend customer-pwa caddy
    sync_caddyfile
    sync_vector || echo "::warning::The security event collector (vector) could not be updated."
  else
    compose up -d frontend customer-pwa
  fi
  compose ps
  cmd_healthcheck
}

# Put the Caddyfile saved by snapshot back into the checkout and recreate Caddy if it serves
# something else. Returns 0 if something was restored, 1 if there was nothing to do, 2 on failure.
restore_caddyfile() {
  local id want have=""
  if [ ! -r "$CADDYFILE_SNAPSHOT" ] || [ ! -s "$CADDYFILE_SNAPSHOT" ]; then
    [ -z "$(cid caddy)" ] \
      || log "rollback: WARNING no readable saved Caddyfile, App/Caddyfile left as is" >&2
    return 1
  fi
  want="$(file_sha "$CADDYFILE_SNAPSHOT")"
  id="$(cid caddy)"
  # Read before writing: the container may mount the very file that is replaced below.
  [ -n "$id" ] && have="$(caddy_sha "$id")"
  if [ "$want" = "$have" ] && [ "$want" = "$(file_sha Caddyfile)" ]; then
    return 1
  fi
  log "rollback: restoring the previous Caddyfile (App/Caddyfile now differs from the checkout)."
  # A new file (not an in-place write), readable although the deploy runs with umask 077.
  cp "$CADDYFILE_SNAPSHOT" "$CADDYFILE_SNAPSHOT.tmp" && chmod 644 "$CADDYFILE_SNAPSHOT.tmp" \
    && mv -f "$CADDYFILE_SNAPSHOT.tmp" Caddyfile || return 2
  [ "$want" != "$have" ] || return 0
  compose up -d --no-deps --force-recreate caddy || return 2
}

cmd_rollback() {
  local svc id project tag tmp saved args=() have=() rc=0 edge=0
  tmp="$(mktemp)"
  trap 'rm -f "$tmp"' RETURN
  echo "services:" > "$tmp"
  for svc in "${SERVICES[@]}"; do
    id="$(cid "$svc")"
    project=""
    [ -n "$id" ] && project="$(label "$id" com.docker.compose.project)"
    [ -n "$project" ] || project="${COMPOSE_PROJECT_NAME:-$(basename "$APP_DIR" | tr '[:upper:]' '[:lower:]')}"
    tag="$(rollback_tag "$project" "$svc")"
    if docker image inspect "$tag" >/dev/null 2>&1; then
      # The compose file is the new one. An image from before `read_only` may write to its own file
      # system at start (the frontend did), so a rollback runs without that one restriction.
      printf '  %s:\n    image: %s\n    pull_policy: never\n    read_only: false\n' "$svc" "$tag" >> "$tmp"
      saved="$VERSION_SNAPSHOT_DIR/$svc.version"
      # Empty = the old container had no version variable: its image falls back to the built-in one.
      if [ -r "$saved" ]; then
        printf '    environment:\n      %s: "%s"\n' "$(version_key "$svc")" "$(cat "$saved")" >> "$tmp"
      fi
      have+=("$svc")
    else
      log "rollback: no rollback image for $svc, left as is"
    fi
  done
  if [ "${#have[@]}" -gt 0 ]; then
    log "rollback: recreating ${have[*]} from the previous images."
    args=("${COMPOSE_CMD[@]}" -f "$tmp")
    "${args[@]}" up -d --no-build --no-deps "${have[@]}" || rc=1
  fi
  # Independent of the images: a failure of one must not skip the other.
  restore_caddyfile || edge=$?
  if [ "$edge" -eq 2 ]; then
    log "rollback: ERROR the previous Caddyfile could not be restored."
    rc=1
  fi
  if [ "${#have[@]}" -eq 0 ] && [ "$edge" -eq 1 ]; then
    log "rollback: no previous images (first deploy?) - nothing to restore."
    return 1
  fi
  [ "$rc" -eq 0 ] || return "$rc"
  log "rollback: code restored. The DATABASE was NOT rolled back - migrations are forward-only."
  log "rollback: if the schema is incompatible, restore the pre-deploy backup (restore_db.sh, see deploy-gate/deploy-hardening.md)."
}

case "${1:-}" in
  snapshot) cmd_snapshot ;;
  pull) cmd_pull ;;
  backup) cmd_backup ;;
  migrate) cmd_migrate ;;
  healthcheck) cmd_healthcheck ;;
  release) cmd_release ;;
  rollback) cmd_rollback ;;
  *) echo "Usage: $0 snapshot|pull|backup|migrate|release|healthcheck|rollback" >&2; exit 2 ;;
esac
