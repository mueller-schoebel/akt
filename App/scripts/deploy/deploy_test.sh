#!/usr/bin/env bash
# Integration test for deploy.sh (AT-244) against REAL docker compose, but a throwaway project
# (unique name, no container_name, tiny nginx-alpine images) - it never touches the app's stack.
# Covers: snapshot, backup wiring, health check pass/fail, rollback to the previous images.
# Skips (exit 0) when docker or the base image is unavailable.   ./deploy_test.sh
set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")" || exit 1
DEPLOY="$PWD/deploy.sh"
BASE="${TEST_BASE_IMAGE:-nginx:1.27-alpine}"
docker info >/dev/null 2>&1 || { echo "SKIP: docker not available"; exit 0; }
docker image inspect "$BASE" >/dev/null 2>&1 || docker pull -q "$BASE" >/dev/null 2>&1 || { echo "SKIP: $BASE not available"; exit 0; }

T="$(mktemp -d)"
PROJECT="tombola-deploytest-$$"
export COMPOSE="docker compose -p $PROJECT -f $T/compose.yml" DEPLOY_ENV=test HEALTH_TIMEOUT=4 HEALTH_INTERVAL=1
cleanup() {
  $COMPOSE down -v --remove-orphans >/dev/null 2>&1
  docker images --format '{{.Repository}}:{{.Tag}}' | grep -E "^(tombola-rollback/$PROJECT-|$PROJECT-)" | xargs -r docker rmi -f >/dev/null 2>&1
  rm -rf "$T"
}
trap cleanup EXIT
fails=0
ok() { echo "ok   - $1"; }
nok() { echo "FAIL - $1"; fails=$((fails + 1)); }
check() { if "${@:2}"; then ok "$1"; else nok "$1"; fi; }

# Fake services: `python` is a stub that is "healthy" only for the good flavor; nginx serves /.
cat > "$T/Dockerfile" <<DOCKER
FROM $BASE
ARG FLAVOR=good
RUN printf '#!/bin/sh\n[ -f /healthy ]\n' > /usr/local/bin/python && chmod +x /usr/local/bin/python \
 && if [ "\$FLAVOR" = good ]; then touch /healthy; fi
DOCKER
{
  echo "services:"
  for s in db backend frontend customer-pwa; do
    printf '  %s:\n    build:\n      context: %s\n      args:\n        FLAVOR: %s\n' "$s" "$T" '${FLAVOR:-good}'
  done
} > "$T/compose.yml"

run() { "$DEPLOY" "$@" >"$T/out.log" 2>&1; }
image_of() { docker inspect -f '{{.Image}}' "$($COMPOSE ps -q "$1")"; }
healthy() { $COMPOSE exec -T backend python -c x; }

# Backup: skipped while no db runs; wired with the container, volume and dir once it does.
cat > "$T/backup_stub.sh" <<'STUB'
#!/usr/bin/env bash
echo "$DB_CONTAINER_NAME $BACKEND_DATA_VOLUME $DB_BACKUP_DIR $DB_BACKUP_RETENTION_DAYS" > "$STUB_OUT"
[ -z "${STUB_FAIL:-}" ]
STUB
chmod +x "$T/backup_stub.sh"
export BACKUP_SCRIPT="$T/backup_stub.sh" STUB_OUT="$T/backup_args" DEPLOY_BACKUP_DIR="$T/bk"

run backup; check "backup is skipped without a running db" test ! -e "$T/backup_args"
run rollback; check "rollback without previous images fails (first deploy)" test $? -ne 0

# Old (good) release.
FLAVOR=good $COMPOSE up -d --build >/dev/null 2>&1
check "old release is healthy" healthy
old_backend="$(image_of backend)"

run backup; check "backup runs against the db container" grep -q "^${PROJECT}-db-1 ${PROJECT}_backend_data $T/bk 7$" "$T/backup_args"
STUB_FAIL=1 run backup; check "a failing backup fails the step" test $? -ne 0

run snapshot; check "snapshot tags the running backend image" \
  test "$(docker inspect -f '{{.Id}}' "tombola-rollback/$PROJECT-backend:previous")" = "$old_backend"

# New (broken) release: build, release must fail the health check, rollback restores the old image.
FLAVOR=bad $COMPOSE build >/dev/null 2>&1
FLAVOR=bad run release; rc=$?
check "release with a broken backend fails the health check" test $rc -ne 0
check "broken backend is what runs now" test "$(image_of backend)" != "$old_backend"
check "failure is reported" grep -q "health check FAILED" "$T/out.log"
run rollback; check "rollback exits 0" test $? -eq 0
check "backend runs the previous image again" test "$(image_of backend)" = "$old_backend"
run healthcheck; check "stack is healthy after rollback" test $? -eq 0

# A good release passes.
FLAVOR=good $COMPOSE build >/dev/null 2>&1
run release; check "healthy release passes" test $? -eq 0

echo; [ "$fails" -eq 0 ] && echo "all passed" || echo "$fails failed"
exit "$fails"
