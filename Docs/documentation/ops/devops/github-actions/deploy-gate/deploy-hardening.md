# Deploy hardening (AT-244)

> **Hinweis (Repo `mueller-schoebel/akt`):** Das Deploy wird im privaten Betriebsrepo ausgeführt (Übergangslösung `deploy-from-public`); dieses Repo enthält keinen Deploy-Workflow (nur `.github/deploy.yml.template`) und keinen Self-hosted-Runner. Beschriebene Deploy-Schritte laufen dort.

`deploy.yml` delegates the risky part to `App/scripts/deploy/deploy.sh` (tested by
`deploy_test.sh`). Test and production run the identical sequence; only the compose files and the
runner differ.

## Sequence

1. `snapshot`: tags the running backend/frontend/customer-pwa images as
   `tombola-rollback/<project>-<service>:previous` (a new tag keeps the old image from being pruned).
   If a running container's image is missing from the image store, that service is skipped with a
   `WARNING` on stderr and its old `:previous` tag is removed; the deploy continues.
   It also saves the Caddyfile of the running `caddy` container to
   `App/.deploy-rollback/Caddyfile` (if it cannot be read: `WARNING`, no saved copy).
2. `docker compose build`, or `pull` with `IMAGE_TAG` set (opt-in, [published images](../../docker-setup/operations/published-images.md)).
3. `backup`: `App/scripts/backup_db.sh` (pg_dump, roles, uploads; age-encrypted, see
   backup-encryption). Skipped on a first deploy (no db yet);
   a failing backup aborts the deploy before anything is changed.
4. `migrate`: `flask db upgrade` + `migrate-org-schemas` run in a **one-off container** of the new
   image while the old backend keeps serving. A failed migration therefore never leaves a new backend
   running on a half-migrated schema; the job just fails with the old stack untouched.
5. `release`: starts the new services, then the health check (below).
6. On a failed health check: `rollback` recreates the services from the `:previous` images, restores
   the saved Caddyfile and the job fails.

## Health check

Retries for `HEALTH_TIMEOUT` (120 s) and fails the job otherwise: backend `GET /api/health` (checks the
DB connection) inside the backend container, frontend and customer-pwa answering HTTP on port 80
inside their containers.

In production the site is also requested **through Caddy and TLS** (host `curl`,
`--resolve <SITE_ADDRESS>:443:127.0.0.1`, certificate verified): `/api/health` must return the
backend's `"status": "healthy"`, `/` and `/kunde/` must return the same page as the `frontend` and
`customer-pwa` containers themselves. So the deploy host needs `curl` (checked by `snapshot`) and a
published port 443 reachable on 127.0.0.1. An expired or missing certificate also fails the check;
a rollback does not repair that.

## Guards

- `concurrency: deploy-<target>` with `cancel-in-progress: false`; `environment` per target;
  `timeout-minutes: 30` on the job.
- Env files: `Backend/.env`, `Frontend/.env`, `CustomerPWA/.env`, `.env.prod` stay on the host on
  purpose: compose needs them for every later command (`scripts/ops/compose_prod.sh`) and the backup
  timer reads `Backend/.env`. They are created with `umask 077` and re-`chmod 600`ed in an
  `if: always()` step. Running containers carry their environment in their own config, so they do not
  depend on the files for restarts.

## Backup retention and configuration

