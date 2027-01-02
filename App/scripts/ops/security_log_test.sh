#!/usr/bin/env bash
# Tests for the security event log: App/vector/vector.yaml in the real compose service (own project, own
# volumes, no network), fed by the pinned Caddy and by made-up lines, and security_log_maintenance.sh.
# Needs Docker.
#   ./security_log_test.sh
set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
MAINTENANCE="$PWD/scripts/ops/security_log_maintenance.sh"
U="$PWD/scripts/systemd"
PROJECT="tombola-seclogtest-$$"
T="$(mktemp -d)"

export DOCKER_NETWORK=unused SITE_ADDRESS=http://adv.example.test LEGACY_ADDRESS=http://legacy.example.test DOCKER_GID=999
export POSTGRES_PASSWORD=dummy VITE_API_BASE_URL=https://adv.example.test
created=()
for f in Backend/.env Frontend/.env CustomerPWA/.env; do [ -e "$f" ] || { : >"$f"; created+=("$f"); }; done

mkdir "$T/key" "$T/events"
cat >"$T/override.yml" <<YML
services:
  vector:
    container_name: $PROJECT
    restart: "no"
    volumes:
      - $T/key:/run/security-log-key:ro
      - $T/events:/var/log/security-events
YML
compose() { docker compose -p "$PROJECT" -f docker-compose.yml -f docker-compose.prod.yml -f "$T/override.yml" --profile security-log "$@"; }
IMAGE="$(compose config --format json | python3 -c 'import json,sys; print(json.load(sys.stdin)["services"]["vector"]["image"])')"
CADDY="$(compose config --format json | python3 -c 'import json,sys; print(json.load(sys.stdin)["services"]["caddy"]["image"])')"
VOLUMES=(-v "${PROJECT}_caddy_client_ip_logs:/caddy" -v "${PROJECT}_client_ip_logs:/backend" -v "$T/key:/key" -v "$T/events:/events")
# Root in a container, because the files of the services belong to root there.
root() { docker run --rm -i --network none "${VOLUMES[@]}" --entrypoint sh "$IMAGE" -c "$1"; }
cleanup() {
  compose down -v >/dev/null 2>&1
  docker rm -fv "$PROJECT-caddy" >/dev/null 2>&1
  root 'rm -rf /key/* /events/*' >/dev/null 2>&1
  docker volume rm "${PROJECT}_caddy_client_ip_logs" "${PROJECT}_client_ip_logs" >/dev/null 2>&1
  rm -rf "$T" ${created[@]+"${created[@]}"}
}
trap cleanup EXIT
fails=0
check() { if "${@:2}"; then echo "ok   - $1"; else echo "FAIL - $1"; fails=$((fails + 1)); fi; }
events() { root 'cat /events/*.jsonl 2>/dev/null'; }
count() { events | grep -cF -- "$1"; }
wait_for() { for _ in $(seq 40); do [ "$(count "$1")" -ge 1 ] && return 0; sleep 0.5; done; return 1; }

# --- Fail closed
compose up -d vector >/dev/null 2>&1; sleep 3
check "no start without a key" test "$(docker inspect -f '{{.State.Running}}' "$PROJECT")" = false
echo short >"$T/key/ip_hmac_key"
# Like on the host: everything belongs to root, and the collector has no right to bypass file modes.
root 'chown -R 0:0 /key /events; chmod 700 /key /events; chmod 600 /key/*'

# --- Sources: the pinned Caddy with the real Caddyfile, and lines in the format of the backend
docker run -d --name "$PROJECT-caddy" --network none -e SITE_ADDRESS -e LEGACY_ADDRESS \
  -v "$PWD/Caddyfile:/etc/caddy/Caddyfile:ro" -v "${PROJECT}_caddy_client_ip_logs:/var/log/caddy" "$CADDY" >/dev/null
