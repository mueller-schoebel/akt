#!/usr/bin/env bash
# End-to-end test for mirror_test_env.sh (AT-261) with REAL throwaway Postgres containers (unique
# names, own network and label; never the app's stack). The "backend" is a postgres:16-alpine
# container with a fake `flask` (psql based), so the real SQL of the job is exercised: restore,
# staging marker, copy, transactional rename swap, rollback, cleanup. Uses real `age` if installed,
# otherwise a pass-through stub. Skips (exit 0) without docker or the image.
#   ./mirror_test_env_e2e_test.sh
set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")" || exit 1
JOB="$PWD/mirror_test_env.sh"
IMAGE="${MIRROR_STAGING_IMAGE:-postgres:16-alpine}"
docker info >/dev/null 2>&1 || { echo "SKIP: docker not available"; exit 0; }
docker image inspect "$IMAGE" >/dev/null 2>&1 || docker pull -q "$IMAGE" >/dev/null 2>&1 || { echo "SKIP: $IMAGE not available"; exit 0; }

ID="mirrore2e-$$"
P="tombola-$ID"
DB="$ID-db"
BE="$ID-backend"
T="$(mktemp -d)"
cleanup() {
  docker rm -fv "$DB" "$BE" >/dev/null 2>&1
  docker network rm "$ID" >/dev/null 2>&1
  rm -rf "$T"
}
trap cleanup EXIT
fails=0
ok() { echo "ok   - $1"; }
nok() { echo "FAIL - $1"; fails=$((fails + 1)); }
check() { if "${@:2}"; then ok "$1"; else nok "$1"; fi; }
q() { docker exec "$DB" psql -U tombola -d "${2:-tombola}" -qtA -c "$1"; }

docker network create "$ID" >/dev/null
docker run -d --name "$DB" --network "$ID" --label "com.docker.compose.project=$P" \
  -e POSTGRES_USER=tombola -e POSTGRES_PASSWORD=e2e -e POSTGRES_DB=tombola "$IMAGE" >/dev/null
docker run -d --name "$BE" --network "$ID" --label "com.docker.compose.project=$P" \
  --entrypoint sleep "$IMAGE" infinity >/dev/null
for _ in $(seq 1 60); do docker exec "$DB" pg_isready -h 127.0.0.1 -U tombola >/dev/null 2>&1 && break; sleep 1; done

# Current test DB: old (already anonymized) content plus the marker.
q "create table person(name text); insert into person values ('old-test-data')" >/dev/null
q "comment on database tombola is 'tombola-test-environment'" >/dev/null

# Fake flask inside the backend container. FAIL_<cmd> files make a command fail.
cat > "$T/flask" <<FLASK
#!/bin/sh
case "\$1" in
  anonymize-db)
    [ ! -e /tmp/FAIL_kanon ] || { echo "Error: [anonymize.k_anonymity_violated] too small"; exit 1; }
    psql "\$ANONYMIZE_TARGET_URL" -qc "update person set name='anon-' || md5(name)" || exit 1
    db="\${ANONYMIZE_TARGET_URL##*/}"
    psql "\$ANONYMIZE_TARGET_URL" -qc "comment on database \$db is 'anonymize-staging;state=done'" || exit 1
    echo '{"proof":{"k_min":5}}' > "\$4" ;;
  db) [ ! -e /tmp/FAIL_upgrade ] || exit 1 ;;
  create-test-accounts)
    [ ! -e /tmp/FAIL_accounts ] || exit 1
    m="\$(PGPASSWORD=e2e psql -h $DB -U tombola -d "\$3" -tAc "select shobj_description(oid,'pg_database') from pg_database where datname=current_database()")"
    [ "\$m" = tombola-test-environment ] || { echo "marker missing"; exit 1; }
    [ -n "\$TEST_ORG_ADMIN_PASSWORD" ] || exit 1
    PGPASSWORD=e2e psql -h $DB -U tombola -d "\$3" -qc "create table test_accounts_ok(x int)" ;;
esac
FLASK
chmod +x "$T/flask"
docker cp "$T/flask" "$BE:/usr/local/bin/flask" >/dev/null

