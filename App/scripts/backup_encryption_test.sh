#!/usr/bin/env bash
# Tests for backup encryption (AT-209, #913): backup_db.sh, restore_db.sh, pull_backups.sh, check_backups.sh
# and the deploy.sh backup step against a stubbed `docker`, with a real `age`. No docker/systemd needed.
# Skips (exit 0) if age/age-keygen are not installed, unless REQUIRE_AGE=1 (CI) makes that a failure.
#   ./backup_encryption_test.sh
set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
SCRIPTS="$PWD"
if ! command -v age >/dev/null || ! command -v age-keygen >/dev/null; then
  [ "${REQUIRE_AGE:-0}" = 1 ] && { echo "FAIL: age not installed (REQUIRE_AGE=1)"; exit 1; }
  echo "SKIP: age not installed"; exit 0
fi

T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
mkdir -p "$T/bin" "$T/data"
echo "uploaded" > "$T/data/logo.txt"
fails=0
ok() { echo "ok   - $1"; }
nok() { echo "FAIL - $1"; fails=$((fails + 1)); }
check() { if "${@:2}"; then ok "$1"; else nok "$1"; fi; }

# Stub docker: fake container with fixed SQL; psql input is captured to $T/psql_in.
cat > "$T/bin/docker" <<'STUB'
#!/usr/bin/env bash
case "$1" in
  ps) echo advent-db ;;
  volume) exit 0 ;;
  inspect)
    case "$*" in
      *State.Running*) echo true ;;
      *.Name*) echo /advent-db ;;
      *Labels*) echo stubproject ;;
    esac ;;
  run)
    # STUB_DROP_PLAIN=<dir>: simulate a buggy writer that leaves the dump in the clear next to the set.
    if [ -n "${STUB_DROP_PLAIN:-}" ]; then
      for p in "$STUB_DROP_PLAIN"/tombola_*.age.partial; do [ -e "$p" ] && echo plain > "${p%.age.partial}"; done
    fi
    tar -C "$STUB_DATA" -czf - . ;;
  exec)
    all="$*"
    case "$all" in
      *pg_dumpall*) echo "CREATE ROLE x;" ;;
      *pg_dump*) [ -z "${STUB_FAIL_DUMP:-}" ] || exit 3; echo "INSERT INTO donor VALUES ('Erika Mustermann','erika@example.org');" ;;
      *"psql -U"*" -d tombola"*) cat >> "$STUB_OUT/psql_in" ;;
      *) : ;;
    esac ;;
esac
STUB
chmod +x "$T/bin/docker"
export PATH="$T/bin:$PATH" STUB_DATA="$T/data" STUB_OUT="$T"
age-keygen -o "$T/id.key" >/dev/null 2>&1
RECIP="$(age-keygen -y "$T/id.key")"
age-keygen -o "$T/other.key" >/dev/null 2>&1
export POSTGRES_PASSWORD=x   # no Backend/.env in a clean checkout; harmless otherwise

run_backup() { DB_BACKUP_DIR="$1" "$SCRIPTS/backup_db.sh" >"$T/out.log" 2>"$T/err.log"; }
count() { find "$1" -type f "${@:2}" 2>/dev/null | wc -l; }

# 1. Encrypted run: .age only, no plaintext PII on disk, set is complete.
D1="$T/b1"
BACKUP_AGE_RECIPIENT="$RECIP" run_backup "$D1"; rc=$?
check "encrypted backup exits 0" test $rc -eq 0
check "three .age files written" test "$(count "$D1" -name '*.age')" -eq 3
check "no plaintext/partial artifacts" test "$(count "$D1" ! -name '*.age')" -eq 0
check "dump does not contain PII in clear" bash -c "! cat $D1/tombola_*.age | grep -aq Mustermann"
check "encrypted run prints no PLAINTEXT BACKUP line" bash -c "! grep -q PLAINTEXT $T/out.log $T/err.log"
dump="$(ls "$D1"/tombola_*.sql.gz.age)"

