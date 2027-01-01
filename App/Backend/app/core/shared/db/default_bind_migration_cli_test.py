"""Regression test guarding the default bind's `flask db upgrade` CLI path.

The org bind's migration branch (``migrations/versions/58f604d5f3e2_...``,
``branch_labels=('org',)``) shares the same ``migrations/versions/``
directory as the default bind. Once it exists, plain ``flask db upgrade`` /
``flask db upgrade head`` fails with "Multiple head revisions are present"
because Alembic can no longer resolve an unqualified "head" between the two
branches. This is invisible to the ordinary pytest ``app`` fixture, which
calls ``db.create_all()`` directly and never invokes Alembic at all — only
the real Flask CLI path (``flask db upgrade ...``) exercises this. See
``migrations/versions/80dcc924ec11_initial_migration_user_and_.py`` (labeled
``branch_labels=('default',)``) and ``Docs/documentation/specs/platform/multi-org/multi-org-db-model.md``.
"""

import os
import subprocess
import sys
import uuid
from pathlib import Path

import psycopg2
import pytest

MAINTENANCE_DATABASE_URL = os.getenv(
    "MAINTENANCE_DATABASE_URL",
    "postgresql://tombola@localhost:5432/tombola",
)

# `App/Backend` — four levels up from this file (db/ -> shared/ -> core/ -> app/).
_BACKEND_DIR = Path(__file__).resolve().parents[4]


def _database_url_for(db_name: str) -> str:
    """Build a Postgres DSN for `db_name`, reusing the maintenance connection's host/credentials."""
    return MAINTENANCE_DATABASE_URL.rsplit("/", 1)[0] + f"/{db_name}"


def _create_fresh_database() -> str:
    """Create and return the name of a brand-new, completely empty Postgres database."""
    db_name = f"tombola_migration_check_{uuid.uuid4().hex[:12]}"
    conn = psycopg2.connect(MAINTENANCE_DATABASE_URL)
    conn.autocommit = True
    try:
        with conn.cursor() as cursor:
            cursor.execute(f'CREATE DATABASE "{db_name}"')  # noqa: S608
    finally:
        conn.close()
    return db_name


def _drop_database(db_name: str) -> None:
    """Drop a database created by `_create_fresh_database`."""
    conn = psycopg2.connect(MAINTENANCE_DATABASE_URL)
    conn.autocommit = True
    try:
        with conn.cursor() as cursor:
            cursor.execute(f'DROP DATABASE IF EXISTS "{db_name}"')  # noqa: S608
    finally:
        conn.close()


class TestDefaultBindMigrationCli:
    """Proves the real `flask db upgrade default@head` CLI path succeeds end-to-end."""

    # Above the 60 s of the subprocess: a slow migration then fails this test instead of
    # ending the whole pytest-xdist worker (issue #100).
    @pytest.mark.timeout(120)
    def test_flask_db_upgrade_default_head_succeeds_on_fresh_database(self):
        """Test that `flask db upgrade default@head` applies cleanly to an empty database.

        Runs the actual ``flask`` CLI as a subprocess (not
        ``db.create_all()``, which never touches Alembic) against a
        genuinely fresh database, so this fails loudly if the org bind's
        branch ever makes "head" ambiguous again for the default bind.
        """
        db_name = _create_fresh_database()
        try:
            env = os.environ.copy()
            env.update(
                {
                    "FLASK_APP": "app.py",
                    "FLASK_ENV": "testing",
                    "SECRET_KEY": "test-secret",
                    "JWT_SECRET_KEY": "test-jwt",
                    "DATABASE_URL": _database_url_for(db_name),
                }
            )

            result = subprocess.run(
                [sys.executable, "-m", "flask", "db", "upgrade", "default@head"],
                cwd=str(_BACKEND_DIR),
                env=env,
                capture_output=True,
                text=True,
                timeout=60,
            )

            assert result.returncode == 0, (
                f"flask db upgrade default@head failed:\n"
                f"stdout={result.stdout}\nstderr={result.stderr}"
            )

            conn = psycopg2.connect(_database_url_for(db_name))
            try:
                with conn.cursor() as cursor:
                    for table_name in ("user", "organizations", "token_blacklist"):
                        cursor.execute(
                            "SELECT table_name FROM information_schema.tables "
                            "WHERE table_schema = 'public' AND table_name = %s",
                            (table_name,),
                        )
                        assert cursor.fetchone() is not None, (
                            f"Expected default-bind table '{table_name}' to exist "
                            "after 'flask db upgrade default@head'"
                        )

                    # The org bind's dedicated version-tracking table must NOT
                    # exist — proves "default@head" resolved and walked only
                    # the default branch, never touching the org branch (which
                    # tracks its own history in `alembic_version_org`, see
                    # migrations/env.py).
                    cursor.execute(
                        "SELECT table_name FROM information_schema.tables "
                        "WHERE table_schema = 'public' AND table_name = 'alembic_version_org'"
                    )
                    assert cursor.fetchone() is None, (
                        "'flask db upgrade default@head' unexpectedly touched "
                        "the org bind's version tracking ('alembic_version_org')"
                    )
            finally:
                conn.close()
        finally:
            _drop_database(db_name)