request() { docker exec "$PROJECT-caddy" wget -q -T 5 -O /dev/null --header "Host: $1" -U ua-probe "http://127.0.0.1$2" 2>/dev/null; }
for _ in $(seq 20); do docker exec "$PROJECT-caddy" nc -z 127.0.0.1 80 2>/dev/null && break; sleep 0.5; done
request adv.example.test '/api/missing?email=erika@example.test' # 502: there is no backend
request adv.example.test /kunde/verein/claim/topsecret
request legacy.example.test /redirected # 308 is no event
DAY="$(date -u +%F)"
access() { printf '{"level":"info","ts":%s,"logger":"http.log.access","request":{"remote_ip":"%s","remote_port":"4711","client_ip":"%s","method":"GET","host":"h","uri":"%s","headers":{"User-Agent":["%s"]}},"status":%s}\n' "$1" "$2" "$2" "$3" "$2" "$4"; }
backend() { printf '{"timestamp": "%s", "level": "WARNING", "logger": "app", "message": "msg %s", "environment": "production", "request_id": "%s", "path": "/p/%s", %s}\n' "$1" 203.0.113.77 203.0.113.77 203.0.113.77 "$2"; }
{
  backend "$DAY 00:00:01,250" '"event": "auth.login_failed", "client_ip": "203.0.113.77", "org_slug": "verein", "user_id": "u1", "future_field": "203.0.113.77"'
  backend "$DAY 00:00:02,000" '"event": "jwt.refresh_reuse", "client_ip": "2001:db8::77", "family_id": "f1"'
  backend "$DAY 00:00:03,000" '"event": "customer_claim.failed", "client_ip": "203.0.113.77", "org_slug": "erika@example.test"'
  backend "$DAY 00:00:04,000" '"event": "api.request", "client_ip": "203.0.113.77"'
  backend "$DAY 00:00:05,000" '"event": "customer_claim.late", "winning_number": 4711'
  backend "$DAY 00:00:06,000" '"event": "jwt.token_missing", "client_ip": "not 203.0.113.77"'
  backend "2026-01-31 23:59:59,999" '"event": "demo.start", "client_ip": "203.0.113.77", "org_id": "o1"'
  echo 'broken line 203.0.113.77'
  echo '{"timestamp": 5, "event": ["203.0.113.77"]}'
  echo '{"timestamp": "203.0.113.77", "event": "jwt.csrf_invalid", "client_ip": ["203.0.113.77"]}'
} | root 'umask 077; cat >/backend/client-ip-2026-12-29T13.jsonl'
backend "$DAY 00:00:07,000" '"event": "audit.admin_reauth_failed", "actor_id": "a1", "client_ip": null' |
  root 'umask 077; cat >/backend/security-2026-12-29T13.jsonl'

compose up -d --force-recreate vector >/dev/null 2>&1; sleep 3
check "a short key writes no event" test "$(events | wc -l)" -eq 0
compose rm -sf vector >/dev/null 2>&1; docker volume rm "${PROJECT}_vector_data" >/dev/null 2>&1
root 'rm -f /key/*'

# --- First key and start, as in the docs
maintain() { # as root, with a stub for docker; the image has bash and GNU date like the production host
  docker run --rm --network none "${VOLUMES[@]}" -v "$MAINTENANCE:/m.sh:ro" -v "$T/bin:/stub:ro" \
    -e PATH=/stub:/usr/bin:/bin:/usr/sbin:/sbin -e SECURITY_LOG_KEY_DIR=/key -e SECURITY_EVENTS_DIR=/events \
    -e STUB_STATE -e STUB_UNREADABLE -e STUB_STARTED -e STUB_LOG debian:bookworm-slim bash /m.sh "$@" >"$T/out" 2>&1
}
mkdir "$T/bin"
cat >"$T/bin/docker" <<'STUB'
#!/usr/bin/env bash
case "$*" in
  restart*) echo restart >>/events/restarts ;;
  *StartedAt*) echo "${STUB_STARTED:-2099-01-01T00:00:00.123456789Z}" ;;
  *State.Status*) [ "${STUB_STATE:-running}" != missing ] || exit 1; echo "${STUB_STATE:-running}" ;;
  exec*) [ -z "${STUB_UNREADABLE:-}" ] ;;
  logs*) printf '%s\n' "${STUB_LOG:-}" ;;
esac
STUB
chmod -R a+rX "$T/bin"; chmod +x "$T/bin/docker"
maintain --init; check "--init succeeds without a container" test $? -eq 0
key="$(root 'cat /key/ip_hmac_key')"
check "--init creates a key of 64 hex digits" grep -qxE '[0-9a-f]{64}' <<<"$key"
check "only root can read the key" test "$(root 'stat -c %a:%u /key/ip_hmac_key')" = 600:0
maintain --init; check "--init keeps an existing key" test "$(root 'cat /key/ip_hmac_key')" = "$key"

compose up -d vector >/dev/null 2>&1
check "collector writes day files" wait_for auth.login_failed
wait_for audit.admin_reauth_failed
hmac() { python3 -c 'import hashlib, hmac, sys; print(hmac.new(sys.argv[1].encode(), sys.argv[2].encode(), hashlib.sha256).hexdigest())' "$key" "$1"; }
line() { events | grep -F -- "$1" | head -n 1; }