# 2. Roundtrip with the right key; wrong key fails.
check "decrypts with right key" bash -c "age -d -i $T/id.key $dump | gunzip | grep -q Mustermann"
check "wrong key is rejected" bash -c "! age -d -i $T/other.key $dump >/dev/null 2>&1"

# 3. Fail closed.
D2="$T/b2"
BACKUP_ENCRYPTION=required run_backup "$D2"; check "required without recipient fails" test $? -ne 0
check "required without recipient wrote nothing" test "$(count "$D2")" -eq 0
check "required without recipient prints greppable error on stderr" grep -q '^BACKUP ENCRYPTION ERROR' "$T/err.log"
BACKUP_AGE_RECIPIENT="not-a-recipient" run_backup "$D2"; check "invalid recipient fails" test $? -ne 0
check "invalid recipient wrote nothing" test "$(count "$D2")" -eq 0
mkdir "$T/noage"; for c in bash gzip head cat date du cut grep mkdir mv rm find ls tar; do ln -s "$(command -v $c)" "$T/noage/$c"; done
ln -s "$T/bin/docker" "$T/noage/docker"
PATH="$T/noage" BACKUP_AGE_RECIPIENT="$RECIP" run_backup "$D2"; check "missing age binary fails" test $? -ne 0
check "missing age binary wrote nothing" test "$(count "$D2")" -eq 0
BACKUP_AGE_RECIPIENT="$RECIP" STUB_FAIL_DUMP=1 run_backup "$D2"; check "failing pg_dump fails" test $? -ne 0
check "failing pg_dump leaves no files" test "$(count "$D2")" -eq 0
BACKUP_ENCRYPTION=bogus run_backup "$D2"; check "invalid mode fails" test $? -ne 0
check "invalid mode error is greppable" grep -q '^BACKUP ENCRYPTION ERROR' "$T/err.log"
D2b="$T/b2b"
BACKUP_ENCRYPTION=REQUIRED BACKUP_AGE_RECIPIENT="$RECIP" run_backup "$D2b"
check "mode is case-insensitive (REQUIRED encrypts)" test "$(count "$D2b" -name '*.age')" -eq 3

# 3b. A stray plaintext file of this run: removed, the verified .age set is kept, run fails.
D2c="$T/b2c"
STUB_DROP_PLAIN="$D2c" BACKUP_AGE_RECIPIENT="$RECIP" run_backup "$D2c"; check "stray plaintext fails the run" test $? -ne 0
check "stray plaintext reported" grep -q '^BACKUP ENCRYPTION ERROR: unencrypted files' "$T/err.log"
check "stray plaintext removed" test "$(count "$D2c" ! -name '*.age')" -eq 0
check "verified .age set kept despite the stray" test "$(count "$D2c" -name '*.age')" -eq 3

# 4. Explicit opt-out and auto mode still produce restorable plaintext (existing wiring).
D3="$T/b3"
BACKUP_ENCRYPTION=off BACKUP_AGE_RECIPIENT="$RECIP" run_backup "$D3"
check "off writes plaintext .sql.gz" test -n "$(ls "$D3"/tombola_*.sql.gz 2>/dev/null)"
D4="$T/b4"; run_backup "$D4"
check "auto without recipient writes plaintext + warns" bash -c "ls $D4/tombola_*.sql.gz >/dev/null && grep -q PLAINTEXT $T/err.log"
check "plaintext warning is exactly one stderr line starting with PLAINTEXT BACKUP" \
  test "$(grep -c '^PLAINTEXT BACKUP' "$T/err.log")" -eq 1
check "plaintext warning is not on stdout" bash -c "! grep -q PLAINTEXT $T/out.log"