# Encrypted "production" backup: 11 tables + alembic_version, one person with PII.
mkdir -p "$T/bk/daily" "$T/bin"
{
  echo "create table person(name text); insert into person values ('Erika Mustermann');"
  for i in $(seq 1 10); do echo "create table t$i(x int);"; done
  echo "create table alembic_version(version_num text); insert into alembic_version values ('rev1');"
} > "$T/plain.sql"
if command -v age >/dev/null && command -v age-keygen >/dev/null; then
  age-keygen -o "$T/id.key" >/dev/null 2>&1
  enc() { age -r "$(age-keygen -y "$T/id.key")"; }
else
  # shellcheck disable=SC2016 # expands when the stub runs
  printf '#!/bin/sh\n[ "$1" = -d ] && exec cat "$4"\n' > "$T/bin/age"; chmod +x "$T/bin/age"
  : > "$T/id.key"
  enc() { cat; }
fi
gzip -c "$T/plain.sql" | enc > "$T/bk/daily/tombola_20261020.sql.gz.age"
echo "select 1;" | gzip -c | enc > "$T/bk/daily/globals_20261020.sql.gz.age"

export PATH="$T/bin:$PATH" BACKUP_DEST="$T/bk" AGE_IDENTITY="$T/id.key" MIRROR_LOCK="$T/lock" \
  MIRROR_REPORT_DIR="$T/reports" TEST_DB_CONTAINER="$DB" TEST_BACKEND_CONTAINER="$BE" \
  TEST_COMPOSE_PROJECT="$P" MIRROR_NETWORK="$ID" MIRROR_STAGING_IMAGE="$IMAGE" MIRROR_STAGING_TMPFS_SIZE=256m
for v in TEST_SUPER_ADMIN_USERNAME TEST_SUPER_ADMIN_EMAIL TEST_SUPER_ADMIN_PASSWORD \
  TEST_ORG_ADMIN_USERNAME TEST_ORG_ADMIN_EMAIL TEST_ORG_ADMIN_PASSWORD; do export "$v=e2e-$v"; done
run() { "$JOB" >"$T/out" 2>&1; }
no_staging() { [ -z "$(docker ps -aq --filter name=tombola-mirror-staging-)" ]; }
dbs() { q "select string_agg(datname, ',' order by datname) from pg_database where datname like 'tombola%'" postgres; }

# k-anonymity failure: nothing swapped.
docker exec "$BE" touch /tmp/FAIL_kanon
run; rc=$?
docker exec "$BE" rm /tmp/FAIL_kanon
check "k-anonymity: exit 3" test "$rc" = 3
check "k-anonymity: old test data kept" test "$(q 'select name from person')" = old-test-data
check "k-anonymity: staging removed" no_staging

# Failure after the swap: rolled back.
docker exec "$BE" touch /tmp/FAIL_accounts
run; rc=$?
docker exec "$BE" rm /tmp/FAIL_accounts
check "post-swap failure: exit != 0" test "$rc" -ne 0
check "post-swap failure: old test data back" test "$(q 'select name from person')" = old-test-data
check "post-swap failure: marker still set" test "$(q "select shobj_description(oid,'pg_database') from pg_database where datname='tombola'" postgres)" = tombola-test-environment
check "post-swap failure: no leftover databases" test "$(dbs)" = tombola
check "post-swap failure: staging removed" no_staging

# Success.
run; rc=$?
check "success: exit 0" test "$rc" = 0 || cat "$T/out"
name="$(q 'select name from person')"
check "success: data comes from the anonymized backup" test "${name#anon-}" != "$name"
check "success: no plaintext PII in the test DB" test "$(q "select count(*) from person where name like '%Erika%'")" = 0
check "success: marker set on the new test DB" test "$(q "select shobj_description(oid,'pg_database') from pg_database where datname='tombola'" postgres)" = tombola-test-environment
check "success: test accounts created" test "$(q "select count(*) from pg_tables where tablename='test_accounts_ok'")" = 1
check "success: no leftover databases" test "$(dbs)" = tombola
check "success: staging removed" no_staging
# shellcheck disable=SC2016
check "success: no plaintext in the log" bash -c '! grep -q Erika "$1"' _ "$T/out"
check "success: report written" test -n "$(ls "$T/reports")"

echo "$fails failure(s)"
[ "$fails" = 0 ]
