"""``lock_rows`` bounds only the lock statement (#1049).

The race tests (``customer_deletion_draw_race_test``,
``year_guard_draw_race_test``) cover the timeout itself with real row locks;
these pin that the rest of the transaction keeps its own ``lock_timeout`` and
that other database errors are not turned into ``LockTimeoutError``.
"""

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import OperationalError

from app.core.shared.db.lock_timeout import lock_rows
from app.core.shared.db.org_engine import get_org_session
from app.core.shared.exceptions import LockTimeoutError


@pytest.fixture
def org_session(app, test_organization):
    """An org session of the test organization, closed on teardown."""
    with app.app_context():
        session = get_org_session(test_organization["id"])
        yield session
        session.close()


def _lock_timeout(session):
    return session.execute(text("SHOW lock_timeout")).scalar_one()


def test_sets_the_configured_timeout_and_restores_the_previous_one(
    app, monkeypatch, org_session
):
    monkeypatch.setitem(app.config, "DB_LOCK_TIMEOUT_MS", 1234)
    org_session.execute(text("SET LOCAL lock_timeout = '7s'"))

    inside = lock_rows(
        org_session,
        select(func.current_setting("lock_timeout")),
        error_code="draw.in_progress",
        message="busy",
    )
    after = _lock_timeout(org_session)
    org_session.rollback()

    assert inside == ["1234ms"]
    assert after == "7s"


def test_other_database_errors_pass_through(org_session):
    org_session.execute(text("SET LOCAL statement_timeout = '50ms'"))

    with pytest.raises(OperationalError) as caught:
        lock_rows(
            org_session, select(func.pg_sleep(1)), error_code="draw.in_progress", message="busy"
        )
    org_session.rollback()

    assert not isinstance(caught.value, LockTimeoutError)