# --- What is written
check "HMAC-SHA256 of an IPv4 address" grep -qF "\"client_ip_hmac\":\"$(hmac 203.0.113.77)\"" <<<"$(line auth.login_failed)"
check "HMAC-SHA256 of an IPv6 address" grep -qF "\"client_ip_hmac\":\"$(hmac 2001:db8::77)\"" <<<"$(line jwt.refresh_reuse)"
check "time, level and ids stay" grep -qF "\"timestamp\":\"${DAY}T00:00:01.250Z\",\"user_id\":\"u1\"" <<<"$(line auth.login_failed)"
check "event without an address" grep -qF '"actor_id":"a1"' <<<"$(line audit.admin_reauth_failed)"
check "the day file follows the event" test "$(root 'grep -c demo.start /events/security-2026-01-31.jsonl')" = 1
check "refused claim is written" test "$(count customer_claim.failed)" -eq 1
check "a slug that is none is left out" test "$(count erika)" -eq 0
check "a value that is no address is left out" test "$(line jwt.token_missing | grep -c hmac)" -eq 0
check "other events are left out" test "$(events | grep -cE 'api.request|customer_claim.late|winning_number|4711')" -eq 0
check "error status from Caddy, without the query string" grep -qE '"client_ip_hmac":"'"$(hmac 127.0.0.1)"'".*"status":502.*"uri":"/api/missing"' <<<"$(line /api/missing)"
check "PWA paths are cut to the prefix" test "$(count '"uri":"/kunde/"')" -eq 1
check "successful requests are left out" test "$(count redirected)" -eq 0

# --- Rotation: a rename while the collector runs, and a restart
now="$(date +%s).5"
root 'mv /caddy/client-ip.log /caddy/client-ip-old.log; cat >>/caddy/client-ip-old.log' <<<"$(access "$now" 203.0.113.77 /after-rename 404)"
access "$now" 203.0.113.77 /new-file 404 | root 'umask 077; cat >/caddy/client-ip.log'
check "last line of a renamed file is read" wait_for /after-rename
check "the new file is read" wait_for /new-file
before="$(events | wc -l)"
docker stop "$PROJECT" >/dev/null
access "$now" 203.0.113.77 /while-stopped 404 | root 'cat >>/caddy/client-ip.log'
docker start "$PROJECT" >/dev/null
check "lines written while it was stopped are read" wait_for /while-stopped
sleep 2
check "nothing is written twice" test "$(events | wc -l)" -eq $((before + 1))

limited() { local n; n="$(count "$1")"; [ "$n" -ge 300 ] && [ "$n" -le 330 ]; } # 300 in 5 minutes, one more per second

# --- One client cannot fill the disk, and does not push out others
{ for i in $(seq 400); do access "$now" 198.51.100.9 "/flood/$i" 404; done; access "$now" 203.0.113.77 /after-flood 404; } |
  root 'cat >>/caddy/client-ip.log'
wait_for /after-flood
check "flood of one client is limited" limited "/flood/"
check "other clients are still written" test "$(count /after-flood)" -eq 1

# The backend flood: other events of the same client are still written.
{ for _ in $(seq 400); do backend "$DAY 00:00:08,000" '"event": "jwt.token_expired", "client_ip": "198.51.100.9"'; done
  backend "$DAY 00:00:09,000" '"event": "jwt.refresh_reuse", "client_ip": "198.51.100.9", "family_id": "after-backend-flood"'; } |
  root 'cat >>/backend/client-ip-2026-12-29T13.jsonl'
check "a flood of one event does not hide another" wait_for after-backend-flood
check "backend flood of one client is limited" limited "jwt.token_expired"
{ for i in $(seq 400); do access "$now" "2001:db8:1:2::$(printf %x "$i")" "/six/$i" 404; done; access "$now" 2001:db8:1:3::1 /other-network 404; } |
  root 'cat >>/caddy/client-ip.log'
wait_for /other-network
check "an IPv6 /64 counts as one client" limited "/six/"

# --- Hostile lines
{
  access "$now" 203.0.113.77 "/$(head -c 2000000 /dev/zero | tr '\0' x)" 404
  echo "{\"ts\":\"203.0.113.77\",\"logger\":\"http.log.access\",\"request\":\"203.0.113.77\",\"status\":404}"
  printf '203.0.113.77 \377\376 no json\n'
  for path in /%6bunde/verein/claim/topsecret /x/../KUNDE%2Fverein%2Fclaim/topsecret /%256bunde%252fclaim/topsecret //kunde//claim/topsecret; do
    access "$now" 203.0.113.78 "$path" 404
  done
  access "$now" 203.0.113.78 /mail/erika@example.test/x 404
  access "$now" 203.0.113.78 /mail/erika%40example.test/y 404
  access "$now" 203.0.113.78 /from/203.0.113.78/2001:db8::78/z 404
  access "$now" 203.0.113.77 /after-hostile 404
} | root 'cat >>/caddy/client-ip.log'
check "lines after an oversized and a broken one are read" wait_for /after-hostile
check "no spelling of a PWA path gets through" test "$(events | grep -F "$(hmac 203.0.113.78)" | grep -c '"uri":"/kunde/"')" -eq 4
check "addresses in a path are masked" test "$(events | grep -cE '"uri":"/mail/\[masked\]/[xy]"|"uri":"/from/\[masked\]/\[masked\]/z"')" -eq 3

