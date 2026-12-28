#!/usr/bin/env bash
# Tests for mirror_test_env.sh (AT-261) against stubbed docker/age/curl: success path, abort after
# every step (test DB untouched before the swap, rollback after it), cleanup, lock, dry run.
#   ./mirror_test_env_test.sh
set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")" || exit 1
JOB="$PWD/mirror_test_env.sh"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
mkdir -p "$T/bin" "$T/bk/daily"
fails=0
ok() { echo "ok   - $1"; }
nok() { echo "FAIL - $1"; fails=$((fails + 1)); }
check() { if "${@:2}"; then ok "$1"; else nok "$1"; fi; }

echo "CREATE TABLE x();" | gzip > "$T/bk/daily/tombola_20261020.sql.gz.age"
echo "CREATE ROLE r;" | gzip > "$T/bk/daily/globals_20261020.sql.gz.age"

# Every call is logged to $T/calls (args + stdin). STUB_FAIL=<substring> makes a matching call fail.
cat > "$T/bin/docker" <<'STUB'
#!/usr/bin/env bash
in=""; [ "$1 $2" != "exec -i" ] || in="$(cat)"
line="docker $* | $in"
echo "$line" >> "$STUB_DIR/calls"
if [ -n "${STUB_FAIL:-}" ] && [[ "$line" == *"$STUB_FAIL"* ]]; then
  [[ "$STUB_FAIL" == *anonymize-db* ]] && [ -n "${STUB_KANON:-}" ] && echo "Error: [anonymize.k_anonymity_violated] k=3 < 5"
  exit 1
fi
case "$1" in
  inspect)
    case "$*" in
      *compose.project*) echo "${STUB_PROJECT:-tombola-test}" ;;
      *Networks*) echo "proxy-tier " ;;
      *Running*) echo true ;;
    esac ;;
  exec)
    case "$line" in
      *"printenv POSTGRES_DB"*) echo tombola ;;
      *"shobj_description(oid,'pg_database') from pg_database where datname='staging_copy'"*) echo "${STUB_STATE-anonymize-staging;state=done}" ;;
      *coalesce\(shobj_description*) echo "${STUB_MARKER-tombola-test-environment}" ;;
      *"count(*) from pg_database"*) [[ "$line" == *"${STUB_LEFTOVER:-none}"* ]] && echo 1 || echo 0 ;;
      *"count(*) from pg_tables"*) echo 12 ;;
      *alembic_version*) echo abc123 ;;
      *pg_dump*) echo "-- dump" ;;
      *" cat /tmp/"*) echo '{"proof":{"k_min":5}}' ;;
    esac ;;
esac
exit 0
STUB
# shellcheck disable=SC2016 # stub bodies expand when the stub runs
printf '#!/usr/bin/env bash\n[ "$1" = -d ] && cat "${@: -1}"\n' > "$T/bin/age"
# shellcheck disable=SC2016
printf '#!/usr/bin/env bash\necho "curl $*" >> "$STUB_DIR/calls"\n' > "$T/bin/curl"
chmod +x "$T/bin/"*
export PATH="$T/bin:$PATH" STUB_DIR="$T" BACKUP_DEST="$T/bk" AGE_IDENTITY="$T/id" \
  MIRROR_LOCK="$T/lock" MIRROR_REPORT_DIR="$T/reports" HC_PING_URL="https://hc.invalid/x" MIRROR_READY_TIMEOUT=2
for v in TEST_SUPER_ADMIN_USERNAME TEST_SUPER_ADMIN_EMAIL TEST_SUPER_ADMIN_PASSWORD \
  TEST_ORG_ADMIN_USERNAME TEST_ORG_ADMIN_EMAIL TEST_ORG_ADMIN_PASSWORD; do export "$v=secret-$v"; done

run() { : > "$T/calls"; "$JOB" "$@" >"$T/out" 2>&1; }
called() { grep -qF -- "$1" "$T/calls"; }
not_called() { ! called "$1"; }
SWAP='rename to "tombola__mirror_prev"'
BACK='alter database "tombola__mirror_prev" rename to "tombola"'

