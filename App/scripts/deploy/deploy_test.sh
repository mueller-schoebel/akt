#!/usr/bin/env bash
# Integration test for deploy.sh (AT-244) against REAL docker compose, but a throwaway project
# (unique name, no container_name, tiny nginx-alpine images) - it never touches the app's stack.
# Covers: snapshot, backup wiring, health check pass/fail, rollback to the previous images, and with a
# real Caddy (the prod digest) a wrongly routing Caddyfile: release fails, rollback restores it (#91).
# Skips (exit 0) when docker or an image is unavailable, unless REQUIRE_DOCKER=1.   ./deploy_test.sh
set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")" || exit 1
DEPLOY="$PWD/deploy.sh"
BASE="${TEST_BASE_IMAGE:-nginx:1.27-alpine}"
CADDY="${TEST_CADDY_IMAGE:-$(sed -n 's/^ *image: \(caddy@sha256:[0-9a-f]*\).*/\1/p' ../../docker-compose.prod.yml)}"
skip() { echo "SKIP: $1"; [ "${REQUIRE_DOCKER:-0}" = 1 ] && exit 1; exit 0; }
docker info >/dev/null 2>&1 || skip "docker not available"
for img in "$BASE" "$CADDY"; do
  docker image inspect "$img" >/dev/null 2>&1 || docker pull -q "$img" >/dev/null 2>&1 || skip "$img not available"
done

