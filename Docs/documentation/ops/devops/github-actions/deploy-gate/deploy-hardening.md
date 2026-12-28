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
2. `docker compose build`.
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

Automatic (code only) on a failed health check. Manual, from `App/` on the host:

```bash
COMPOSE="docker compose -f docker-compose.yml -f docker-compose.prod.yml" ./scripts/deploy/deploy.sh rollback
```

The images of the **last successful deploy** are the rollback target; a second consecutive failed
deploy re-tags the (already rolled-back) running images, which is still the good version.

The rollback is per service: a service without a `:previous` image (its snapshot was skipped, or it
had no container) is logged as `rollback: no rollback image for <svc>, left as is`, and the other
services are still restored.

**Caddyfile:** if the saved copy differs from `App/Caddyfile` or from what the container serves,
`rollback` writes it back to `App/Caddyfile` (the checkout is then modified until the next checkout)
and recreates `caddy`. Without a readable saved copy it logs a `WARNING` and leaves the file as is.

**Not rolled back:** the compose files and the image digests of `caddy`, `db` and the other
third-party services stay on the new state.

**Database:** migrations are forward-only. The old code must therefore run on the new schema
(expand/contract): add columns/tables nullable or with defaults first, drop or rename them only in a
later release after no running code reads them. A migration that breaks the previous release must say
so in its PR. If the schema really has to go back, stop the backend and restore the pre-deploy backup
with `App/scripts/restore_db.sh` (see backup); this loses data written after
the backup.

## Tests

`bash App/scripts/deploy/deploy_test.sh` drives the real script against a throwaway compose project
(nginx-alpine stand-ins, unique project name, never the app stack): snapshot, backup wiring, passing
and failing health check, rollback restoring the old image. Not covered: the real migration and the
real images, those are proven by the test deploy.

`python3 -m unittest App/scripts/deploy/deploy_snapshot_test.py` covers the snapshot skip and the
per-service rollback against a stubbed `docker` and `compose` (no daemon needed).
`deploy_test.sh` additionally runs a real Caddy with a wrongly routing Caddyfile (release fails,
rollback restores). Both run in the PR checks (`Backup Encryption Script Tests` job).
