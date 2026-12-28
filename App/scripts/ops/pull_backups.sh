#!/usr/bin/env bash
# Runs on the HOME SERVER: pulls new backups from the production host, encrypts
# them with age (files the production host already encrypted, `*.age`, are archived as they are —
# AT-209), rotates (14 daily / 8 weekly / 6 monthly) and pings a monitor.
# The production host never holds credentials for this machine (pull only).
#
# Required env: AGE_RECIPIENT, and NETCUP_HOST (or PULL_SOURCE for a local path/test).
# Optional env: BACKUP_DEST (default /srv/backups/tombola), SSH_KEY (default ~/.ssh/netcup_pull),
#               HC_PING_URL (Healthchecks-style URL; "/fail" is appended on failure),
#               REQUIRE_ENCRYPTED_SOURCE (default 1, #913): the freshness/completeness check only
#               counts `.age` sets, so a source that writes plaintext fails the run (and pings /fail).
#               Set 0 only for a documented transition (old hosts that never encrypted).
#
# Plaintext on the source (#913): every file the source delivers is pulled, encrypted here if needed
# and archived FIRST (history is never lost, also not when the checks below fail), each plaintext one
# with one stderr line starting with "PLAINTEXT BACKUP". Only after archiving and rotation does the
# run decide: with REQUIRE_ENCRYPTED_SOURCE=1 it fails (pings /fail) unless the newest source set is
# a fresh, complete .age set. A backup-named non-`.age` file inside the archive also fails the run.
set -euo pipefail
: "${AGE_RECIPIENT:?AGE_RECIPIENT is required}"
DEST="${BACKUP_DEST:-/srv/backups/tombola}"
SSH_KEY="${SSH_KEY:-${HOME:-/root}/.ssh/netcup_pull}"
ssh_cmd="ssh -i $SSH_KEY -o BatchMode=yes -o ConnectTimeout=20 -o ServerAliveInterval=15 -o ServerAliveCountMax=4 -o StrictHostKeyChecking=yes"
[ -z "${KNOWN_HOSTS:-}" ] || ssh_cmd="$ssh_cmd -o UserKnownHostsFile=$KNOWN_HOSTS"
rsync_opts=(-a --timeout=300)
if [ -n "${PULL_SOURCE:-}" ]; then
  SOURCE="${PULL_SOURCE%/}/"
else
  : "${NETCUP_HOST:?NETCUP_HOST is required}"
  SOURCE="tombola-pull@${NETCUP_HOST}:./"
  rsync_opts+=(-e "$ssh_cmd")
fi

# Any non-zero exit (including unset variables and failed checks) pings the monitor.
on_exit() {
  local rc=$?
  [ "$rc" -eq 0 ] || [ -z "${HC_PING_URL:-}" ] || curl -fsS -m 10 "${HC_PING_URL%/}/fail" >/dev/null 2>&1 || true
  rm -rf "${STAGE:-}"
}
trap on_exit EXIT

mkdir -p "$DEST"/{daily,weekly,monthly,.stage}
chmod 700 "$DEST/.stage"
STAGE="$(mktemp -d -p "$DEST/.stage")"  # on the backup volume, not /tmp; plaintext lives here only briefly

# Pull only files that are not yet archived (a full 7-day window every day would be 7x the traffic).
# `*.partial` are in-progress writes of backup_db.sh and never a finished artifact.
remote_files="$(rsync "${rsync_opts[@]}" --list-only "$SOURCE" | awk '$1 ~ /^-/ {print $5}' | grep -v '\.partial$' || true)"
[ -n "$remote_files" ] || { echo "❌ No files on the source." >&2; false; }
# Archive name: plaintext sources get `.age` appended, already-encrypted ones keep their name.
archive_name() { case "$1" in *.age) echo "$1" ;; *) echo "$1.age" ;; esac; }
new_files="$(while IFS= read -r f; do [ -e "$DEST/daily/$(archive_name "$f")" ] || echo "$f"; done <<< "$remote_files")"
if [ -n "$new_files" ]; then
  printf '%s\n' "$new_files" | rsync "${rsync_opts[@]}" --files-from=- "$SOURCE" "$STAGE/"
fi

