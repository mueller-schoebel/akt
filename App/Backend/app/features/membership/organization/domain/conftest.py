"""Shared fixtures for organization tests."""

import pytest
from sqlalchemy import text

from app import db
from app.core.shared.db.org_engine import dispose_org_engine, get_org_engine
from app.features.membership.auth.domain.user_model import User
from app.features.membership.organization.domain.organization_model import Organization


def drop_test_organization(app, organization_id):
    """Drop a test-created org's ``org_<uuid>`` schema and engine, then delete its rows.

    The autouse ``cleanup_database`` fixture only truncates default-bind tables, so
    every test that provisions an organization through ``create_organization``
    must drop its schema explicitly. A missing organization is ignored.
    """
    with app.app_context():
        organization = db.session.get(Organization, organization_id)
        if organization is None:
            return
        schema_name = organization.schema_name
        engine = get_org_engine(organization_id)
        with engine.connect() as conn:
            conn.execute(text(f"DROP SCHEMA IF EXISTS {schema_name} CASCADE"))
            conn.commit()
        dispose_org_engine(organization_id)
        User.query.filter_by(organization_id=organization_id).delete()
        db.session.delete(organization)
        db.session.commit()


@pytest.fixture
def org_cleanup(app):
    """Return ``cleanup(organization_id)``, which drops a test-created organization."""
    return lambda organization_id: drop_test_organization(app, organization_id)
