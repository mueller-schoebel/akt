"""Shared test helpers for the audit broker tests (AT-310).

A regular module (not ``*_test.py``) so several test modules can import it
(pytest's importlib mode does not allow test modules importing each other).
"""

from sqlalchemy import text

from app import db
from app.features.audit_broker.domain.audit_personas import AUDIT_ORG_SLUGS
from app.features.membership.organization.domain.org_test_utils import cleanup_org
from app.features.membership.organization.domain.organization_model import Organization


def patch_marker(monkeypatch, value: str | None) -> str:
    """Fake the database marker seen by the CLI guard and the broker; return the real DB name.

    The real marker is a ``COMMENT ON DATABASE``, shared by every pytest-xdist
    worker; setting it for real would race with other tests, so the audit
    tests replace the lookup instead (``read_database_marker`` itself is
    covered by ``env_accounts_guard_test.py``).
    """
    from app.core.cli import env_accounts_guard

    name = str(db.session.execute(text("SELECT current_database()")).scalar())

    def fake(_session):
        return name, value

    monkeypatch.setattr(env_accounts_guard, "read_database_marker", fake)
    return name


def cleanup_audit_orgs() -> None:
    """Drop the audit orgs' schemas and rows (other tables are wiped by conftest)."""
    db.session.rollback()
    for org in Organization.query.filter(Organization.slug.in_(AUDIT_ORG_SLUGS)).all():
        cleanup_org(org)