# 4b. Fail-closed marker (#913): `auto` is upgraded to `required`, `off` is refused.
D5="$T/b5"
BACKUP_ENCRYPTION_FAIL_CLOSED=1 run_backup "$D5"; check "fail-closed + auto without recipient fails" test $? -ne 0
check "fail-closed + auto without recipient wrote nothing" test "$(count "$D5")" -eq 0
check "fail-closed abort is greppable" grep -q '^BACKUP ENCRYPTION ERROR' "$T/err.log"
BACKUP_ENCRYPTION_FAIL_CLOSED=1 BACKUP_AGE_RECIPIENT="$RECIP" run_backup "$D5"
check "fail-closed + recipient writes three .age files" test "$(count "$D5" -name '*.age')" -eq 3
D6="$T/b6"
BACKUP_ENCRYPTION_FAIL_CLOSED=1 BACKUP_ENCRYPTION=off run_backup "$D6"; check "fail-closed + off is refused" test $? -ne 0
check "fail-closed + off wrote nothing" test "$(count "$D6")" -eq 0
check "fail-closed + off error is greppable" grep -q '^BACKUP ENCRYPTION ERROR' "$T/err.log"

# 4d. Backend/.env cannot weaken the caller's settings (BACKUP_* keys there are ignored).
mkdir -p "$T/app/scripts" "$T/app/Backend"
cp "$SCRIPTS/backup_db.sh" "$T/app/scripts/"
printf 'POSTGRES_PASSWORD=x\nBACKUP_ENCRYPTION=off\nBACKUP_ENCRYPTION_FAIL_CLOSED=0\nBACKUP_AGE_RECIPIENT=bogus\n' > "$T/app/Backend/.env"
D8="$T/b8"
BACKUP_ENCRYPTION_FAIL_CLOSED=1 DB_BACKUP_DIR="$D8" "$T/app/scripts/backup_db.sh" >/dev/null 2>"$T/err.log"
check ".env with off/FAIL_CLOSED=0 cannot bypass fail-closed" test $? -ne 0
check ".env bypass attempt wrote nothing" test "$(count "$D8")" -eq 0
BACKUP_ENCRYPTION_FAIL_CLOSED=1 BACKUP_AGE_RECIPIENT="$RECIP" DB_BACKUP_DIR="$D8" "$T/app/scripts/backup_db.sh" >/dev/null 2>&1
check ".env cannot replace the caller's recipient" test "$(count "$D8" -name '*.age')" -eq 3

# 4c. The production unit is fail closed, also against an env file that says `auto`.
UNIT="$SCRIPTS/systemd/tombola-db-backup.service"
check "unit sets BACKUP_ENCRYPTION=required" grep -qx 'Environment=BACKUP_ENCRYPTION=required' "$UNIT"
check "unit passes the fail-closed marker on the command line" \
  grep -q '^ExecStart=/usr/bin/env BACKUP_ENCRYPTION_FAIL_CLOSED=1 .*/backup_db.sh$' "$UNIT"
# Emulate systemd: Environment= first, then EnvironmentFile= overrides it, then ExecStart.
unit_env="$(sed -n 's/^Environment=//p' "$UNIT")"
exec_args="$(sed -n 's/^ExecStart=\/usr\/bin\/env //p' "$UNIT" | sed 's| /.*backup_db.sh$||')"
D7="$T/b7"
env $unit_env BACKUP_ENCRYPTION=auto $exec_args DB_BACKUP_DIR="$D7" "$SCRIPTS/backup_db.sh" >/dev/null 2>"$T/err.log"
check "unit + env file with BACKUP_ENCRYPTION=auto and no recipient fails" test $? -ne 0
check "unit + env file with auto wrote nothing" test "$(count "$D7")" -eq 0
env $unit_env $exec_args DB_BACKUP_DIR="$D7" BACKUP_AGE_RECIPIENT="$RECIP" "$SCRIPTS/backup_db.sh" >/dev/null 2>&1
check "unit + env file with recipient writes .age only" \
  bash -c "test \"\$(find $D7 -type f -name '*.age' | wc -l)\" -eq 3 && test \"\$(find $D7 -type f ! -name '*.age' | wc -l)\" -eq 0"

