#!/usr/bin/env bash
# Automated production Postgres backup for AdventskalenderTombola (AT-202).
#
# Dumps the `db` service's database via `docker exec pg_dump`, gzips it,
# writes it to DB_BACKUP_DIR, and prunes dumps older than DB_BACKUP_RETENTION_DAYS.
# Intended to run on the deploy host on a schedule (see the systemd timer in
# the private operations documentation), but works standalone too:
#
#   DB_BACKUP_DIR=/tmp/backups ./backup_db.sh
#
# Encryption at rest (AT-209): with BACKUP_AGE_RECIPIENT set, every artifact is piped through
# `age -r <recipient>` before it touches the disk (files get a `.age` suffix). Only the PUBLIC
# key lives on this host; the private key stays with the operator (see backup.md).
#   BACKUP_ENCRYPTION=auto      (default) encrypt if BACKUP_AGE_RECIPIENT is set, else plaintext + warning
#   BACKUP_ENCRYPTION=required  fail (exit 1, nothing written) unless encryption is possible
#   BACKUP_ENCRYPTION=off       explicit opt-out: plaintext
#   BACKUP_ENCRYPTION_FAIL_CLOSED=1  production (#913): `auto` becomes `required` and `off` is refused.
#                               Set by the systemd unit (ExecStart) and by deploy.sh for production.
# The mode is case-insensitive. BACKUP_* keys in Backend/.env are ignored, so that file can never
# weaken what the caller set.
# Greppable output: every encryption-related abort starts with "BACKUP ENCRYPTION ERROR", every
# plaintext run prints one stderr line starting with "PLAINTEXT BACKUP".
# If encryption is active but `age` or the recipient is unusable, the run aborts before any
# dump is written — it never silently falls back to plaintext.
#
# Reads Postgres credentials from Backend/.env (written by .github/deploy.yml.template),
# or from the environment. POSTGRES_PASSWORD is required: without it the run aborts and writes nothing.
set -euo pipefail

# Dumps hold personal data and role hashes: group-readable at most (the pull user), never world.
umask 027

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="$APP_DIR/Backend/.env"

if [ -f "$ENV_FILE" ]; then
  # Read as plain KEY=VALUE lines instead of `source`-ing the file: this
  # file's `$` characters are escaped as `$$` specifically for docker
  # compose's env_file parser (deploy.yml's `sed -i 's/\$/\$\$/g'`) — bash
  # `source`/`.` would instead expand `$$` as the shell's own PID, silently
  # corrupting any secret that contains a literal `$` (e.g. POSTGRES_PASSWORD).
  while IFS='=' read -r key value; do
    case "$key" in '' | '#'*) continue ;; esac
    # Encryption settings come only from the caller (systemd unit / deploy.sh), never from the app's
    # .env (#913): otherwise a stray BACKUP_ENCRYPTION=off there would override the fail-closed unit.
    case "$key" in BACKUP_*) echo "Ignoring $key from $ENV_FILE (backup settings come from the caller)." >&2; continue ;; esac
    value="${value//\$\$/\$}"
    export "$key=$value"
  done < "$ENV_FILE"
fi

POSTGRES_USER="${POSTGRES_USER:-tombola}"
POSTGRES_PASSWORD="${POSTGRES_PASSWORD:?POSTGRES_PASSWORD must be set (App/Backend/.env or environment)}"
POSTGRES_DB="${POSTGRES_DB:-tombola}"
CONTAINER_NAME="${DB_CONTAINER_NAME:-advent-db}"
DB_BACKUP_DIR="${DB_BACKUP_DIR:-/var/backups/adventskalender-tombola}"
DB_BACKUP_RETENTION_DAYS="${DB_BACKUP_RETENTION_DAYS:-14}"
BACKUP_ENCRYPTION="${BACKUP_ENCRYPTION:-auto}"
BACKUP_ENCRYPTION="${BACKUP_ENCRYPTION,,}"
BACKUP_AGE_RECIPIENT="${BACKUP_AGE_RECIPIENT:-}"