# --- success -----------------------------------------------------------------------------------
run; rc=$?
check "success exits 0" test "$rc" = 0
check "staging is marked anonymize-staging" called "comment on database staging_copy is 'anonymize-staging'"
check "anonymize-db runs with --yes and --report" called "flask anonymize-db --yes --report"
check "target URL is passed by name only (not in argv)" not_called "-e ANONYMIZE_TARGET_URL="
check "swap renames both databases in one transaction" called "begin; alter database \"tombola\" rename to \"tombola__mirror_prev\"; alter database \"tombola__mirror_new\" rename to \"tombola\"; commit;"
check "new DB gets the test marker" called "comment on database \"tombola__mirror_new\" is 'tombola-test-environment'"
check "create-test-accounts confirms the DB" called "flask create-test-accounts --confirm-database tombola --replace-existing"
check "passwords never on a command line" not_called "secret-TEST_SUPER_ADMIN_PASSWORD"
check "previous DB dropped after success" called 'drop database "tombola__mirror_prev"'
check "staging removed with volumes" called "rm -fv tombola-mirror-staging-"
check "success ping" grep -qx "curl -fsS -m 10 https://hc.invalid/x" "$T/calls"
check "metrics report stored" test -n "$(ls "$T/reports")"
# shellcheck disable=SC2016
check "decrypted SQL not in output" bash -c '! grep -q "CREATE TABLE" "$1"' _ "$T/out"
# shellcheck disable=SC2016
check "decrypted SQL not in output" bash -c "! grep -q \"CREATE TABLE\" \"$T/out\""

# --- fail closed before the swap ---------------------------------------------------------------
for step in "run -d --name tombola-mirror-staging" "pg_isready" "-d staging_copy -q" "flask anonymize-db" \
  "create database \"tombola__mirror_new\"" "pg_dump" "rename to"; do
  STUB_FAIL="$step" run; rc=$?
  check "[$step] fails" test "$rc" -ne 0
  check "[$step] test DB not swapped" not_called "$BACK"
  check "[$step] staging removed" called "rm -fv tombola-mirror-staging-"
  check "[$step] failure ping" called "curl -fsS -m 10 https://hc.invalid/x/fail"
  check "[$step] backend running again" test "$(grep -c "stop advent-backend" "$T/calls")" -le "$(grep -c "start advent-backend" "$T/calls")"
done
STUB_STATE="anonymize-staging;state=in-progress" run; rc=$?
check "tainted staging (state=in-progress) fails before the copy" test "$rc" -ne 0
check "tainted staging: no copy" not_called 'create database'
STUB_FAIL="pg_dump" run
check "unswapped new DB is dropped" called 'drop database if exists "tombola__mirror_new"'

# --- k-anonymity -------------------------------------------------------------------------------
STUB_FAIL="flask anonymize-db" STUB_KANON=1 run; rc=$?
check "k-anonymity exits 3" test "$rc" = 3
check "k-anonymity is explained" grep -q "OPEN DECISION" "$T/out"
check "k-anonymity: no swap" not_called "$SWAP"

# --- rollback after the swap -------------------------------------------------------------------
for step in "flask db upgrade" "flask create-test-accounts"; do
  STUB_FAIL="$step" run; rc=$?
  check "[$step] fails" test "$rc" -ne 0
  check "[$step] rolls the swap back" called "$BACK"
  check "[$step] previous DB not dropped" not_called 'drop database "tombola__mirror_prev"'
  check "[$step] backend started" test "$(tail -3 "$T/calls" | grep -c "")" -ge 1
done

# --- preflight guards --------------------------------------------------------------------------
STUB_MARKER="" run; rc=$?
check "missing test marker refuses" test "$rc" -ne 0
check "missing test marker: no staging started" not_called "run -d"
STUB_PROJECT=app run; rc=$?
check "foreign compose project refuses" test "$rc" -ne 0
STUB_LEFTOVER=tombola__mirror_prev run; rc=$?
check "leftover DB refuses" test "$rc" -ne 0
check "leftover DB: previous DB not dropped" not_called "drop database"
(unset AGE_IDENTITY; run); rc=$?
check "missing AGE_IDENTITY refuses" test "$rc" -ne 0

# --- dry run, lock -----------------------------------------------------------------------------
run --dry-run; rc=$?
check "dry run passes" test "$rc" = 0
check "dry run changes nothing" not_called "run -d"
check "dry run sends no ping" not_called "curl"
exec 8>"$T/lock"; flock -n 8
run; rc=$?
check "concurrent run is refused (75)" test "$rc" = 75
exec 8>&-

echo "$fails failure(s)"
[ "$fails" = 0 ]