check "unit has an OnFailure alert" grep -qx 'OnFailure=tombola-db-backup-alert@%n.service' "$UNIT"
check "alert template exists" test -f "$SCRIPTS/systemd/tombola-db-backup-alert@.service"

# 4e. deploy.sh backup: production is fail closed, test may stay on auto.
cat > "$T/bin/fakecompose" <<'STUB'
#!/usr/bin/env bash
[ "$1" = ps ] && echo stubcid
STUB
chmod +x "$T/bin/fakecompose"
deploy_backup() { COMPOSE="$T/bin/fakecompose" DEPLOY_BACKUP_DIR="$1" "$SCRIPTS/deploy/deploy.sh" backup >"$T/dep.log" 2>&1; }
D9="$T/b9"
DEPLOY_ENV=production deploy_backup "$D9"; check "production deploy without recipient fails" test $? -ne 0
check "production deploy without recipient wrote nothing" test "$(count "$D9")" -eq 0
check "production deploy error is greppable" grep -q 'BACKUP ENCRYPTION ERROR' "$T/dep.log"
DEPLOY_ENV=production BACKUP_ENCRYPTION=off BACKUP_AGE_RECIPIENT="$RECIP" deploy_backup "$D9"
check "production deploy refuses BACKUP_ENCRYPTION=off" test $? -ne 0
check "production deploy with off wrote nothing" test "$(count "$D9")" -eq 0
DEPLOY_ENV=production BACKUP_ENCRYPTION=auto BACKUP_AGE_RECIPIENT="$RECIP" deploy_backup "$D9"
check "production deploy with recipient writes .age only" \
  bash -c "test \"\$(find $D9 -type f -name '*.age' | wc -l)\" -eq 3 && test \"\$(find $D9 -type f ! -name '*.age' | wc -l)\" -eq 0"
D10="$T/b10"
DEPLOY_ENV=test deploy_backup "$D10"; check "test deploy without recipient still works (auto)" test $? -eq 0

# 5. restore_db.sh: encrypted and plaintext, missing key.
restore() { printf 'tombola\n' | "$SCRIPTS/restore_db.sh" "$1" >"$T/rout.log" 2>&1; }
: > "$T/psql_in"; AGE_IDENTITY="$T/id.key" restore "$dump"
check "restore of encrypted dump pipes SQL" grep -q Mustermann "$T/psql_in"
check "restore warns about the retention run" grep -q 'RETENTION_EXECUTE=false' "$T/rout.log"
: > "$T/psql_in"; restore "$dump"; check "restore without AGE_IDENTITY fails" test $? -ne 0
check "restore without key sends nothing" test ! -s "$T/psql_in"
: > "$T/psql_in"; AGE_IDENTITY="$T/other.key" restore "$dump"; check "restore with wrong key fails" test $? -ne 0
check "wrong key aborts before DROP" bash -c "! grep -q 'Dropping' $T/rout.log"
: > "$T/psql_in"; restore "$(ls "$D3"/tombola_*.sql.gz)"; check "restore of plaintext dump still works" grep -q Mustermann "$T/psql_in"