T="$(mktemp -d)"
# Run a copy: rollback writes <app dir>/Caddyfile, which must never be the checkout's.
mkdir -p "$T/app/scripts/deploy" && cp "$DEPLOY" "$T/app/scripts/deploy/" || exit 1
DEPLOY="$T/app/scripts/deploy/deploy.sh"
PROJECT="tombola-deploytest-$$"
export COMPOSE="docker compose -p $PROJECT -f $T/compose.yml" DEPLOY_ENV=test HEALTH_TIMEOUT=4 HEALTH_INTERVAL=1
cleanup() {
  $COMPOSE --profile security-log down -v --remove-orphans >/dev/null 2>&1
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

# Real Caddy + TLS (own CA): a Caddyfile that validates but routes /api to the frontend (#91).
# The stand-ins serve fixed pages; only the backend answers /api/health with "healthy".
$COMPOSE --profile security-log down -v --remove-orphans >/dev/null 2>&1
SITE=adv.example.test
PORT=$((20000 + $$ % 20000))
mkdir -p "$T/www/backend/api" "$T/www/frontend" "$T/www/customer-pwa"
echo '{"status": "healthy"}' >"$T/www/backend/api/health"
echo '<p>frontend</p>' >"$T/www/frontend/index.html"
mkdir -p "$T/www/frontend/api" && echo '<p>frontend</p>' >"$T/www/frontend/api/health" # SPA fallback: 200
echo '<p>pwa</p>' >"$T/www/customer-pwa/index.html"
chmod -R a+rX "$T/www"
{
  echo "services:"
  for s in backend frontend customer-pwa; do
    printf '  %s:\n    image: %s\n    volumes:\n      - %s:/usr/share/nginx/html:ro\n' "$s" "$BASE" "$T/www/$s"
  done
  printf '  caddy:\n    image: %s\n    environment:\n      SITE_ADDRESS: %s:%s\n' "$CADDY" "$SITE" "$PORT"
  printf '    ports:\n      - "127.0.0.1:%s:%s"\n    volumes:\n      - ./Caddyfile:/etc/caddy/Caddyfile:ro\n      - caddy_data:/data\n' "$PORT" "$PORT"
  # Stand-in for the optional collector: off unless its profile is used.
  printf '  vector:\n    profiles: [security-log]\n    image: %s\n    volumes:\n      - ./vector/vector.yaml:/etc/vector/vector.yaml:ro\n' "$BASE"
  echo "volumes:"
  echo "  caddy_data:"
} >"$T/app/compose.yml"
export COMPOSE="docker compose -p $PROJECT -f $T/app/compose.yml" DEPLOY_ENV=production HEALTH_TIMEOUT=15
# The backend stand-in has no python: answer the in-container probe of deploy.sh with a stub.
printf '#!/bin/sh\nexit 0\n' >"$T/python" && chmod 755 "$T/python"
sed -i "s|$T/www/backend:/usr/share/nginx/html:ro|&\n      - $T/python:/usr/local/bin/python:ro|" "$T/app/compose.yml"

caddyfile() { # <api upstream>; a new file like a git checkout, not an in-place write
  rm -f "$T/app/Caddyfile"
  cat >"$T/app/Caddyfile" <<CADDYFILE
{\$SITE_ADDRESS} {
	tls internal
	handle_path /kunde/* {
		reverse_proxy customer-pwa:80
	}
	handle /api/* {
		reverse_proxy $1:80
	}
	handle {
		reverse_proxy frontend:80
	}
}
CADDYFILE
  chmod 644 "$T/app/Caddyfile"
}

caddyfile backend
cp "$T/app/Caddyfile" "$T/Caddyfile.good"
$COMPOSE up -d >"$T/out.log" 2>&1
ca=/data/caddy/pki/authorities/local/root.crt
for _ in $(seq 30); do $COMPOSE cp "caddy:$ca" "$T/root.crt" >/dev/null 2>&1 && break; sleep 1; done
export CURL_CA_BUNDLE="$T/root.crt"
run healthcheck; check "healthy through caddy and TLS" test $? -eq 0
run snapshot; check "snapshot saves the running Caddyfile" cmp -s "$T/Caddyfile.good" "$T/app/.deploy-rollback/Caddyfile"
caddyfile frontend
run release; rc=$?
check "release with a wrongly routing Caddyfile fails" test $rc -ne 0
check "the wrong routing is reported" grep -q "not answered by the backend" "$T/out.log"
run rollback; check "rollback restores (exit 0)" test $? -eq 0
check "App/Caddyfile is the previous one" cmp -s "$T/Caddyfile.good" "$T/app/Caddyfile"
run healthcheck; check "caddy routes correctly after rollback" test $? -eq 0

# Optional collector: a deploy never starts it, but brings a running one up to date.
vector_sees() { docker exec "$($COMPOSE --profile security-log ps -q vector)" cat /etc/vector/vector.yaml 2>/dev/null; }
mkdir -p "$T/app/vector" && echo one >"$T/app/vector/vector.yaml"
run release; check "release without the collector passes" test $? -eq 0
check "release does not start the collector" test -z "$($COMPOSE --profile security-log ps -a -q vector)"
$COMPOSE --profile security-log up -d --no-deps vector >/dev/null 2>&1
rm "$T/app/vector/vector.yaml"; (umask 077; echo two >"$T/app/vector/vector.yaml")
run release; check "release with the collector passes" test $? -eq 0
check "collector runs with the new configuration" test "$(vector_sees)" = two
$COMPOSE --profile security-log stop -t 1 vector >/dev/null 2>&1
echo stopped >"$T/app/vector/vector.yaml"
run release; check "release with a stopped collector passes" test $? -eq 0
check "a stopped collector stays stopped" test -z "$($COMPOSE --profile security-log ps -q --status running vector)"
$COMPOSE --profile security-log start vector >/dev/null 2>&1
check "configuration stays readable without capabilities" test "$(stat -c %A "$T/app/vector/vector.yaml" | cut -c8)" = r
echo three >"$T/app/vector/vector.yaml.new" && mv "$T/app/vector/vector.yaml.new" "$T/app/vector/vector.yaml"
sed "s/^    profiles: \[security-log\]/&\n    network_mode: container:missing-$$/" "$T/app/compose.yml" >"$T/app/broken.yml"
COMPOSE="docker compose -p $PROJECT -f $T/app/broken.yml" run release
check "a collector that cannot be updated does not fail the release" test $? -eq 0
check "but is reported" grep -q '::warning::The security event collector' "$T/out.log"

echo; [ "$fails" -eq 0 ] && echo "all passed" || echo "$fails failed"
exit "$fails"
