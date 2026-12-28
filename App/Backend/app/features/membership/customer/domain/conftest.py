"""Pytest fixtures for customer domain tests."""

import pytest

from app.core.shared.db.org_engine import get_org_session


@pytest.fixture
def org_session(app, test_organization):
    """An org-scoped session, closed on teardown even if the test's assertions fail.

    A bare `session.close()` at the end of a test body is skipped whenever
    an earlier `assert` in that same body raises — leaving the session
    open and blocking `test_organization`'s own schema-drop teardown
    (confirmed empirically: this is not theoretical).
    """
    with app.app_context():
        session = get_org_session(test_organization["id"])
        yield session
        session.close()
