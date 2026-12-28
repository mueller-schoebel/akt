"""Tests for the shared staging template database (issue #100)."""

import os
from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import create_engine, text

from app.core.anonymize.template_db_fixture import (
    MIGRATION_TIMEOUT_S,
    SERVER_URL,
    STAGING_TEST_TIMEOUT_S,
    drop_run_databases,
    ensure_template,
    new_run_id,
    run_sql,
    scratch_name,
    template_name,
)


@pytest.fixture
def run_id():
    """Id of a pretend test run; its databases are dropped afterwards."""
    value = new_run_id()
    yield value
    drop_run_databases(value)


def databases(run_id):
    """Return the names of all databases that belong to the run."""
    engine = create_engine(SERVER_URL)
    with engine.connect() as conn:
        names = conn.execute(text("SELECT datname FROM pg_database")).scalars().all()
    engine.dispose()
    return {name for name in names if run_id in name}


def test_concurrent_callers_share_one_build(run_id):
    builds = []
    with ThreadPoolExecutor(4) as pool:
        names = list(
            pool.map(lambda _: ensure_template(run_id, builds.append), range(4))
        )
    assert set(names) == {template_name(run_id)} == databases(run_id)
    assert len(builds) == 1


def test_interrupted_build_is_not_used_and_the_next_caller_builds(run_id):
    def interrupted(_url):
        raise RuntimeError("killed")

    with pytest.raises(RuntimeError, match="killed"):
        ensure_template(run_id, interrupted)
    assert template_name(run_id) not in databases(run_id)

    assert ensure_template(run_id, lambda _url: None) in databases(run_id)


def test_end_of_run_drops_leftovers_of_this_run_only(run_id):
    other_run = new_run_id()
    try:
        ensure_template(run_id, lambda _url: None)
        run_sql(f'CREATE DATABASE "{scratch_name(run_id, "t")}"')
        run_sql(f'CREATE DATABASE "{scratch_name(other_run, "t")}"')

        drop_run_databases(run_id)

        assert databases(run_id) == set()
        assert len(databases(other_run)) == 1
    finally:
        drop_run_databases(other_run)


def test_staging_tests_outlast_a_hanging_migration(request, staging_template):
    """pytest-timeout kills the worker, so the subprocess limits must fire first."""
    assert staging_template in databases(os.environ["BACKEND_TEST_RUN_ID"])
    marker = request.node.get_closest_marker("timeout")
    assert marker.args == (STAGING_TEST_TIMEOUT_S,)
    assert 2 * MIGRATION_TIMEOUT_S < STAGING_TEST_TIMEOUT_S