# 5b. No built-in database password (#1141): without POSTGRES_PASSWORD every script aborts before it
# touches docker. Run from a copy without Backend/.env, so a developer's .env cannot mask it.
NP="$T/nopw"; mkdir -p "$NP/scripts" "$NP/bin"
cp -r "$SCRIPTS/backup_db.sh" "$SCRIPTS/restore_db.sh" "$SCRIPTS/ops" "$NP/scripts/"
printf '#!/usr/bin/env bash\necho "$*" >> "%s/calls"\n' "$NP" > "$NP/bin/docker"; chmod +x "$NP/bin/docker"
gzip -c </dev/null > "$NP/dump.sql.gz"
for pw in unset blank; do
  if [ "$pw" = unset ]; then pw_env=(env -u POSTGRES_PASSWORD); else pw_env=(env POSTGRES_PASSWORD=); fi
  for cmd in "backup_db.sh" "restore_db.sh $NP/dump.sql.gz" "ops/rowcounts.sh" "ops/export_for_migration.sh $NP/out"; do
    rm -f "$NP/calls"; read -r -a argv <<< "$cmd"
    # The public export omits the migration scripts (ops/rowcounts.sh, ops/export_for_migration.sh, ...): nothing to test there.
    [ -e "$SCRIPTS/${argv[0]}" ] || { echo "skip - ${argv[0]} is not part of this checkout"; continue; }
    printf 'tombola\n' | "${pw_env[@]}" PATH="$NP/bin:$PATH" DB_BACKUP_DIR="$NP/bk" "$NP/scripts/${argv[0]}" "${argv[@]:1}" >/dev/null 2>"$T/err.log"
    check "${argv[0]} fails without POSTGRES_PASSWORD ($pw)" test "${PIPESTATUS[1]}" -ne 0
    check "${argv[0]} names the missing variable ($pw)" grep -q 'POSTGRES_PASSWORD' "$T/err.log"
    check "${argv[0]} never calls docker without it ($pw)" test ! -e "$NP/calls"
  done
done
check "nothing written without POSTGRES_PASSWORD" bash -c "test ! -e $NP/bk && test ! -e $NP/out"

# 5c. restore_test.sh starts its throwaway Postgres with a random password, never on the command line.
mkdir -p "$NP/dest/daily"; touch "$NP/dest/daily/tombola_1.sql.gz.age" "$NP/dest/daily/globals_1.sql.gz.age"
cat > "$NP/bin/docker" <<STUB
#!/usr/bin/env bash
if [ "\$1" = run ]; then echo "\$*" >> "$NP/run_args"; echo "\$POSTGRES_PASSWORD" >> "$NP/run_pw"; exit 1; fi
STUB
for _ in 1 2; do
  env -u POSTGRES_PASSWORD PATH="$NP/bin:$PATH" AGE_IDENTITY=x BACKUP_DEST="$NP/dest" "$NP/scripts/ops/restore_test.sh" >/dev/null 2>&1
done
check "restore_test.sh passes the password by name only" bash -c "grep -q -- '-e POSTGRES_PASSWORD ' $NP/run_args && ! grep -q 'POSTGRES_PASSWORD=' $NP/run_args"
check "restore_test.sh uses a fresh 48-digit password per run" \
  bash -c "test \"\$(grep -cE '^[0-9a-f]{48}\$' $NP/run_pw)\" -eq 2 && test \"\$(sort -u $NP/run_pw | wc -l)\" -eq 2"

# 6. pull_backups.sh archives encrypted sources unchanged (no double encryption) and flags plaintext.

BACKUP_DEST="$T/home" PULL_SOURCE="$D1" AGE_RECIPIENT="$RECIP" "$SCRIPTS/ops/pull_backups.sh" >"$T/pull.log" 2>&1
check "pull of encrypted source succeeds" test $? -eq 0
check "archived under the same name" test "$(count "$T/home/daily" -name '*.sql.gz.age')" -eq 2
check "pull of encrypted source prints no PLAINTEXT warning" bash -c "! grep -q PLAINTEXT $T/pull.log"
check "archive is single-layer (decrypts straight to gzip)" bash -c "age -d -i $T/id.key $T/home/daily/tombola_*.sql.gz.age | gunzip | grep -q Mustermann"
# Default (REQUIRE_ENCRYPTED_SOURCE=1): a plaintext-only source fails.
BACKUP_DEST="$T/home3" PULL_SOURCE="$D4" AGE_RECIPIENT="$RECIP" "$SCRIPTS/ops/pull_backups.sh" >"$T/pull3.log" 2>&1
check "default pull rejects a plaintext-only source" test $? -ne 0
check "plaintext-only rejection names the reason" grep -q 'No encrypted tombola_' "$T/pull3.log"
check "plaintext-only source is still archived (3 files, nothing lost)" test "$(count "$T/home3/daily" -name '*.age')" -eq 3
check "plaintext-only source is archived encrypted" \
  bash -c "age -d -i $T/id.key $T/home3/daily/tombola_*.sql.gz.age | gunzip | grep -q Mustermann"