if [ "${BACKUP_ENCRYPTION_FAIL_CLOSED:-0}" = 1 ]; then
  case "$BACKUP_ENCRYPTION" in
    auto)
      echo "BACKUP_ENCRYPTION_FAIL_CLOSED=1: treating BACKUP_ENCRYPTION=auto as required." >&2
      BACKUP_ENCRYPTION=required ;;
    off)
      echo "BACKUP ENCRYPTION ERROR: BACKUP_ENCRYPTION=off is refused under BACKUP_ENCRYPTION_FAIL_CLOSED=1 (production) — aborting, nothing written." >&2
      exit 1 ;;
  esac
fi

# Decide on encryption before anything is written (fail closed).
encrypt=0
case "$BACKUP_ENCRYPTION" in
  off)
    echo "PLAINTEXT BACKUP: BACKUP_ENCRYPTION=off — writing unencrypted dumps (personal data!)." >&2
    ;;
  auto | required)
    if [ -n "$BACKUP_AGE_RECIPIENT" ]; then
      encrypt=1
    elif [ "$BACKUP_ENCRYPTION" = required ]; then
      echo "BACKUP ENCRYPTION ERROR: BACKUP_ENCRYPTION=required but BACKUP_AGE_RECIPIENT is not set (expected in /etc/tombola/db-backup.env on the production host) — aborting, nothing written." >&2
      exit 1
    else
      echo "PLAINTEXT BACKUP: BACKUP_AGE_RECIPIENT not set — writing unencrypted dumps (personal data!). Set it, or BACKUP_ENCRYPTION=required to fail instead." >&2
    fi
    ;;
  *)
    echo "BACKUP ENCRYPTION ERROR: invalid BACKUP_ENCRYPTION='$BACKUP_ENCRYPTION' (use auto|required|off) — aborting." >&2
    exit 1
    ;;
esac
if [ "$encrypt" = 1 ]; then
  if ! command -v age >/dev/null 2>&1; then
    echo "BACKUP ENCRYPTION ERROR: encryption is enabled but 'age' is not installed (apt install age) — aborting." >&2
    exit 1
  fi
  # Reject a malformed recipient now instead of after a 1 GB dump.
  if ! age -r "$BACKUP_AGE_RECIPIENT" </dev/null >/dev/null 2>&1; then
    echo "BACKUP ENCRYPTION ERROR: BACKUP_AGE_RECIPIENT is not a valid age recipient — aborting." >&2
    exit 1
  fi
  ext=".age"
else
  ext=""
fi

# Reads stdin, writes stdout: encrypted with the public recipient, or passed through.
finish_stream() {
  if [ "$encrypt" = 1 ]; then age -r "$BACKUP_AGE_RECIPIENT"; else cat; fi
}

# Plaintext archives are integrity-checked here. Ciphertext cannot be (no private key on this
# host): it is checked for the age header, and the home-server restore test proves decryptability.
verify_artifact() { # <file> <gz|tgz>
  [ -s "$1" ] || return 1
  if [ "$encrypt" = 1 ]; then
    [ "$(head -c 21 "$1")" = "age-encryption.org/v1" ]
  else
    gzip -t "$1"
  fi
}

timestamp="$(date -u +%Y%m%d_%H%M%S)"
dump_file="$DB_BACKUP_DIR/tombola_${timestamp}.sql.gz${ext}"
globals_file="$DB_BACKUP_DIR/globals_${timestamp}.sql.gz${ext}"
data_file="$DB_BACKUP_DIR/backend_data_${timestamp}.tar.gz${ext}"

mkdir -p "$DB_BACKUP_DIR"

