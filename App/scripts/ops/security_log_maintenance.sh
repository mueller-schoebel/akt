#!/usr/bin/env bash
# Runs on the PRODUCTION HOST as root (tombola-security-log.timer, daily): upkeep of the security event log.
#
#   1. Deletes day files (security-YYYY-MM-DD.jsonl) after 90 days, by the date in the name.
#   2. Replaces the HMAC key in the first run of a month. The old key is gone afterwards, so nobody can
#      link the pseudonyms of an earlier month to an address any more. Then restarts the collector.
#   3. Fails if the collector does not run, cannot read its sources or has logged an error since the last run.
#
#   security_log_maintenance.sh --init   only create the two directories and the first key
#
# Any problem is printed to stderr, then the script exits 1 (the unit's OnFailure= sends the alert).
# Optional env (for tests): SECURITY_LOG_KEY_DIR, SECURITY_EVENTS_DIR, SECURITY_LOG_CONTAINER.
set -euo pipefail
umask 077

KEY_DIR="${SECURITY_LOG_KEY_DIR:-/etc/tombola/security-log}"
EVENTS_DIR="${SECURITY_EVENTS_DIR:-/var/lib/tombola/security-events}"
CONTAINER="${SECURITY_LOG_CONTAINER:-advent-vector}"
KEEP_DAYS=90
KEY="$KEY_DIR/ip_hmac_key"

problems=0
problem() { echo "❌ $*" >&2; problems=$((problems + 1)); }

if [ "${1:-}" = --init ]; then
  # Keeps the mode and group of directories that exist.
  mkdir -p "$KEY_DIR" "$EVENTS_DIR"
fi
[ -d "$KEY_DIR" ] && [ -d "$EVENTS_DIR" ] || { echo "❌ $KEY_DIR or $EVENTS_DIR is missing, run --init first." >&2; exit 1; }

oldest="$(date -u -d "$KEEP_DAYS days ago" +%F)"
for f in "$EVENTS_DIR"/security-*.jsonl; do
  [[ "$(basename "$f")" =~ ^security-([0-9]{4}-[0-9]{2}-[0-9]{2})\.jsonl$ ]] || continue
  # ISO dates sort as text.
  [[ "${BASH_REMATCH[1]}" > "$oldest" ]] || rm -f -- "$f" || problem "Could not delete $(basename "$f")."
done

if [ ! -s "$KEY" ] || [ "$(date -u -r "$KEY" +%Y-%m)" != "$(date -u +%Y-%m)" ]; then
  # A new random key, not derived from anything. The rename never leaves a half-written key.
  head -c 32 /dev/urandom | od -An -v -tx1 | tr -d ' \n' > "$KEY.new"
  [ "$(wc -c < "$KEY.new")" -eq 64 ] || { rm -f "$KEY.new"; echo "❌ Could not create a key." >&2; exit 1; }
  mv -f "$KEY.new" "$KEY"
  echo "New HMAC key for $(date -u +%Y-%m)."
fi
[ "${1:-}" != --init ] || exit 0

state() { docker inspect -f '{{.State.Status}}' "$CONTAINER" 2>/dev/null || echo missing; }
# Compared on every run, so a restart that failed is tried again the next day. A collector that somebody has
# stopped stays stopped; it reads the new key when it starts.
if [[ "$(state)" =~ ^(running|restarting)$ ]] \
  && [ "$(date -d "$(docker inspect -f '{{.State.StartedAt}}' "$CONTAINER")" +%s)" -le "$(stat -c %Y "$KEY")" ]; then
  docker restart "$CONTAINER" >/dev/null || problem "Could not restart $CONTAINER with the new key."
  sleep 5 # long enough for a wrong configuration to stop it again
fi
if [ "$(state)" != running ]; then
  problem "$CONTAINER is not running ($(state))."
elif ! docker exec "$CONTAINER" sh -c \
  'for f in /var/log/caddy/client-ip.log /var/log/akt/client-ip/*.jsonl; do [ ! -e "$f" ] || head -c 1 "$f" >/dev/null || exit 1; done' 2>/dev/null; then
  problem "$CONTAINER cannot read its sources."
elif ! log="$(docker logs --since 25h "$CONTAINER" 2>&1)"; then
  problem "The log of $CONTAINER is not readable."
elif errors="$(grep -c ' ERROR ' <<<"$log")"; then
  problem "$CONTAINER logged $errors errors in the last 25 hours, see docker logs $CONTAINER."
fi

[ "$problems" -eq 0 ] || exit 1
echo "✅ The collector runs; $(find "$EVENTS_DIR" -name 'security-*.jsonl' | wc -l) day files."