check "plaintext-only source leaves no plaintext in the archive" test "$(count "$T/home3" -path '*/daily/*' ! -name '*.age')" -eq 0
# Regression: an older .age set plus a NEWER plaintext set fails, but both are archived.
REG="$T/regress"; mkdir -p "$REG"; cp "$D1"/* "$REG"/
for f in "$REG"/*.age; do b="$(basename "$f")"; mv "$f" "$REG/$(echo "$b" | sed -E 's/_[0-9]{8}_[0-9]{6}\./_'"$(date -u -d '-1 hour' +%Y%m%d_%H%M%S)"'./')"; done
cp "$D4"/* "$REG"/
BACKUP_DEST="$T/home5" PULL_SOURCE="$REG" AGE_RECIPIENT="$RECIP" "$SCRIPTS/ops/pull_backups.sh" >"$T/pull5.log" 2>&1
check "newer plaintext set after an .age set fails the pull" test $? -ne 0
check "regression is named" grep -q 'Newest source set is plaintext' "$T/pull5.log"
check "regression run still archived both sets" test "$(count "$T/home5/daily" -name '*.age')" -eq 6
# Mixed source (old plaintext history + new .age set): history is still pulled and encrypted.
SRC="$T/mixed"; mkdir -p "$SRC"; cp "$D4"/* "$SRC"/
for f in "$SRC"/*; do touch -d '2 days ago' "$f"; done
cp "$D1"/* "$SRC"/
# The plaintext set must be older by name too: rename it to an earlier timestamp.
for f in "$SRC"/*.gz; do b="$(basename "$f")"; mv "$f" "$SRC/$(echo "$b" | sed -E 's/_[0-9]{8}_[0-9]{6}\./_20000101_000000./')"; done
BACKUP_DEST="$T/home4" PULL_SOURCE="$SRC" AGE_RECIPIENT="$RECIP" "$SCRIPTS/ops/pull_backups.sh" >"$T/pull4.log" 2>&1
check "default pull of mixed source succeeds" test $? -eq 0
check "old plaintext history is archived encrypted" \
  bash -c "age -d -i $T/id.key $T/home4/daily/tombola_20000101_000000.sql.gz.age | gunzip | grep -q Mustermann"
check "old plaintext history warns PLAINTEXT BACKUP per file" test "$(grep -c '^PLAINTEXT BACKUP: source delivered' "$T/pull4.log")" -eq 3
# Opt-out (transition): plaintext-only source still works with a warning.
BACKUP_DEST="$T/home2" REQUIRE_ENCRYPTED_SOURCE=0 PULL_SOURCE="$D4" AGE_RECIPIENT="$RECIP" "$SCRIPTS/ops/pull_backups.sh" >"$T/pull2.log" 2>&1
check "opt-out pull of plaintext source succeeds" test $? -eq 0
check "pull of plaintext source still encrypts" bash -c "age -d -i $T/id.key $T/home2/daily/tombola_*.sql.gz.age | gunzip | grep -q Mustermann"
check "pull of plaintext source warns PLAINTEXT BACKUP per file" test "$(grep -c '^PLAINTEXT BACKUP: source delivered' "$T/pull2.log")" -eq 3
check "home archive holds no plaintext" test "$(count "$T/home2" -path '*/daily/*' ! -name '*.age')" -eq 0
echo "manual copy" > "$T/home2/weekly/tombola_manual.sql.gz"
BACKUP_DEST="$T/home2" REQUIRE_ENCRYPTED_SOURCE=0 PULL_SOURCE="$D4" AGE_RECIPIENT="$RECIP" "$SCRIPTS/ops/pull_backups.sh" >"$T/pull2.log" 2>&1
check "plaintext file in the home archive fails the pull" test $? -ne 0
check "plaintext file in the home archive is flagged" grep -q '^PLAINTEXT BACKUP: unencrypted file in the archive' "$T/pull2.log"
rm "$T/home2/weekly/tombola_manual.sql.gz"; echo notes > "$T/home2/weekly/.DS_Store"; echo x > "$T/home2/weekly/README.txt"
BACKUP_DEST="$T/home2" REQUIRE_ENCRYPTED_SOURCE=0 PULL_SOURCE="$D4" AGE_RECIPIENT="$RECIP" "$SCRIPTS/ops/pull_backups.sh" >"$T/pull2.log" 2>&1
check "dotfiles/notes in the archive do not fail the pull" test $? -eq 0
check "dump is published last (pull sees complete sets only)" \
  grep -q 'for f in "$globals_file" "$data_file" "$dump_file"; do mv' "$SCRIPTS/backup_db.sh"

# 7. ops/check_backups.sh: age, completeness and encryption of the sets in the backup directory.
CHECK="$SCRIPTS/ops/check_backups.sh"
C="$T/check"
check_run() { DB_BACKUP_DIR="$C" "$CHECK" >"$T/chk.log" 2>&1; }
# A clean directory with one encrypted set whose name says it is <n> minutes old.
fresh_set() {
  rm -rf "$C"; mkdir -p "$C"; local f ts
  ts="$(date -u -d "@$(($(date +%s) - $1 * 60))" +%Y%m%d_%H%M%S)"
  for f in "$D1"/*.age; do cp "$f" "$C/$(basename "$f" | sed -E "s/_[0-9]{8}_[0-9]{6}\./_$ts./")"; done
}
expect_ok() { check_run; check "$1" test $? -eq 0; }
expect_fail() { check_run; check "$1" test $? -ne 0; check "$1: reason is named" grep -q "$2" "$T/chk.log"; } # <name> <pattern>

check "check_backups.sh is executable" test -x "$CHECK"
DB_BACKUP_DIR="$D1" "$CHECK" >"$T/chk.log" 2>&1; check "check passes on a set written by backup_db.sh" test $? -eq 0
fresh_set 1500; expect_ok "check passes at 25 h"
fresh_set 1600; expect_fail "check fails at 26 h 40 min" 'too old'
touch "$C"/*; expect_fail "check ignores the file time" 'too old'
BACKUP_MAX_AGE_HOURS=48 check_run; check "check honours BACKUP_MAX_AGE_HOURS" test $? -eq 0
BACKUP_MAX_AGE_HOURS=abc check_run; check "check rejects an invalid BACKUP_MAX_AGE_HOURS" test $? -ne 0
fresh_set -180; expect_fail "check fails on a set from the future" 'in the future'
for part in tombola globals backend_data; do
  fresh_set 60; rm "$C/${part}"_*
  check_run; check "check fails without the $part file" test $? -ne 0
done
fresh_set 60; : > "$(ls "$C"/globals_*)"; expect_fail "check fails on an empty file" 'not an age file'
fresh_set 60; gzip -c </dev/null > "$C/tombola_20000101_000000.sql.gz.age"; expect_fail "check fails on a mislabelled .age file" 'not an age file'
for name in tombola_20000101_000000.sql.gz globals_20000101_000000.sql.gz backend_data_20000101_000000.tar.gz \
  tombola_20000101_000000.sql.gz.partial copy.sql.gz dump.sql "old copies/tombola.SQL.GZ"; do
  fresh_set 60; mkdir -p "$(dirname "$C/$name")"; echo x > "$C/$name"
  expect_fail "check fails on unencrypted $name" '^PLAINTEXT BACKUP'
done
fresh_set 60; echo x > "$C/tombola_20000101_000000.sql.gz.age.partial"; echo x > "$C/README.txt"
expect_ok "check ignores an encrypted write in progress and unrelated files"
fresh_set 60; echo x > "$C/tombola_20000101_000000.sql.gz"; ln -s "$C" "$T/checklink"
DB_BACKUP_DIR="$T/checklink" "$CHECK" >"$T/chk.log" 2>&1
check "check finds unencrypted files behind a symlinked directory" grep -q '^PLAINTEXT BACKUP' "$T/chk.log"
rm -rf "$C"; expect_fail "check fails on a missing directory" 'not a readable directory'
mkdir -p "$C"; expect_fail "check fails on an empty directory" 'No encrypted'
DB_BACKUP_DIR="$D4" "$CHECK" >"$T/chk.log" 2>&1; check "check fails on a plaintext-only directory" test $? -ne 0
if [ "$(id -u)" -ne 0 ]; then
  fresh_set 60; mkdir "$C/locked"; chmod 000 "$C/locked"
  expect_fail "check fails on an unreadable subdirectory" 'could not be searched'; chmod 700 "$C/locked"
fi

# Monitor pings: success and failure; an unreachable monitor does not turn a good result into a failure.
printf '#!/usr/bin/env bash\necho "$*" >> "%s/pings"\nexit "${STUB_CURL_RC:-0}"\n' "$T" > "$T/bin/curl"; chmod +x "$T/bin/curl"
export HC_PING_URL=https://hc.invalid/x
fresh_set 60; : > "$T/pings"; check_run; check "check pings on success" grep -q 'hc.invalid/x$' "$T/pings"
STUB_CURL_RC=7 check_run; check "unreachable monitor keeps a good result" test $? -eq 0
fresh_set 2400; : > "$T/pings"; check_run; check "check pings /fail on failure" grep -q 'hc.invalid/x/fail$' "$T/pings"
unset HC_PING_URL; rm "$T/bin/curl"

# 7b. Units: every backup job has a failure hook whose template exists.
U="$SCRIPTS/systemd"
for pair in tombola-backup-check:tombola-db-backup-alert tombola-backup-pull:tombola-backup-archive-alert \
  tombola-restore-test:tombola-backup-archive-alert; do
  check "${pair%%:*} has a failure hook" grep -qx "OnFailure=${pair##*:}@%n.service" "$U/${pair%%:*}.service"
  check "${pair##*:} template exists" test -f "$U/${pair##*:}@.service"
done
# The command of every alert unit, as systemd runs it, with a stub for curl that prints the status.
printf '#!/bin/sh\nprintf %%s "$STUB_HTTP"\n' > "$T/bin/curl"; chmod +x "$T/bin/curl"
alert() { STUB_HTTP="$1" NTFY_URL="${2-https://ntfy.invalid/topic}" /bin/sh -c "$hook" >/dev/null 2>&1; }
for f in "$U"/tombola-*-alert@.service; do
  n="$(basename "$f" @.service)"
  hook="$(sed -n "s/^ExecStart=\/bin\/sh -c '\(.*\)'$/\1/p" "$f" | sed 's/%%/%/g; s/%i/unit/g; s/%H/host/g')"
  check "$n: command found" test -n "$hook"
  check "$n: 200 is sent" alert 200
  for code in 302 500 000; do alert "$code"; check "$n: $code is not sent" test $? -ne 0; done
  check "$n: without NTFY_URL it succeeds" alert 000 ""
done
rm "$T/bin/curl"
check "check unit runs the script" grep -q '^ExecStart=.*/App/scripts/ops/check_backups.sh$' "$U/tombola-backup-check.service"
check "check unit reads the same settings as the backup" grep -qx 'EnvironmentFile=-/etc/tombola/db-backup.env' "$U/tombola-backup-check.service"
check "check unit does not queue behind a hanging backup" bash -c "! grep -qE '^(After|Requires|Wants)=.*tombola-db-backup' $U/tombola-backup-check.service"
# Late enough that one missed night (03:15 UTC) already exceeds 26 h, see the timer's comment.
check "check timer runs at 06:00 UTC" grep -qx 'OnCalendar=\*-\*-\* 06:00:00 UTC' "$U/tombola-backup-check.timer"

[ "$fails" -eq 0 ] && echo "All passed" || { echo "$fails failed"; exit 1; }
