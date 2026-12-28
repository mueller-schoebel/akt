# Test Environment Accounts

How the test environment gets its own super admin and org admins after
mirroring production data into it (AT-262). Production credentials must never
be usable in test, and test credentials must never exist in production.

## Command

```bash
flask create-test-accounts --confirm-database <dbname> [--org <slug>] [--replace-existing] \
    [--credentials-file <path> | --credentials-stdin]
```

- Creates or updates **one super admin** (global `super_admin` table, so it
  works in an empty database) and **one org admin per organization**
  (`user` table, `role=admin`). Demo and soft-deleted organizations and the AI-audit organizations
  (`audit-org-a`/`-b`, see [Audit accounts](audit-accounts.md)) are skipped; the audit super admin is never removed.
- Idempotent: re-running refreshes the bcrypt password hashes with the normal
  app hashing. A pre-existing user with the same username in an organization
  is taken over (role `admin`, active, email and password replaced).
- Output contains counts only. Passwords are never printed or logged and there
  is deliberately **no password option** (it would show up in `ps`).

## Safety interlock

`FLASK_ENV` and `APP_ENV` are **irrelevant** to the guard: the test deployment
legitimately runs with `FLASK_ENV=production` (docker-compose.yml, deploy.yml),
so an environment-variable interlock would block the command exactly where it
is needed. Instead the **target database** must be marked, the same idea as
`flask anonymize-db`:

1. The database comment must be **exactly** `tombola-test-environment`
   (`anonymize-staging` or anything else is refused).
2. `--confirm-database <dbname>` must equal the name of the connected
   database (typed explicitly; protects against running against the wrong target).

Both checks run on the application's own database session, i.e. on the very
connection the command then writes through, and before any credential is read
or any row is written. A missing or different marker, or a missing or wrong
confirmation, aborts with a non-zero exit code.

### Marking the test database (one-time, by hand)

```sql
COMMENT ON DATABASE <dbname> IS 'tombola-test-environment';
```

There is deliberately **no helper command** that sets the marker: a command
able to mark databases would itself be a way to arm the guard against
production. `COMMENT ON DATABASE` requires database ownership (or superuser),
so it is run by whoever administers the test database server (the
`postgres`/owner role), not by the application's role. Check with
`SELECT shobj_description(oid, 'pg_database') FROM pg_database WHERE datname = '<dbname>';`.

### Risks and mitigations

| Risk                                                                                                            | Mitigation                                                                                                                                                                                                                                                                                                                                                                      |
| --------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| The marker is set on the **production** database by mistake: the command could overwrite admin passwords there. | The marker is a long, deliberate phrase, set manually by the DB owner only; production must be checked to never carry it (see query above). The second factor `--confirm-database <dbname>` must be typed explicitly in every invocation. `--replace-existing` additionally needs to be passed to remove other accounts. Do not put the command into the production deploy job. |
| Mirroring copies the marker from production.                                                                    | Production never carries the marker, so a dump of it cannot either. If the test database is recreated (drop/restore), the comment is lost and must be set again; that is the intended fail-closed behavior. Never restore a dump made from the _test_ database into production.                                                                                                 |
| The setting step needs privileges.                                                                              | Only the database owner or a superuser can run `COMMENT ON DATABASE`; the application role cannot arm the guard by itself.                                                                                                                                                                                                                                                      |
| A wrong or stale marker after restores.                                                                         | The comparison is exact (case-sensitive), so a changed value is refused.                                                                                                                                                                                                                                                                                                        |

## Credentials

Supplied only via environment variables, or a dotenv-style file / stdin:

| Variable                                             | Purpose                                 |
| ---------------------------------------------------- | --------------------------------------- |
| `TEST_SUPER_ADMIN_USERNAME` / `_EMAIL` / `_PASSWORD` | the test super admin                    |
| `TEST_ORG_ADMIN_USERNAME` / `_EMAIL` / `_PASSWORD`   | the admin created in every organization |

Passwords need at least 8 characters. The same org admin credentials work on
every (anonymized) organization.

`TEST_ORG_ADMIN_USERNAME` follows the same rules as every other way of
creating an org user (see "Username Validation" in
[implementation.md](../security/input-validation/implementation.md#username-validation)):
it is NFKC-normalised and lowercased, and it may only contain ASCII letters,
digits, `.`, `_` and `-` (3 to 50 characters, starting with a letter or digit).
An invalid value stops the command with an error naming the variable. An
existing admin row is matched without regard to case, so a legacy
`Test-Admin` is taken over instead of getting a `test-admin` twin.

### GitHub environment `test`

Store these as **secrets of the GitHub environment `test`** (and nowhere else,
not in `main`/production environments): `TEST_SUPER_ADMIN_USERNAME`,
`TEST_SUPER_ADMIN_EMAIL`, `TEST_SUPER_ADMIN_PASSWORD`,
`TEST_ORG_ADMIN_USERNAME`, `TEST_ORG_ADMIN_EMAIL`, `TEST_ORG_ADMIN_PASSWORD`.
The mirroring job maps them to the container environment (no `APP_ENV` is
needed any more) and passes `--confirm-database <dbname>`. Prefer `--credentials-stdin` (secrets piped from the job) or
the environment over a file on disk.

## `--replace-existing`

Default is safe: other accounts are left untouched and only counted.
With `--replace-existing`:

- all **other users** of the targeted organizations are deactivated and their
  password hash is replaced by a valid bcrypt hash of a discarded random value
  (rows stay, so foreign keys remain intact; nobody can log in);
- all **other super admins** are deleted (the table is global, so this ignores
  `--org`).

Afterwards no production password hash remains in `user` or `super_admin`
(covered by `env_accounts_service_test.py`).

## Mirroring order

1. Restore/mirror the production data into the test database.
2. Run the anonymization (`flask anonymize-db`, PR #585) - it clears
   super admins, tokens and push subscriptions and makes user hashes unusable.
3. Run `flask create-test-accounts --confirm-database <dbname> --replace-existing` to add the test accounts.

`create-test-accounts` does not depend on anonymization; run with
`--replace-existing` it removes production credentials by itself, but it does
**not** anonymize personal data.
