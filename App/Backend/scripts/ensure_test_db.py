#!/usr/bin/env python3
"""Idempotently create the local Postgres test database (tombola_test).

Postgres has no ``CREATE DATABASE IF NOT EXISTS``; connect to the
maintenance ``tombola`` database with autocommit and swallow the
"already exists" error instead.
"""

import os
from pathlib import Path

import psycopg2
from dotenv import load_dotenv
from psycopg2 import errors

# Load .env from the Backend directory — mirrors app/core/config/config.py,
# since this script (unlike the Flask app or the pytest suite, which both
# import that config module) never otherwise picks up .env. A value set there
# counts as explicit configuration.
load_dotenv(dotenv_path=Path(__file__).resolve().parent.parent / ".env")

MAINTENANCE_URL_VAR = "MAINTENANCE_DATABASE_URL"


def _require_maintenance_url() -> str:
    """Return the explicitly configured maintenance URL, or abort without a default.

    There is deliberately no fallback (not DATABASE_URL, not localhost:5432): a
    worktree that set its own test DB port used to be silently sent to the dev
    database (issue #1010, same class as #1000). Callers must name the target
    database themselves.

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


def main() -> None:
    """Create the tombola_test database if it does not already exist."""
    maintenance_url = _require_maintenance_url()
    conn = psycopg2.connect(maintenance_url)
    conn.autocommit = True
    try:
        with conn.cursor() as cursor:
            cursor.execute("CREATE DATABASE tombola_test")
            print("Created database tombola_test")
    except errors.DuplicateDatabase:
        print("Database tombola_test already exists")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
