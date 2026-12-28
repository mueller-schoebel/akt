"""Shared fixtures for ``app/core`` tests: staging databases for AT-260 anonymization tests.

The anonymizer works on a *separate* database, never on the app's test database, so
these fixtures create their own databases on the same server
(``CREATE DATABASE ... TEMPLATE``) and drop them afterwards.
"""

import os

import pytest
from sqlalchemy import create_engine

from app.core.anonymize.config import STAGING_MARKER
from app.core.anonymize.template_db_fixture import (
    RUN_ID_VAR,
    STAGING_TEST_TIMEOUT_S,
    database_url,
    ensure_template,
    run_sql,
    scratch_name,
)


def pytest_collection_modifyitems(items):
    """Give every test that may build or wait for the staging template a longer timeout."""
    for item in items:
        if "staging_template" in getattr(item, "fixturenames", ()):
            item.add_marker(pytest.mark.timeout(STAGING_TEST_TIMEOUT_S))


@pytest.fixture(scope="session")
def staging_template():
    """Name of the migrated template database, shared by all workers of this run.

    ``app/conftest.py`` drops it when the run ends: a worker cannot know whether
    another one still needs it.
    """
    return ensure_template(os.environ[RUN_ID_VAR])


@pytest.fixture
def staging_db_url(staging_template):
    """Fresh copy of the template carrying the staging marker; dropped afterwards."""
    name = scratch_name(os.environ[RUN_ID_VAR], "t")
    run_sql(f'CREATE DATABASE "{name}" TEMPLATE "{staging_template}"')
    try:
        run_sql(f"COMMENT ON DATABASE \"{name}\" IS '{STAGING_MARKER}'")
        yield database_url(name)
    finally:
        run_sql(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')


@pytest.fixture
def staging_engine(staging_db_url):
    """Engine on the staging copy."""
    engine = create_engine(staging_db_url)
    yield engine
    engine.dispose()
