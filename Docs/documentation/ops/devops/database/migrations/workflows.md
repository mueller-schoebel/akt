# Migration Workflows

## Creating a New Migration

When you modify models in `app/models/`:

```bash
# 1. Make changes to your models (e.g., add new column)
# 2. Generate migration script
flask db migrate -m "Add user profile picture field"

# 3. Review the generated migration in migrations/versions/
# 4. Apply the migration
flask db upgrade
```

## Applying Migrations

```bash
# Apply all pending migrations
flask db upgrade

# Apply migrations up to a specific revision
flask db upgrade <revision_id>
```

## Rolling Back Migrations

```bash
# Rollback one migration
flask db downgrade

# Rollback to specific revision
flask db downgrade <revision_id>

# View migration history
flask db history
```

## CI Migration Checks (AT-251)

The reusable workflow `.github/workflows/migration-checks.yml` (job
`migration-checks` in `tests.yml`, part of `CI Status Check`) runs against a
Postgres service container:

| Step                                 | What it proves                                                            |
| ------------------------------------ | ------------------------------------------------------------------------- |
| `scripts/check_migration_heads.py`   | Exactly one head in the `default` branch and one in the `org` branch      |
| `flask db upgrade default@head`      | Empty database migrates; two organizations are seeded                     |
| `flask migrate-org-schemas`          | Org schemas are provisioned and migrated                                  |
| `scripts/check_migration_db.py drift` | Models equal the migrated `public` schema and every `org_<uuid>` schema  |
| `scripts/check_migration_db.py roundtrip` | Downgrade to the floors below, upgrade again, no drift afterwards  |

All scripts live in `App/Backend/scripts/`. Run them locally with the same
env as `flask db upgrade` (`DATABASE_URL`, `FLASK_APP=app.py`, ...).

**Why not `flask db check`?** The project has two Alembic branches, so no
database is ever at "all heads" and `flask db check` always aborts with
_Target database is not up to date_. `check_migration_db.py drift` runs the
same Alembic autogenerate comparison per branch instead (comment-only
differences are ignored).

**Known drift** is listed in `KNOWN_DRIFT` in `check_migration_db.py` and
printed on every run; any other drift fails CI, and an entry whose drift has
been fixed fails as stale until it is removed.

**Documented downgrade exception** (`DOWNGRADE_FLOORS`): the `default`
branch cannot be downgraded below `0f5d4fd8574b` (its `downgrade()` runs
`ALTER year_metadata.id DROP NOT NULL` on a primary key, which Postgres
rejects), so the round-trip stops there. The `org` branch is reversible down
to its baseline `58f604d5f3e2`. Downgrading across a merge revision needs an
explicit target revision; relative steps (`-1`) are ambiguous there.

## Viewing Status

```bash
# Show current database revision
flask db current

# Show migration history
flask db history
```

## Database Maintenance

### Token Cleanup

The backend removes tokens that expired more than a day ago from the token blacklist. It does this about
once a day (job `purge_expired_tokens`, see `daily_jobs()` in
`App/Backend/app/core/config/app_factory_jobs.py`). No cron job is needed.

To check the table or to clean it up at once (the statistics also count tokens that expired less than a
day ago, which the cleanup keeps):

```bash
# Manual cleanup
flask cleanup-tokens

# View statistics
flask token-stats
```

The last successful run is stored in `app_settings` under `job_last_success_purge_expired_tokens` (Unix seconds).

### Logo Folder Cleanup

Deleting an organization for good also removes its donor logo folder. To remove folders whose
organization no longer exists, review the dry run first:

```bash
# List the folders (changes nothing)
flask cleanup-org-logos

# Remove them
flask cleanup-org-logos --execute
```
