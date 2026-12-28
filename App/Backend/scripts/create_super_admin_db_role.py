#!/usr/bin/env python3
"""Idempotently create the DSGVO-restricted super_admin_app Postgres role.

This role backs the Super Admin part of the application's DB connection.
It can read/write the shared schema (Organization, User, SuperAdmin) but
has NO privileges whatsoever on any org_<uuid> schema — a defense-in-depth
layer alongside the application-level restriction that Super Admin routes
only ever issue aggregate queries. See
Docs/documentation/specs/platform/multi-org/multi-org-db-model.md §6.
"""

import os
from pathlib import Path

import psycopg2
from dotenv import load_dotenv

# Load .env from the Backend directory — mirrors app/core/config/config.py,
# since this script (unlike the Flask app or the pytest suite, which both
# import that config module) never otherwise picks up .env. A value set there
# counts as explicit configuration.
load_dotenv(dotenv_path=Path(__file__).resolve().parent.parent / ".env")

ROLE_NAME = "super_admin_app"
ROLE_PASSWORD_VAR = "SUPER_ADMIN_DB_ROLE_PASSWORD"  # nosec B105 - variable name, not a secret
MAINTENANCE_URL_VAR = "MAINTENANCE_DATABASE_URL"


def _require_maintenance_url() -> str:
    """Return the explicitly configured maintenance URL, or abort without a default.

    There is deliberately no fallback (not DATABASE_URL, not localhost:5432): a
    worktree that set its own test DB port used to be silently sent to the dev
    database (issue #1000). Callers must name the target database themselves.

    Returns:
        The non-blank value of MAINTENANCE_DATABASE_URL.

    Raises:
        SystemExit: If the variable is unset or blank. Nothing is connected to.
    """
    url = os.getenv(MAINTENANCE_URL_VAR, "").strip()
    if not url:
        raise SystemExit(
            f"{MAINTENANCE_URL_VAR} is not set; refusing to guess a database. "
            "Set it explicitly in the environment or App/Backend/.env, e.g. "
            f"{MAINTENANCE_URL_VAR}=postgresql://user:pass@host:5432/tombola"
        )
    return url


def _require_role_password() -> str:
    """Return the explicitly configured role password, or abort without a default.

    There is deliberately no fallback (issue #1141): a default in the source is
    a publicly known credential for every database this script ever provisioned.

    Returns:
        The value of SUPER_ADMIN_DB_ROLE_PASSWORD.

    Raises:
        SystemExit: If the variable is unset or blank. Nothing is connected to.
    """
    password = os.getenv(ROLE_PASSWORD_VAR, "")
    if not password.strip():
        raise SystemExit(
            f"{ROLE_PASSWORD_VAR} is not set; refusing to create {ROLE_NAME} with a "
            "default password. Set it in the environment or App/Backend/.env."
        )
    return password


def main() -> None:
    """Create (if missing) the super_admin_app role and grant it shared-schema-only access."""
    maintenance_url = _require_maintenance_url()
    role_password = _require_role_password()
    target_databases = os.getenv("SUPER_ADMIN_ROLE_DATABASES", "tombola,tombola_test").split(",")

    conn = psycopg2.connect(maintenance_url)
    conn.autocommit = True
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (ROLE_NAME,))
            if cursor.fetchone() is None:
                cursor.execute(
                    f"CREATE ROLE {ROLE_NAME} LOGIN PASSWORD %s",  # noqa: S608
                    (role_password,),
                )
                print(f"Created role {ROLE_NAME}")
            else:
                print(f"Role {ROLE_NAME} already exists (password left unchanged)")
    finally:
        conn.close()

    for database in target_databases:
        database = database.strip()
        db_url = maintenance_url.rsplit("/", 1)[0] + f"/{database}"
        conn = psycopg2.connect(db_url)
        conn.autocommit = True
        try:
            with conn.cursor() as cursor:
                cursor.execute(f"GRANT CONNECT ON DATABASE {database} TO {ROLE_NAME}")  # noqa: S608
                cursor.execute(f"GRANT USAGE ON SCHEMA public TO {ROLE_NAME}")  # noqa: S608
                cursor.execute(
                    f"GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES "
                    f"IN SCHEMA public TO {ROLE_NAME}"  # noqa: S608
                )
                cursor.execute(
                    f"ALTER DEFAULT PRIVILEGES IN SCHEMA public "
                    f"GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO {ROLE_NAME}"  # noqa: S608
                )
            print(f"Granted shared-schema access to {ROLE_NAME} on {database}")
        finally:
            conn.close()


if __name__ == "__main__":
    main()
