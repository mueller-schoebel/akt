"""Shared fixtures for ``app/core`` tests: staging databases for AT-260 anonymization tests.

The anonymizer works on a *separate* database, never on the app's test database, so
these fixtures create their own databases on the same server
(``CREATE DATABASE ... TEMPLATE``) and drop them afterwards.
"""

import os
import subprocess
import sys
import uuid
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app.core.anonymize.config import STAGING_MARKER
from app.core.anonymize.staging_constants import ORG_ID

BACKEND_DIR = Path(__file__).resolve().parents[2]
SERVER_URL = os.getenv(
    "TEST_DATABASE_URL", "postgresql://tombola@localhost:5432/tombola_test"
)


def _with_db(name: str) -> str:
    return make_url(SERVER_URL).set(database=name).render_as_string(hide_password=False)


def _admin(sql: str) -> None:
    engine = create_engine(SERVER_URL, isolation_level="AUTOCOMMIT")
    with engine.connect() as conn:
        conn.execute(text(sql))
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
        timeout=240,
    )


@pytest.fixture(scope="session")
def template_db_url():
    """Database migrated by Alembic (default@head) plus one ``org_<uuid>`` schema."""
    name = f"anon_tpl_{uuid.uuid4().hex[:10]}"
    _admin(f'CREATE DATABASE "{name}"')
    url = _with_db(name)
    try:
        _flask(url, "db", "upgrade", "default@head")
        engine = create_engine(url)
        with engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO organizations (id, name, slug, created_at) "
                    "VALUES (:i, 'Verein', 'verein', now())"
                ),
                {"i": str(ORG_ID)},
            )
        engine.dispose()
        _flask(url, "migrate-org-schemas")
        yield url
    finally:
        _admin(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')


@pytest.fixture
def staging_db_url(template_db_url):
    """Fresh copy of the template carrying the staging marker; dropped afterwards."""
    name = f"anon_t_{uuid.uuid4().hex[:10]}"
    _admin(f'CREATE DATABASE "{name}" TEMPLATE "{make_url(template_db_url).database}"')
    _admin(f"COMMENT ON DATABASE \"{name}\" IS '{STAGING_MARKER}'")
    try:
        yield _with_db(name)
    finally:
        _admin(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')


@pytest.fixture
def staging_engine(staging_db_url):
    """Engine on the staging copy."""
    engine = create_engine(staging_db_url)
    yield engine
    engine.dispose()
