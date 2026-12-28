"""Shared test helpers for organization-domain tests.

This is a regular (importable) module rather than a ``*_test.py`` test module so
that its helpers can be reused across test modules without one test file
importing another (which pytest's ``importlib`` mode does not support).
"""

from sqlalchemy import select, text

from app import db
from app.core.shared.db.org_engine import dispose_org_engine, get_org_engine
from app.features.membership.auth.domain.token_blacklist_model import TokenBlacklist
from app.features.membership.auth.domain.user_model import User


def cleanup_org(org):
    """Drop a test org's schema, dispose its engine, and delete its row.

    Note:
        The default-bind ``user.organization_id`` foreign key has no
        ``ON DELETE CASCADE`` (verified against real Postgres — see
        ``app/features/membership/auth/domain/user_model.py``), so the org's
        admin ``User`` row(s) must be deleted first or ``db.session.delete(org)``
        raises a ``ForeignKeyViolation``.
    """
    schema_name = org.schema_name
    engine = get_org_engine(org.id)
    with engine.connect() as conn:
        conn.execute(text(f"DROP SCHEMA IF EXISTS {schema_name} CASCADE"))
        conn.commit()
    dispose_org_engine(org.id)
    TokenBlacklist.query.filter(
        TokenBlacklist.user_id.in_(select(User.id).where(User.organization_id == org.id))
    ).delete(synchronize_session=False)
    User.query.filter_by(organization_id=org.id).delete()
    db.session.delete(org)
    db.session.commit()