REQUIRE_ENCRYPTED_SOURCE="${REQUIRE_ENCRYPTED_SOURCE:-1}"
for f in "$STAGE"/*; do
  case "$f" in
    *.age) ;;
    *) [ -e "$f" ] && echo "PLAINTEXT BACKUP: source delivered unencrypted $(basename "$f") — encrypting here; fix BACKUP_AGE_RECIPIENT on the production host (see backup-encryption.md)." >&2 ;;
  esac
done

# Verify everything pulled today before it is archived.
for f in "$STAGE"/*; do
  [ -e "$f" ] || continue
  [ -s "$f" ] || { echo "❌ Empty file: $(basename "$f")" >&2; false; }
  case "$f" in
    # Ciphertext cannot be tested without the private key (restore_test.sh does that).
    *.age) [ "$(head -c 21 "$f")" = "age-encryption.org/v1" ] || { echo "❌ Not an age file: $(basename "$f")" >&2; false; } ;;
    *.sql.gz) gzip -t "$f" || { echo "❌ Corrupt archive: $(basename "$f")" >&2; false; } ;;
    *.tar.gz) tar -tzf "$f" >/dev/null || { echo "❌ Unreadable archive: $(basename "$f")" >&2; false; } ;;
  esac
done

# Encrypt atomically: an interrupted age run must never leave a truncated file that later
# runs would treat as done.
find "$DEST/daily" -name '*.tmp' -delete
for f in "$STAGE"/*; do
  [ -e "$f" ] || continue
  out="$DEST/daily/$(archive_name "$(basename "$f")")"
  case "$f" in
    *.age) cp "$f" "$out.tmp" ;;
    *) age -r "$AGE_RECIPIENT" -o "$out.tmp" "$f" ;;
  esac
  mv "$out.tmp" "$out"
done

# Everything the source delivered is archived (encrypted) BEFORE any freshness/encryption verdict
# (#913): a failing check must never cost history, the source only keeps 7 days.
# Newest set of any kind (archive names are all .age), used for promotion.
newest_any="$(printf '%s\n' "$remote_files" | grep -E '^tombola_[0-9]{8}_[0-9]{6}\.sql\.gz(\.age)?$' | sort | tail -1 || true)"
ts=""
if [ -n "$newest_any" ]; then ts="${newest_any#tombola_}"; ts="${ts%%.sql.gz*}"; fi

# Promote the newest set to weekly (Sunday) / monthly (1st of month).
promote() { for f in "$DEST"/daily/*"_${ts}".*.age; do [ -e "$f" ] && [ ! -e "$1/$(basename "$f")" ] && cp "$f" "$1/"; done; return 0; }
if [ -n "$ts" ] && [ "$(date -u +%u)" = 7 ]; then promote "$DEST/weekly"; fi
if [ -n "$ts" ] && [ "$(date -u +%d)" = 01 ]; then promote "$DEST/monthly"; fi
find "$DEST/daily"   -type f -mtime +14  -delete
find "$DEST/weekly"  -type f -mtime +56  -delete
find "$DEST/monthly" -type f -mtime +180 -delete

# Verdict (only now, after archiving and rotation). Any problem fails the run, which pings /fail.
problems=0
problem() { echo "❌ $*" >&2; problems=$((problems + 1)); }

# Freshness and completeness come from the remote file list. With REQUIRE_ENCRYPTED_SOURCE=1 only
# .age sets count: a plaintext set never makes the run green.
newest_re='^tombola_[0-9]{8}_[0-9]{6}\.sql\.gz(\.age)?$'
[ "$REQUIRE_ENCRYPTED_SOURCE" = 1 ] && newest_re='^tombola_[0-9]{8}_[0-9]{6}\.sql\.gz\.age$'
newest_name="$(printf '%s\n' "$remote_files" | grep -E "$newest_re" | sort | tail -1 || true)"
if [ -z "$newest_name" ]; then
  if [ "$REQUIRE_ENCRYPTED_SOURCE" = 1 ]; then
    problem "No encrypted tombola_*.sql.gz.age on the source (REQUIRE_ENCRYPTED_SOURCE=1; plaintext dumps do not count; they were archived encrypted)."
  else
    problem "No tombola_*.sql.gz on the source."
  fi
else
  cts="${newest_name#tombola_}"; cts="${cts%%.sql.gz*}"
  dump_epoch="$(date -u -d "${cts:0:8} ${cts:9:2}:${cts:11:2}:${cts:13:2}" +%s)"
  age_h=$(( ( $(date +%s) - dump_epoch ) / 3600 ))
  [ "$age_h" -le 30 ] || problem "Newest dump is ${age_h}h old (max 30h)."
  # The newest set must be complete: a backup run that failed after the DB dump
  # (roles or uploads missing) must not look green.
  src_ext=""; case "$newest_name" in *.age) src_ext=".age" ;; esac
  for f in "tombola_${cts}.sql.gz${src_ext}" "globals_${cts}.sql.gz${src_ext}" "backend_data_${cts}.tar.gz${src_ext}"; do
    printf '%s\n' "$remote_files" | grep -qx "$f" || problem "Incomplete set, missing on source: $f"
  done
fi
# A plaintext set newer than the newest encrypted one means the source regressed to plaintext.
if [ "$REQUIRE_ENCRYPTED_SOURCE" = 1 ] && [ -n "$newest_any" ] && [ "$newest_any" != "$newest_name" ] \
  && [ -z "${newest_any##*.sql.gz}" ]; then
  problem "Newest source set is plaintext ($newest_any; REQUIRE_ENCRYPTED_SOURCE=1)."
fi

# Nothing but .age may live in the archive (e.g. a manual plaintext copy dropped in by hand).
# Only backup-named files count; dotfiles or notes are ignored.
archive_plain="$(find "$DEST/daily" "$DEST/weekly" "$DEST/monthly" -type f \
  \( -name 'tombola_*' -o -name 'globals_*' -o -name 'backend_data_*' \) ! -name '*.age' ! -name '*.tmp' -print)"
if [ -n "$archive_plain" ]; then
  printf '%s\n' "$archive_plain" | sed 's/^/PLAINTEXT BACKUP: unencrypted file in the archive: /' >&2
  problem "Unencrypted backup files in the archive (see above)."
fi

[ "$problems" -eq 0 ] || false

[ -z "${HC_PING_URL:-}" ] || curl -fsS -m 10 "$HC_PING_URL" >/dev/null
echo "✅ Pulled, encrypted and rotated (newest: tombola_${cts})."