# A failed step must not leave a half set behind (the pull rejects it, but it would sit on disk).
# All three artifacts are written as *.partial and renamed together only once the whole set is
# verified, so the pull never sees a torso. A failure after the rename (stray plaintext check) keeps
# the finished, verified set.
set_published=0
cleanup_partial() {
  if [ "$?" -ne 0 ]; then
    rm -f "$DB_BACKUP_DIR"/*_"${timestamp}".*.partial
    [ "$set_published" = 1 ] || rm -f "$dump_file" "$globals_file" "$data_file"
  fi
}
trap cleanup_partial EXIT

if ! docker ps --format '{{.Names}}' | grep -qx "$CONTAINER_NAME"; then
  echo "❌ Container '$CONTAINER_NAME' is not running — aborting backup." >&2
  exit 1
fi

echo "🔍 Backing up database '$POSTGRES_DB' from container '$CONTAINER_NAME' to $dump_file (encrypted: $([ "$encrypt" = 1 ] && echo yes || echo NO))..."

if ! docker exec -e PGPASSWORD="$POSTGRES_PASSWORD" "$CONTAINER_NAME" \
  pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB" | gzip | finish_stream > "$dump_file.partial"; then
  echo "❌ pg_dump failed." >&2
  exit 1
fi

# A pg_dump failure mid-stream can still leave a small-but-nonempty gzip file
# (e.g. just the header) behind — verify the archive is actually intact before
# trusting it as a restorable backup.
if ! verify_artifact "$dump_file.partial" gz; then
  echo "❌ Backup file failed integrity check: $dump_file" >&2
  exit 1
fi
echo "✅ Database dump written ($(du -h "$dump_file.partial" | cut -f1))"

# Roles (e.g. the restricted super_admin_app role) are not part of a single-database
# pg_dump; without them a restore on a fresh host fails on every GRANT/OWNER.
if ! docker exec -e PGPASSWORD="$POSTGRES_PASSWORD" "$CONTAINER_NAME" \
  pg_dumpall -U "$POSTGRES_USER" --globals-only | gzip | finish_stream > "$globals_file.partial" \
  || ! verify_artifact "$globals_file.partial" gz; then
  echo "❌ Globals dump failed." >&2
  exit 1
fi

# Uploaded files (donator logos, exports) live in the backend_data volume.
BACKEND_DATA_VOLUME="${BACKEND_DATA_VOLUME:-app_backend_data}"
# docker run -v would silently create an empty volume under a wrong name.
if ! docker volume inspect "$BACKEND_DATA_VOLUME" >/dev/null 2>&1; then
  echo "❌ Volume '$BACKEND_DATA_VOLUME' not found (set BACKEND_DATA_VOLUME)." >&2
  exit 1
fi
if ! docker run --rm -v "$BACKEND_DATA_VOLUME":/data:ro alpine \
  tar -C /data -czf - . | finish_stream > "$data_file.partial" || ! verify_artifact "$data_file.partial" tgz; then
  echo "❌ backend_data archive failed." >&2
  exit 1
fi

# Assertion before publishing (#913): an encrypted set must consist of three .age files with the age
# header. Belt-and-braces against a future code path that writes around finish_stream().
if [ "$encrypt" = 1 ]; then
  for f in "$dump_file" "$globals_file" "$data_file"; do
    case "$f" in *.age) ;; *) echo "BACKUP ENCRYPTION ERROR: $f lacks the .age suffix." >&2; exit 1 ;; esac
    [ "$(head -c 21 "$f.partial")" = "age-encryption.org/v1" ] || { echo "BACKUP ENCRYPTION ERROR: $f is not an age file." >&2; exit 1; }
  done
fi
# Publish order matters: the pull finds a set by its tombola_ dump, so the dump is renamed LAST.
# Whoever sees the dump also sees the globals and uploads of the same run.
for f in "$globals_file" "$data_file" "$dump_file"; do mv "$f.partial" "$f"; done
set_published=1
echo "✅ Backup set written: $dump_file, $globals_file, $data_file"

# Nothing of this run may sit next to the encrypted set in the clear. If something did (a bug or
# another writer), remove that plaintext, keep the verified .age set and fail loudly.
if [ "$encrypt" = 1 ]; then
  stray="$(find "$DB_BACKUP_DIR" -maxdepth 1 -type f -name "*_${timestamp}.*" ! -name '*.age' ! -name '*.partial' -print)"
  if [ -n "$stray" ]; then
    echo "BACKUP ENCRYPTION ERROR: unencrypted files for this run, removing them (the .age set is kept): $stray" >&2
    printf '%s\n' "$stray" | while IFS= read -r f; do shred -u "$f" 2>/dev/null || rm -f "$f"; done
    exit 1
  fi
fi

echo "🔍 Pruning backups older than $DB_BACKUP_RETENTION_DAYS days in $DB_BACKUP_DIR..."
find "$DB_BACKUP_DIR" \( -name 'tombola_*.sql.gz' -o -name 'globals_*.sql.gz' -o -name 'backend_data_*.tar.gz' \
  -o -name 'tombola_*.sql.gz.age' -o -name 'globals_*.sql.gz.age' -o -name 'backend_data_*.tar.gz.age' \) \
  -type f -mtime "+$DB_BACKUP_RETENTION_DAYS" -print -delete

echo "✅ Backup complete."
