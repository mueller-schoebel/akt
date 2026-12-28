"""Tests proving the super_admin_app Postgres role cannot read org-schema data."""

import os
import uuid
from pathlib import Path
from urllib.parse import quote, urlsplit

import psycopg2
import pytest
from dotenv import load_dotenv
from sqlalchemy import text

from app.core.shared.db.org_engine import dispose_org_engine, get_org_engine
from app.core.shared.db.org_migrations import apply_org_migrations

# Load .env explicitly so SUPER_ADMIN_TEST_DSN / SUPER_ADMIN_DB_ROLE_PASSWORD set
# there are picked up regardless of whether create_app() already ran.
load_dotenv(dotenv_path=Path(__file__).resolve().parents[4] / ".env")


def _super_admin_dsn() -> str:
    """Return SUPER_ADMIN_TEST_DSN, or build the super_admin_app DSN, reusing the host/port of the test Postgres.

    Host and port come from ``MAINTENANCE_DATABASE_URL`` (falling back to
    ``TEST_DATABASE_URL``, then ``localhost:5432``) so a remapped or throwaway
    Postgres is honoured without also having to set ``SUPER_ADMIN_TEST_DSN``. The
    password is the one ``scripts/create_super_admin_db_role.py`` created the role
    with; there is no default (#1141), and a missing value fails instead of skipping
    so the isolation proof can never silently disappear.
    """
    explicit_dsn = os.getenv("SUPER_ADMIN_TEST_DSN")
    if explicit_dsn:
        return explicit_dsn
    password = os.getenv("SUPER_ADMIN_DB_ROLE_PASSWORD")
    if not password:
        pytest.fail(
            "Set SUPER_ADMIN_DB_ROLE_PASSWORD (the value the role was created with) "
            "or SUPER_ADMIN_TEST_DSN to run the super_admin_app isolation tests."
        )
    host, port = "localhost", 5432
    for var in ("MAINTENANCE_DATABASE_URL", "TEST_DATABASE_URL"):
        url = os.getenv(var)
        if url:
            parsed = urlsplit(url)
            host, port = parsed.hostname or host, parsed.port or port
            break
    return f"postgresql://super_admin_app:{quote(password, safe='')}@{host}:{port}/tombola_test"


class TestSuperAdminRoleIsolation:
    """Test cases proving the DSGVO DB-level isolation for the Super Admin role."""

    def test_super_admin_role_cannot_select_from_org_schema(self, app):
        """Test that the super_admin_app role gets a permission error reading org data."""
        with app.app_context():
            org_id = uuid.uuid4()
            schema_name = f"org_{str(org_id).replace('-', '_')}"
            apply_org_migrations(org_id)

            try:
                conn = psycopg2.connect(_super_admin_dsn())
                try:
                    with conn.cursor() as cursor, pytest.raises(
                        psycopg2.errors.InsufficientPrivilege
                    ):
                        cursor.execute(f"SELECT * FROM {schema_name}.donators")
                finally:
                    conn.rollback()
                    conn.close()
            finally:
                # Always drop the schema, even if the assertion above failed
                # (e.g. a misconfigured super admin DSN raises pytest.Failed
                # instead of InsufficientPrivilege) — otherwise the org
                # schema orphans in the test database.
                engine = get_org_engine(org_id)
                with engine.connect() as db_conn:
                    db_conn.execute(
                        text(f"DROP SCHEMA IF EXISTS {schema_name} CASCADE")
                    )
                    db_conn.commit()
                dispose_org_engine(org_id)

    def test_super_admin_role_can_select_from_shared_schema(self, app, worker_id):
        """Test that the super_admin_app role CAN read the shared (public) schema."""
        if worker_id != "master":
            pytest.skip(
                "super_admin_app's GRANT is fixed to the literal `public` schema at "
                "the Postgres role level (see scripts/create_super_admin_db_role.py) "
                "— it isn't, and shouldn't be, re-granted per pytest-xdist worker "
                "schema (app/conftest.py's _build_test_app). This raw psycopg2 "
                "connection bypasses the Flask app's search_path entirely, so under "
                "xdist the shared tables it's checking for live in this worker's own "
                "test_<worker_id> schema, not public. The isolation guarantee this "
                "test exists to prove (see the sibling "
                "test_super_admin_role_cannot_select_from_org_schema, which is "
                "worker-agnostic and still runs) is unaffected either way."
            )
        conn = psycopg2.connect(_super_admin_dsn())
        try:
            with conn.cursor() as cursor:
                cursor.execute("SELECT COUNT(*) FROM organizations")
                # Should not raise — shared schema is explicitly readable.
                assert cursor.fetchone() is not None
        finally:
            conn.close()