Written to `DEPLOY_BACKUP_DIR` (GitHub variable, optional; default `/var/backups/adventskalender-tombola`
if writable, else `~/tombola-deploy-backups/<env>`), pruned after **7 days**
(`DEPLOY_BACKUP_RETENTION_DAYS`). Encryption mode `BACKUP_ENCRYPTION` (variable, default `auto`:
encrypt when the public key variable `BACKUP_AGE_RECIPIENT` is set, otherwise plaintext with a
warning; `required` fails instead). Set `BACKUP_AGE_RECIPIENT` on both environments. Production is
fail closed (#913): the deploy aborts without `BACKUP_AGE_RECIPIENT`, and `deploy.sh` forces
`BACKUP_ENCRYPTION_FAIL_CLOSED=1` (`auto` → `required`, `off` refused); it also warns if the
installed nightly backup unit is not the fail-closed repo version.

## Rollback

Automatic (code only) on a failed health check. Manual, from `App/` on the production host:

```bash
COMPOSE=./scripts/ops/compose_prod.sh ./scripts/deploy/deploy.sh rollback
```

A bare `docker compose` does not work here: the variables it interpolates are not in the shell.

The images of the **last successful deploy** are the rollback target; a second consecutive failed
deploy re-tags the (already rolled-back) running images, which is still the good version.

The rollback is per service: a service without a `:previous` image (its snapshot was skipped, or it
had no container) is logged as `rollback: no rollback image for <svc>, left as is`, and the other
services are still restored.

The previous images run with the new compose file, but without `read_only`, see
[Container Hardening](../../docker-setup/configuration/container-hardening.md).

**Caddyfile:** if the saved copy differs from `App/Caddyfile` or from what the container serves,
`rollback` writes it back to `App/Caddyfile` (the checkout is then modified until the next checkout)
and recreates `caddy`. Without a readable saved copy it logs a `WARNING` and leaves the file as is.

**Not rolled back:** the compose files and the image digests of `caddy`, `db` and the other
third-party services stay on the new state.

**Database:** migrations are forward-only. The old code must therefore run on the new schema
(expand/contract): add columns/tables nullable or with defaults first, drop or rename them only in a
later release after no running code reads them. A migration that breaks the previous release must say
so in its PR. If the schema really has to go back, stop the backend and restore the pre-deploy backup
with `App/scripts/restore_db.sh` ([below](#restore-the-pre-deploy-backup)); this loses data written
after the backup.

### Permission migration `b5d2f8a1c364` (read/write grants)

Ships in 3.9.0. It rewrites every grant `<area>` to `<area>:read` and `<area>:write`, so it is **not**
expand/contract: code and database must be on the same side of it. This matters only when upgrading
from 3.8.0 or older, or when rolling back to such a state.

**Upgrade order and outage window.** `migrate` runs before `release`, while the old backend still
serves. From the migration until the new backend is up, the old code finds no grant and rejects
every non-admin request to a permission-protected area with 403 (fail closed; admins are not
affected). Deploy at a quiet time and tell users. If `release` fails, the automatic rollback brings
back the old code on the migrated database, so this state **stays** until you deploy a fix or
downgrade as below.

**Rollback order: database first, then the old image.** `deploy.sh rollback` never touches the
database. The downgrade needs the migration files, so run it with the **new** image, before any
rebuild from an older checkout:

```bash
./scripts/ops/compose_prod.sh stop backend
./scripts/ops/compose_prod.sh run --rm -T --no-deps backend flask db downgrade a3c7e9f1b248
COMPOSE=./scripts/ops/compose_prod.sh ./scripts/deploy/deploy.sh rollback
```

- This works only while `:previous` is still the image from before the migration. After any later
  successful deploy, the only way back to 3.8.0 or older is to
  [restore](#restore-the-pre-deploy-backup) the dump from before the migration and then deploy that
  ref. That dump may already be pruned.
- The downgrade **discards read-only grants**, and deleted `users` rows do not come back. Migrations
  on top of `b5d2f8a1c364` are downgraded too; `c8e2a4f6d913` (demo admin demotion) has an empty
  downgrade, so those users stay demoted.
- The other schema changes of 3.9.0 only add columns (nullable or with a server default), so the
  3.8.0 images run on the downgraded database. Deploying a 3.8.0 ref against it fails, though:
  its `flask db upgrade` does not know revision `a3c7e9f1b248`.

### Restore the pre-deploy backup

The alternative to a downgrade: it keeps the read-only grants, but loses **all data** written since
the dump. Use the dump taken by the deploy that ran the migration (later dumps are already
migrated), from the backup directory [below](#backup-retention-and-configuration); deploy dumps are
pruned after 7 days by default.

**First switch the retention run off:** set `RETENTION_EXECUTE=false` and recreate the backend
container, then restore. Otherwise the run can anonymize people minutes after the start, by the
restored (old) periods. After the restore, check the periods and a dry run before you switch it on
again. The steps are in
[Daily retention run](../../../security/scheduled-retention.md#restore-a-backup).

```bash
./scripts/ops/compose_prod.sh stop backend
AGE_IDENTITY=/path/to/age.key ./scripts/restore_db.sh /path/to/tombola_<timestamp>.sql.gz.age
COMPOSE=./scripts/ops/compose_prod.sh ./scripts/deploy/deploy.sh rollback
```

- The private age key is not stored on the production host. Copy it there only for the restore and
  delete it afterwards, or decrypt elsewhere and pass the `.sql.gz` (delete that plaintext dump
  afterwards).
- The script asks for the database name before it drops the database. It restores the database only,
  not the uploads. Donor logos are in `backend_data_<timestamp>.tar.gz[.age]` of the same backup set
  ([command](../../../security/scheduled-retention.md#restore-a-backup)).
- Do not run the downgrade as well: the dump already holds the old schema revision.
- After a later successful deploy, deploy the older ref instead of running `rollback`.

## Tests

`bash App/scripts/deploy/deploy_test.sh` drives the real script against a throwaway compose project
(nginx-alpine stand-ins, unique project name, never the app stack): snapshot, backup wiring, passing
and failing health check, rollback restoring the old image. Not covered: the real migration and the
real images, those are proven by the test deploy.

`python3 -m unittest App/scripts/deploy/deploy_snapshot_test.py` covers the snapshot skip and the
per-service rollback against a stubbed `docker` and `compose` (no daemon needed).
`deploy_test.sh` additionally runs a real Caddy with a wrongly routing Caddyfile (release fails,
rollback restores). Both run in the PR checks (`Backup Encryption Script Tests` job).
