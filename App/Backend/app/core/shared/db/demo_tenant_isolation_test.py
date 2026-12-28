"""Demo-visitor tenant isolation (AT-152 hardening).

The organization context of a request comes only from the JWT ``organization_id``
claim, and ``principal_lookup`` rejects a claim that does not match the user's
own organization. A client-supplied header, path or body must never widen or
switch that context. These tests prove it with a second, seeded organization
that holds data a demo visitor of the first organization must never see.
"""

import uuid
from datetime import timedelta

import pytest
from flask_jwt_extended import create_access_token
from sqlalchemy import text

from app import db
from app.core.config.constants import DEMO_ROLE
from app.core.shared.db.org_engine import (
    dispose_org_engine,
    get_org_engine,
    get_org_session,
)
from app.core.shared.db.org_migrations import apply_org_migrations
from app.features.membership.auth.domain.demo_token import mint_demo_access_token
from app.features.membership.auth.domain.user_model import User
from app.features.membership.organization.domain.demo_seed_data import seed_demo_data
from app.features.membership.organization.domain.organization_model import Organization

FOREIGN_MARKER_PREFIX = "Foreign"


@pytest.fixture
def foreign_org(app):
    """A second organization with seeded data, dropped again after the test."""
    with app.app_context():
        org = Organization(name="Foreign Organization", slug=f"foreign-{uuid.uuid4().hex[:8]}", pwa_enabled=True)
        db.session.add(org)
        db.session.commit()
        apply_org_migrations(org.id)
        session = get_org_session(org.id)
        try:
            seed_demo_data(session, 2026)
            donator_id, donator_name = session.execute(text("SELECT id, name FROM donators ORDER BY id LIMIT 1")).one()
            item_id = session.execute(text("SELECT id FROM items ORDER BY id LIMIT 1")).scalar()
        finally:
            session.close()
        data = {"id": org.id, "slug": org.slug, "donator_id": donator_id, "donator_name": donator_name, "item_id": item_id}

    yield data

    with app.app_context():
        engine = get_org_engine(data["id"])
        with engine.connect() as conn:
            conn.execute(text(f"DROP SCHEMA IF EXISTS org_{str(data['id']).replace('-', '_')} CASCADE"))
            conn.commit()
        dispose_org_engine(data["id"])
        User.query.filter_by(organization_id=data["id"]).delete()
        db.session.delete(db.session.get(Organization, data["id"]))
        db.session.commit()


@pytest.fixture
def demo_visitor(app, test_organization):
    """A demo-role user in the test organization (the visitor's own org) and its token."""
    with app.app_context():
        user = User(
            username="isolation-visitor",
            email="isolation-visitor@example.com",
            role=DEMO_ROLE,
            organization_id=test_organization["id"],
        )
        user.set_password("DemoPass123!")
        db.session.add(user)
        db.session.commit()
        token = mint_demo_access_token(user, timedelta(minutes=5))
        user_id = user.id
    return {"user_id": user_id, "token": token, "org_id": str(test_organization["id"])}


def _bearer(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


class TestDemoVisitorCannotReachForeignOrganization:
    """No request input can select another organization's data."""

    def test_list_contains_only_own_org_data(self, client, demo_visitor, foreign_org):
        response = client.get("/api/donators/", headers=_bearer(demo_visitor["token"]))

        assert response.status_code == 200
        assert foreign_org["donator_name"] not in response.get_data(as_text=True)

    def test_foreign_organization_header_is_ignored(self, client, demo_visitor, foreign_org):
        headers = {
            **_bearer(demo_visitor["token"]),
            "X-Organization-Id": str(foreign_org["id"]),
            "X-Org-Slug": foreign_org["slug"],
            "X-Tenant-Id": str(foreign_org["id"]),
        }

        response = client.get("/api/donators/", headers=headers)

        assert response.status_code == 200
        assert foreign_org["donator_name"] not in response.get_data(as_text=True)

    def test_foreign_record_by_id_is_not_found(self, client, demo_visitor, foreign_org):
        """A foreign donator id must read as 'not found' in the visitor's own org, without leaking its name."""
        response = client.get(
            f"/api/donators/{foreign_org['donator_id']}", headers=_bearer(demo_visitor["token"])
        )

        assert response.status_code == 404
        assert foreign_org["donator_name"] not in response.get_data(as_text=True)

    def test_foreign_org_id_in_body_does_not_redirect_a_write(self, client, demo_visitor, foreign_org):
        """A body field naming the foreign org does not move the write there."""
        response = client.post(
            "/api/blocks",
            headers=_bearer(demo_visitor["token"]),
            json={"organization_id": str(foreign_org["id"]), "name": "Isolation probe", "year": 2026},
        )

        assert response.status_code in (200, 201, 400, 422)
        session = get_org_session(foreign_org["id"])
        try:
            leaked = session.execute(text("SELECT COUNT(*) FROM blocks WHERE name = 'Isolation probe'")).scalar()
        finally:
            session.close()
        assert leaked == 0

    def test_token_with_foreign_org_claim_is_rejected(self, app, client, demo_visitor, foreign_org):
        """A demo user's identity with another org's claim is rejected, not honoured."""
        with app.app_context():
            forged = create_access_token(
                identity=str(demo_visitor["user_id"]),
                additional_claims={
                    "role": DEMO_ROLE,
                    "organization_id": str(foreign_org["id"]),
                    "username": "isolation-visitor",
                },
            )

        response = client.get("/api/donators/", headers=_bearer(forged))

        assert response.status_code == 401
        assert response.get_json()["error_code"] == "auth.token_invalid"
        assert foreign_org["donator_name"] not in response.get_data(as_text=True)
