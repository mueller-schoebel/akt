#!/usr/bin/env bash
# Runs on the PRODUCTION HOST (tombola-backup-check.timer): checks the backup directory. Read-only.
#
#   1. The newest encrypted set is at most BACKUP_MAX_AGE_HOURS old (by the UTC time in its name).
#   2. That set is complete: database dump, roles and uploads.
#   3. Every .age backup file starts with the age header.
#   4. No unencrypted backup file lies in the directory or below it.
#
# All problems are printed to stderr, then the script exits 1 (the unit's OnFailure= sends the alert).
# Unencrypted files print one line each, starting with "PLAINTEXT BACKUP".
#
# Optional env: DB_BACKUP_DIR (default as in backup_db.sh), BACKUP_MAX_AGE_HOURS (default 26),
#               HC_PING_URL (Healthchecks-style URL; "/fail" is appended on failure).
set -euo pipefail

DIR="${DB_BACKUP_DIR:-/var/backups/adventskalender-tombola}"
MAX_AGE_HOURS="${BACKUP_MAX_AGE_HOURS:-26}"

# Any non-zero exit pings the monitor, also an unexpected one.
on_exit() {
  local rc=$?
  [ "$rc" -eq 0 ] || [ -z "${HC_PING_URL:-}" ] || curl -fsS -m 10 "${HC_PING_URL%/}/fail" >/dev/null 2>&1 || true
}
trap on_exit EXIT

problems=0
problem() { echo "❌ $*" >&2; problems=$((problems + 1)); }

[[ "$MAX_AGE_HOURS" =~ ^[1-9][0-9]{0,3}$ ]] || { echo "❌ BACKUP_MAX_AGE_HOURS must be a whole number of hours (1-9999)." >&2; exit 1; }
[ -d "$DIR" ] && [ -r "$DIR" ] && [ -x "$DIR" ] || { echo "❌ $DIR is not a readable directory." >&2; exit 1; }

# Unencrypted files: our own names with any other ending, and dumps or archives under any name.
# `*.age.partial` is an encrypted write in progress; a `.partial` without `.age` is plaintext.
# -H: the directory itself may be a symlink.
plaintext="$(find -H "$DIR" ! -type d \
  \( -iname 'tombola_*' -o -iname 'globals_*' -o -iname 'backend_data_*' \
  -o -iname '*.sql' -o -iname '*.sql.gz' -o -iname '*.dump' -o -iname '*.tar.gz' \) \
  ! -name '*.age' ! -name '*.age.partial' -print)" || problem "$DIR could not be searched completely."
if [ -n "$plaintext" ]; then
  printf '%s\n' "$plaintext" | sed 's/^/PLAINTEXT BACKUP: unencrypted file: /' >&2
  problem "Unencrypted backup files found (see above)."
fi

# The suffix alone proves nothing. Whether a file can be decrypted is shown by restore_test.sh.
for f in "$DIR"/*.age; do
  [ -e "$f" ] || continue # no match, or pruned in the meantime
  [ "$(head -c 21 "$f" | tr -d '\0')" = "age-encryption.org/v1" ] || problem "Unreadable or not an age file: $(basename "$f")"
done

# backup_db.sh publishes the dump last, so the newest dump stands for a finished set.
newest=""
for f in "$DIR"/tombola_*.sql.gz.age; do
  [[ "$(basename "$f")" =~ ^tombola_([0-9]{8}_[0-9]{6})\.sql\.gz\.age$ ]] || continue
  newest="${BASH_REMATCH[1]}" # the glob is sorted, so the last match is the newest
done
if [ -z "$newest" ]; then
  problem "No encrypted tombola_*.sql.gz.age in $DIR."
elif ! written="$(date -u -d "${newest:0:8} ${newest:9:2}:${newest:11:2}:${newest:13:2}" +%s 2>/dev/null)"; then
  problem "Newest set has an invalid time in its name: $newest"
else
  # Compare seconds: whole hours would round 26 h 40 min down to 26.
  age_s=$(($(date +%s) - written))
  if [ "$age_s" -gt $((MAX_AGE_HOURS * 3600)) ]; then
    problem "Newest set $newest is too old: $((age_s / 3600)) h $((age_s % 3600 / 60)) min (max $MAX_AGE_HOURS h)."
  elif [ "$age_s" -lt -3600 ]; then
    problem "Newest set $newest lies in the future; check the clock."
  fi
  for f in "globals_$newest.sql.gz.age" "backend_data_$newest.tar.gz.age"; do
    [ -f "$DIR/$f" ] || problem "Incomplete set, missing: $f"
  done
fi

[ "$problems" -eq 0 ] || exit 1
echo "✅ Newest backup set $newest is recent, complete and encrypted; no unencrypted files."
# An unreachable monitor is not a backup problem; the monitor itself reports the missing ping.
[ -z "${HC_PING_URL:-}" ] || curl -fsS -m 10 "$HC_PING_URL" >/dev/null || echo "⚠️ Monitor ping failed." >&2
