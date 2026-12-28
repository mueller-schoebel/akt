"""Build the migrated staging template database once per test run (issue #100).

Migrating the template takes two ``flask`` subprocesses. When every pytest-xdist
worker built its own, 12 workers competed for Postgres and the setup grew past the
per-test timeout. pytest-timeout then ends the process with ``os._exit(1)``, which
xdist reports as a crashed worker, and each replacement started another build.
"""

import os
import subprocess  # nosec B404 - fixed argv, test code only
import sys
import uuid
from collections.abc import Callable
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app.core.anonymize.staging_constants import ORG_ID

BACKEND_DIR = Path(__file__).resolve().parents[3]
SERVER_URL = os.getenv(
    "TEST_DATABASE_URL", "postgresql://tombola@localhost:5432/tombola_test"
)

# Set by the process that starts the run (app/conftest.py) and inherited by the workers.
RUN_ID_VAR = "BACKEND_TEST_RUN_ID"

# Limit of one migration command. A test may run both commands or wait for another
# worker that does, so the test limit is above their sum: a hanging command then fails
# with TimeoutExpired instead of taking the whole worker down.
MIGRATION_TIMEOUT_S = 240
STAGING_TEST_TIMEOUT_S = 600


def new_run_id() -> str:
    """Return a new id for the databases of one test run."""
    return uuid.uuid4().hex[:10]


def database_url(name: str) -> str:
    """Return the URL of a database on the test server."""
    return make_url(SERVER_URL).set(database=name).render_as_string(hide_password=False)


def template_name(run_id: str) -> str:
    """Return the name of the finished template database of a run."""
    return f"anon_tpl_{run_id}"


def scratch_name(run_id: str, kind: str) -> str:
    """Return a unique database name that ``drop_run_databases`` recognises."""
    return f"anon_{kind}_{run_id}_{uuid.uuid4().hex[:10]}"


def run_sql(sql: str) -> None:
    """Run one statement outside a transaction on the test server."""
    engine = create_engine(SERVER_URL, isolation_level="AUTOCOMMIT")
    try:
        with engine.connect() as conn:
            conn.execute(text(sql))
    finally:
        engine.dispose()


def _flask(url: str, *args: str) -> None:
    env = {
        **os.environ,
        "FLASK_APP": "app.py",
        "FLASK_ENV": "testing",
        "SECRET_KEY": "test-secret",
        "JWT_SECRET_KEY": "test-jwt",  # nosec B105
        "DATABASE_URL": url,
    }
    subprocess.run(  # noqa: S603  # nosec B603
        [sys.executable, "-m", "flask", *args],
        cwd=BACKEND_DIR,
        env=env,
        check=True,
        capture_output=True,
        timeout=MIGRATION_TIMEOUT_S,
    )


def migrate_template(url: str) -> None:
    """Migrate an empty database to ``default@head`` plus one ``org_<uuid>`` schema."""
    _flask(url, "db", "upgrade", "default@head")
    engine = create_engine(url)
    try:
        with engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO organizations (id, name, slug, created_at) "
                    "VALUES (:i, 'Verein', 'verein', now())"
                ),
                {"i": str(ORG_ID)},
            )
    finally:
        engine.dispose()
    _flask(url, "migrate-org-schemas")


def ensure_template(
    run_id: str, migrate: Callable[[str], None] = migrate_template
) -> str:
    """Return the name of this run's template database; the first caller builds it.

    The other workers wait on a Postgres advisory lock. Postgres releases it when the
    holder's connection ends, so a killed builder does not block the run. A build uses
    its own scratch name and is renamed when it is complete: a database with the final
    name is always finished, and an interrupted build is never mistaken for one.

    Args:
        run_id: Id shared by all workers of the run.
        migrate: Fills the empty database behind the given URL.

    Returns:
        The database name.
    """
    name = template_name(run_id)
    engine = create_engine(SERVER_URL, isolation_level="AUTOCOMMIT")
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT pg_advisory_lock(hashtext(:n))"), {"n": name})
            exists = conn.execute(
                text("SELECT 1 FROM pg_database WHERE datname = :n"), {"n": name}
            ).scalar()
            if not exists:
                building = scratch_name(run_id, "build")
                conn.execute(text(f'CREATE DATABASE "{building}"'))
                migrate(database_url(building))
                conn.execute(text(f'ALTER DATABASE "{building}" RENAME TO "{name}"'))
    finally:
        # Closes the connection, which also releases the lock.
        engine.dispose()
    return name


def drop_run_databases(run_id: str) -> None:
    """Drop every database of this run, including those that killed workers left behind."""
    engine = create_engine(SERVER_URL, isolation_level="AUTOCOMMIT")
    try:
        with engine.connect() as conn:
            rows = conn.execute(
                text(
                    "SELECT datname FROM pg_database "
                    "WHERE starts_with(datname, 'anon_') AND strpos(datname, :r) > 0"
                ),
                {"r": f"_{run_id}"},
            ).all()
            for (name,) in rows:
                conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
    finally:
        engine.dispose()