no_address() { ! grep -qE 'erika|203\.0\.113|198\.51\.100|2001:db8|127\.0\.0|topsecret|ua-probe'; }
check "no address in the day files" no_address <<<"$(events)"
check "no address in the log of the collector" no_address <<<"$(docker logs "$PROJECT" 2>&1)"
check "no error in the log of the collector" test "$(docker logs "$PROJECT" 2>&1 | grep -c ' ERROR ')" -eq 0
check "collector has no network" test "$(docker exec "$PROJECT" ls /sys/class/net | grep -cv '^lo$')" -eq 0

# --- Upkeep
age() { date -u -d "$1 days ago" +%F; }
root "touch /events/security-$(age 91).jsonl /events/security-$(age 90).jsonl /events/security-$(age 89).jsonl /events/security-notes.jsonl; rm -f /events/restarts"
maintain; check "upkeep succeeds" test $? -eq 0
files="$(root 'ls /events')"
check "files of 90 days and more are deleted" test "$(grep -cE "$(age 91)|$(age 90)" <<<"$files")" -eq 0
check "younger and other files stay" test "$(grep -cE "$(age 89)|notes" <<<"$files")" -eq 2
check "no restart without a new key" test "$(grep -c restarts <<<"$files")" -eq 0
check "the key stays within a month" test "$(root 'cat /key/ip_hmac_key')" = "$key"
root 'touch -d "40 days ago" /key/ip_hmac_key 2>/dev/null || touch -t 202601010000 /key/ip_hmac_key'
STUB_STARTED=2026-01-02T00:00:00Z maintain; check "upkeep in a new month succeeds" test $? -eq 0
new="$(root 'cat /key/ip_hmac_key')"
check "new month: new key" test -n "$new" -a "$new" != "$key"
check "no copy of the old key" test "$(root 'ls -A /key')" = ip_hmac_key
check "new month: restart" test "$(root 'grep -c restart /events/restarts')" = 1
STUB_STATE=restarting maintain; check "a collector that does not run fails" test $? -ne 0
STUB_UNREADABLE=1 maintain; check "unreadable sources fail" test $? -ne 0
root 'rm -f /events/restarts; touch -t 202601010000 /key/ip_hmac_key'
STUB_STATE=exited STUB_STARTED=2026-01-02T00:00:00Z maintain; check "a stopped collector is reported" test $? -ne 0
check "a stopped collector stays stopped" test "$(root 'ls /events | grep -c restarts')" -eq 0
new="$(root 'cat /key/ip_hmac_key')"
STUB_STATE=missing maintain; check "a missing collector fails" test $? -ne 0
STUB_LOG='2027-01-01T00:00:00Z ERROR vector: x' maintain; check "errors in its log fail" test $? -ne 0

docker restart "$PROJECT" >/dev/null
access "$now" 203.0.113.77 /new-key 404 | root 'cat >>/caddy/client-ip.log'
wait_for /new-key
check "after the restart the new key is used" grep -qF "$(key="$new"; hmac 203.0.113.77)" <<<"$(line /new-key)"

S="$U/tombola-security-log.service"
check "unit has a failure hook" grep -qx 'OnFailure=tombola-security-log-alert@%n.service' "$S"
check "unit runs the script" grep -q '^ExecStart=.*/App/scripts/ops/security_log_maintenance.sh$' "$S"

# The command of the alert unit, as systemd runs it, with a stub for curl that prints the status.
printf '#!/bin/sh\nprintf %%s "$STUB_HTTP"\n' >"$T/bin/curl"; chmod +x "$T/bin/curl"
hook="$(sed -n "s/^ExecStart=\/bin\/sh -c '\(.*\)'$/\1/p" "$U/tombola-security-log-alert@.service" | sed 's/%%/%/g; s/%i/unit/g')"
alert() { PATH="$T/bin:$PATH" STUB_HTTP="$1" NTFY_URL=https://ntfy.invalid/topic /bin/sh -c "$hook" >/dev/null 2>&1; }
check "alert: 200 is sent" alert 200
for code in 302 500 000; do alert "$code"; check "alert: $code is not sent" test $? -ne 0; done

[ "$fails" -eq 0 ] && echo "All passed" || { echo "$fails failed"; exit 1; }
