"""Tests for the Super-Admin-only organization management routes."""

from datetime import UTC, datetime, timedelta
from unittest import mock

import pytest
from sqlalchemy import text

from app import db
from app.core.shared.db.org_engine import dispose_org_engine, get_org_engine
from app.features.membership.auth.domain.auth_service import AuthService
from app.features.membership.auth.domain.user_model import User
from app.features.membership.organization.domain.organization_deletion_service import (
    OrganizationDeletionService,
)
from app.features.membership.organization.domain.organization_model import Organization
from app.features.membership.organization.domain.organization_service import (
    OrganizationService,
)
from app.features.membership.super_admin.domain.super_admin_model import SuperAdmin


def _cleanup_org(app, organization_id):
    """Drop a test-created org's Postgres schema and delete its rows.

    Mirrors ``test_organization_service.py``'s ``TestCreateOrganization.
    _cleanup`` — the org's ``org_<uuid>`` schema and its per-org Engine are
    real Postgres resources that the autouse ``cleanup_database`` fixture
    (which only truncates default-bind tables like ``organizations`` and
    ``users``) never touches, so every test that provisions one via
    ``OrganizationService.create_organization`` must drop it explicitly.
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
def super_admin_auth_headers(app):
    """Build auth headers for a freshly created SuperAdmin JWT.

    No ``super_admin_auth_headers`` fixture exists in ``conftest.py`` yet
    (confirmed before writing this) — built inline the same way
    ``test_super_admin_required.py``/``test_super_admin_business_endpoint_
    rejection.py`` already do: create a real ``SuperAdmin`` row, mint
    tokens via ``AuthService.generate_tokens``.
    """
    with app.app_context():
        super_admin = SuperAdmin(username="rootadmin", email="rootadmin@example.com")
        super_admin.set_password("RootPass123!")
        db.session.add(super_admin)
        db.session.commit()
        tokens = AuthService.generate_tokens(super_admin)

    return {
        "Authorization": f"Bearer {tokens['access_token']}",
        "Content-Type": "application/json",
    }


@pytest.fixture
def existing_org(app):
    """Create a real organization (+ admin + schema) for delete/restore tests."""
    with app.app_context():
        organization, _ = OrganizationService.create_organization(
            name="Existing Org",
            slug="existing-org-routes-test",
            admin_username="existingadmin",
            admin_email="existingadmin@example.com",
            admin_password="AdminPass123!",
        )
        organization_id = organization.id

    yield organization_id

    _cleanup_org(app, organization_id)


class TestListOrganizations:
    """Test cases for GET /api/admin/organizations."""

    def test_super_admin_can_list_with_stats(
        self, client, app, super_admin_auth_headers, existing_org
    ):
        """GET returns 200 with a list of orgs, each including a `stats` object."""
        response = client.get(
            "/api/admin/organizations", headers=super_admin_auth_headers
        )

        assert response.status_code == 200
        data = response.get_json()
        assert isinstance(data, list)
        matching = [org for org in data if org["id"] == str(existing_org)]
        assert len(matching) == 1
        assert "stats" in matching[0]
        assert matching[0]["stats"]["user_count"] == 1

    def test_includes_soft_deleted_organizations(
        self, client, app, super_admin_auth_headers, existing_org
    ):
        """Soft-deleted orgs still appear in the list (with deleted_at set)."""
        with app.app_context():
            OrganizationDeletionService.soft_delete_organization(existing_org)

        response = client.get(
            "/api/admin/organizations", headers=super_admin_auth_headers
        )

        assert response.status_code == 200
        data = response.get_json()
        matching = [org for org in data if org["id"] == str(existing_org)]
        assert len(matching) == 1
        assert matching[0]["deleted_at"] is not None

    def test_org_admin_user_gets_403(self, client, admin_auth_headers):
        """A regular org-admin User token gets 403 auth.super_admin_required."""
        response = client.get(
            "/api/admin/organizations", headers=admin_auth_headers
        )

        assert response.status_code == 403
        assert response.get_json()["error_code"] == "auth.super_admin_required"

    def test_non_admin_user_gets_403(self, client, auth_headers):
        """A regular non-admin org User token also gets 403."""
        response = client.get("/api/admin/organizations", headers=auth_headers)

        assert response.status_code == 403
        assert response.get_json()["error_code"] == "auth.super_admin_required"

    def test_unauthenticated_gets_401(self, client):
        """No Authorization header at all gets 401."""
        response = client.get("/api/admin/organizations")

        assert response.status_code == 401


class TestCreateOrganization:
    """Test cases for POST /api/admin/organizations."""

    def test_super_admin_can_create_organization(
        self, client, app, super_admin_auth_headers
    ):
        """POST creates the org+admin and returns it plus a one-time temp_password."""
        payload = {
            "name": "Brand New Verein e.V.",
            "slug": "brand-new-verein-routes-test",
            "admin_username": "brandnewadmin",
            "admin_email": "brandnewadmin@example.com",
        }

        response = client.post(
            "/api/admin/organizations",
            json=payload,
            headers=super_admin_auth_headers,
        )

        try:
            assert response.status_code == 201
            data = response.get_json()
            assert data["organization"]["slug"] == payload["slug"]
            assert data["admin"]["username"] == payload["admin_username"]
            assert "temp_password" in data
            assert isinstance(data["temp_password"], str)
            assert len(data["temp_password"]) > 0

            # The generated temp_password must actually work for the new admin.
            with app.app_context():
                principal = AuthService.authenticate_user(
                    payload["admin_username"],
                    data["temp_password"],
                    org_slug=payload["slug"],
                )
                assert principal.username == payload["admin_username"]
        finally:
            _cleanup_org(app, data["organization"]["id"])

    @pytest.mark.parametrize(
        ("field", "value", "error_code"),
        [
            ("admin_username", "Max Müller", "user.username_invalid"),
            ("admin_email", "not-an-email", "user.email_invalid"),
        ],
    )
    def test_invalid_admin_account_leaves_no_org_and_no_schema(
        self, client, app, super_admin_auth_headers, field, value, error_code
    ):
        """An invalid first admin is refused before the org row or its schema exist (PR #1009 review)."""
        payload = {
            "name": "Ungueltig e.V.", "slug": "ungueltig-ev",
            "admin_username": "validadmin", "admin_email": "validadmin@example.com",
        }

        target = "app.features.membership.organization.domain.organization_service.apply_org_migrations"
        with mock.patch(target) as migrations:
            response = client.post(
                "/api/admin/organizations", json={**payload, field: value}, headers=super_admin_auth_headers
            )

        assert response.status_code == 400
        assert response.get_json()["error_code"] == error_code
        migrations.assert_not_called()  # no org_<uuid> schema was created
        with app.app_context():
            assert Organization.query.filter_by(slug="ungueltig-ev").first() is None

    def test_duplicate_slug_returns_409(
        self, client, app, super_admin_auth_headers, existing_org
    ):
        """POST with a slug already taken by `existing_org` returns 409, not a 500."""
        with app.app_context():
            taken_slug = db.session.get(Organization, existing_org).slug

        response = client.post(
            "/api/admin/organizations",
            json={
                "name": "Duplicate Slug Verein e.V.",
                "slug": taken_slug,
                "admin_username": "dupeadmin",
                "admin_email": "dupeadmin@example.com",
            },
            headers=super_admin_auth_headers,
        )

        assert response.status_code == 409
        assert response.get_json()["error_code"] == "organization.slug_exists"

    def test_non_super_admin_gets_403(self, client, admin_auth_headers):
        """A regular org-admin User token gets 403 on create."""
        payload = {
            "name": "Should Not Be Created",
            "slug": "should-not-be-created",
            "admin_username": "nope",
            "admin_email": "nope@example.com",
        }

        response = client.post(
            "/api/admin/organizations", json=payload, headers=admin_auth_headers
        )

        assert response.status_code == 403
        assert response.get_json()["error_code"] == "auth.super_admin_required"

    def test_unauthenticated_gets_401(self, client):
        """No Authorization header at all gets 401 on create."""
        response = client.post(
            "/api/admin/organizations",
            json={
                "name": "x",
                "slug": "x",
                "admin_username": "x",
                "admin_email": "x@example.com",
            },
        )

        assert response.status_code == 401


class TestCheckSlugAvailability:
    """Test cases for GET /api/admin/organizations/check-slug/<slug>."""

    def test_unused_slug_is_available(self, client, super_admin_auth_headers):
        """A never-used slug is reported as available."""
        response = client.get(
            "/api/admin/organizations/check-slug/totally-unused-slug",
            headers=super_admin_auth_headers,
        )

        assert response.status_code == 200
        assert response.get_json() == {"available": True}

    def test_taken_slug_is_unavailable(
        self, client, app, super_admin_auth_headers, existing_org
    ):
        """An existing organization's slug is reported as unavailable."""
        with app.app_context():
            taken_slug = db.session.get(Organization, existing_org).slug

        response = client.get(
            f"/api/admin/organizations/check-slug/{taken_slug}",
            headers=super_admin_auth_headers,
        )

        assert response.status_code == 200
        assert response.get_json() == {"available": False}

    def test_non_super_admin_gets_403(self, client, admin_auth_headers):
        """A regular org-admin User token gets 403."""
        response = client.get(
            "/api/admin/organizations/check-slug/anything",
            headers=admin_auth_headers,
        )

        assert response.status_code == 403
        assert response.get_json()["error_code"] == "auth.super_admin_required"

    def test_unauthenticated_gets_401(self, client):
        """No Authorization header at all gets 401."""
        response = client.get("/api/admin/organizations/check-slug/anything")

        assert response.status_code == 401


class TestDeleteOrganization:
    """Test cases for DELETE /api/admin/organizations/<id>."""

    def test_super_admin_can_soft_delete(
        self, client, app, super_admin_auth_headers, existing_org
    ):
        """DELETE soft-deletes the org: 200, deleted_at set in the response."""
        response = client.delete(
            f"/api/admin/organizations/{existing_org}",
            headers=super_admin_auth_headers,
        )

        assert response.status_code == 200
        data = response.get_json()
        assert data["deleted_at"] is not None

    def test_already_deleted_returns_400_with_error_code(
        self, client, app, super_admin_auth_headers, existing_org
    ):
        """Deleting an already soft-deleted org returns 400, organization.already_deleted."""
        client.delete(
            f"/api/admin/organizations/{existing_org}",
            headers=super_admin_auth_headers,
        )

        response = client.delete(
            f"/api/admin/organizations/{existing_org}",
            headers=super_admin_auth_headers,
        )

        assert response.status_code == 400
        assert response.get_json()["error_code"] == "organization.already_deleted"

    def test_unknown_id_returns_404(self, client, super_admin_auth_headers):
        """Deleting a nonexistent org id returns 404, organization.not_found."""
        import uuid

        response = client.delete(
            f"/api/admin/organizations/{uuid.uuid4()}",
            headers=super_admin_auth_headers,
        )

        assert response.status_code == 404
        assert response.get_json()["error_code"] == "organization.not_found"

    def test_org_admin_user_gets_403(self, client, admin_auth_headers, existing_org):
        """A regular org-admin User token gets 403 on delete."""
        response = client.delete(
            f"/api/admin/organizations/{existing_org}", headers=admin_auth_headers
        )

        assert response.status_code == 403
        assert response.get_json()["error_code"] == "auth.super_admin_required"

    def test_unauthenticated_gets_401(self, client, existing_org):
        """No Authorization header at all gets 401 on delete."""
        response = client.delete(f"/api/admin/organizations/{existing_org}")

        assert response.status_code == 401

    def test_demo_org_is_hard_deleted_immediately_not_soft_deleted(
        self, client, app, super_admin_auth_headers
    ):
        """DELETE on the demo org hard-deletes it right away (AT-152).

        Manual Super-Admin deletion of the demo org must behave exactly
        like the 24h auto-expiry job — no soft-delete stage, no 30-day
        restore window, since there's nothing worth reviewing in
        disposable demo/sample data.
        """
        with app.app_context():
            organization, _ = OrganizationService.create_organization(
                name="Demo Organisation",
                slug="demo-delete-route-test",
                admin_username="demo-admin",
                admin_email="demo-admin@demo-delete-route-test.example.com",
                admin_password="AdminPass123!",
            )
            organization.is_demo = True
            db.session.commit()
            organization_id = organization.id

        response = client.delete(
            f"/api/admin/organizations/{organization_id}",
            headers=super_admin_auth_headers,
        )

        assert response.status_code == 200

        with app.app_context():
            assert db.session.get(Organization, organization_id) is None


class TestPendingHardDelete:
    """Test cases for the organizations a retention window would delete."""

    def test_deleted_at_carries_the_utc_offset(
        self, client, app, super_admin_auth_headers, existing_org
    ):
        """The list shows the same instant as the organization itself."""
        with app.app_context():
            organization = db.session.get(Organization, existing_org)
            organization.deleted_at = datetime(2020, 11, 30, 23, 30)
            db.session.commit()

        response = client.get(
            "/api/admin/settings/org-retention-days/preview?days=30",
            headers=super_admin_auth_headers,
        )

        listed = {org["id"]: org for org in response.get_json()["organizations"]}
        assert listed[str(existing_org)]["deleted_at"] == "2020-11-30T23:30:00+00:00"


class TestRestoreOrganization:
    """Test cases for POST /api/admin/organizations/<id>/restore."""

    def test_super_admin_can_restore_within_window(
        self, client, app, super_admin_auth_headers, existing_org
    ):
        """Restoring a recently soft-deleted org clears deleted_at: 200."""
        with app.app_context():
            OrganizationDeletionService.soft_delete_organization(existing_org)

        response = client.post(
            f"/api/admin/organizations/{existing_org}/restore",
            headers=super_admin_auth_headers,
        )

        assert response.status_code == 200
        data = response.get_json()
        assert data["deleted_at"] is None

    def test_restore_past_window_returns_400(
        self, client, app, super_admin_auth_headers, existing_org
    ):
        """Restoring past the 30-day window returns 400, organization.restore_window_expired."""
        with app.app_context():
            organization = db.session.get(Organization, existing_org)
            organization.deleted_at = datetime.now(UTC).replace(tzinfo=None) - timedelta(
                days=31
            )
            db.session.commit()

        response = client.post(
            f"/api/admin/organizations/{existing_org}/restore",
            headers=super_admin_auth_headers,
        )

        assert response.status_code == 400
        assert (
            response.get_json()["error_code"]
            == "organization.restore_window_expired"
        )

    def test_restore_active_organization_returns_400(
        self, client, app, super_admin_auth_headers, existing_org
    ):
        """Restoring an org that isn't deleted returns 400, organization.not_deleted."""
        response = client.post(
            f"/api/admin/organizations/{existing_org}/restore",
            headers=super_admin_auth_headers,
        )

        assert response.status_code == 400
        assert response.get_json()["error_code"] == "organization.not_deleted"

    def test_org_admin_user_gets_403(self, client, admin_auth_headers, existing_org):
        """A regular org-admin User token gets 403 on restore."""
        response = client.post(
            f"/api/admin/organizations/{existing_org}/restore",
            headers=admin_auth_headers,
        )

        assert response.status_code == 403
        assert response.get_json()["error_code"] == "auth.super_admin_required"

    def test_unauthenticated_gets_401(self, client, existing_org):
        """No Authorization header at all gets 401 on restore."""
        response = client.post(f"/api/admin/organizations/{existing_org}/restore")

        assert response.status_code == 401


class TestUpdatePwaEnabled:
    """Test cases for PUT /api/admin/organizations/<id>/pwa-enabled (HAP-49)."""

    def test_super_admin_can_enable(
        self, client, app, super_admin_auth_headers, existing_org
    ):
        """PUT with enabled=True flips the org's pwa_enabled flag on: 200."""
        response = client.put(
            f"/api/admin/organizations/{existing_org}/pwa-enabled",
            json={"enabled": True},
            headers=super_admin_auth_headers,
        )

        assert response.status_code == 200
        assert response.get_json()["pwa_enabled"] is True
        with app.app_context():
            assert db.session.get(Organization, existing_org).pwa_enabled is True

    def test_super_admin_can_disable(
        self, client, app, super_admin_auth_headers, existing_org
    ):
        """PUT with enabled=False flips it back off: 200."""
        with app.app_context():
            db.session.get(Organization, existing_org).pwa_enabled = True
            db.session.commit()

        response = client.put(
            f"/api/admin/organizations/{existing_org}/pwa-enabled",
            json={"enabled": False},
            headers=super_admin_auth_headers,
        )

        assert response.status_code == 200
        assert response.get_json()["pwa_enabled"] is False

    def test_rejects_missing_enabled_field(
        self, client, super_admin_auth_headers, existing_org
    ):
        """PUT without an 'enabled' field returns 400 with the matching error_code."""
        response = client.put(
            f"/api/admin/organizations/{existing_org}/pwa-enabled",
            json={},
            headers=super_admin_auth_headers,
        )

        assert response.status_code == 400
        assert response.get_json()["error_code"] == "organization.pwa_enabled_field_invalid"

    def test_rejects_non_boolean_enabled_field(
        self, client, super_admin_auth_headers, existing_org
    ):
        """PUT with a non-boolean 'enabled' value (e.g. an int) returns 400."""
        response = client.put(
            f"/api/admin/organizations/{existing_org}/pwa-enabled",
            json={"enabled": 1},
            headers=super_admin_auth_headers,
        )

        assert response.status_code == 400
        assert response.get_json()["error_code"] == "organization.pwa_enabled_field_invalid"

    def test_unknown_organization_returns_404(self, client, super_admin_auth_headers):
        """PUT for a non-existent organization id returns 404."""
        response = client.put(
            "/api/admin/organizations/00000000-0000-0000-0000-000000000000/pwa-enabled",
            json={"enabled": True},
            headers=super_admin_auth_headers,
        )

        assert response.status_code == 404
        assert response.get_json()["error_code"] == "organization.not_found"

    def test_org_admin_user_gets_403(self, client, admin_auth_headers, existing_org):
        """A regular org-admin User token gets 403."""
        response = client.put(
            f"/api/admin/organizations/{existing_org}/pwa-enabled",
            json={"enabled": True},
            headers=admin_auth_headers,
        )

        assert response.status_code == 403
        assert response.get_json()["error_code"] == "auth.super_admin_required"

    def test_unauthenticated_gets_401(self, client, existing_org):
        """No Authorization header at all gets 401."""
        response = client.put(
            f"/api/admin/organizations/{existing_org}/pwa-enabled",
            json={"enabled": True},
        )

        assert response.status_code == 401


class TestDemoFeatureSettings:
    """Test cases for GET/PUT /api/admin/settings/demo-feature."""

    def test_get_default_is_true(self, client, super_admin_auth_headers):
        """GET returns 200 with demo_feature_enabled=True when unset."""
        response = client.get(
            "/api/admin/settings/demo-feature",
            headers=super_admin_auth_headers,
        )

        assert response.status_code == 200
        data = response.get_json()
        assert data["demo_feature_enabled"] is True

    def test_get_after_put_reflects_new_value(
        self, client, super_admin_auth_headers
    ):
        """After PUT sets enabled=False, GET returns False."""
        # First, set it to False
        put_response = client.put(
            "/api/admin/settings/demo-feature",
            json={"enabled": False},
            headers=super_admin_auth_headers,
        )

        assert put_response.status_code == 200
        put_data = put_response.get_json()
        assert put_data["demo_feature_enabled"] is False

        # Then, GET should reflect False
        get_response = client.get(
            "/api/admin/settings/demo-feature",
            headers=super_admin_auth_headers,
        )

        assert get_response.status_code == 200
        get_data = get_response.get_json()
        assert get_data["demo_feature_enabled"] is False

    def test_put_updates_and_returns_new_value(self, client, super_admin_auth_headers):
        """PUT accepts {"enabled": bool}, updates the setting, returns updated value."""
        response = client.put(
            "/api/admin/settings/demo-feature",
            json={"enabled": True},
            headers=super_admin_auth_headers,
        )

        assert response.status_code == 200
        data = response.get_json()
        assert data["demo_feature_enabled"] is True

    def test_get_non_super_admin_gets_403(self, client, admin_auth_headers):
        """A regular org-admin User token gets 403 on GET."""
        response = client.get(
            "/api/admin/settings/demo-feature",
            headers=admin_auth_headers,
        )

        assert response.status_code == 403
        assert response.get_json()["error_code"] == "auth.super_admin_required"

    def test_put_non_super_admin_gets_403(self, client, admin_auth_headers):
        """A regular org-admin User token gets 403 on PUT."""
        response = client.put(
            "/api/admin/settings/demo-feature",
            json={"enabled": False},
            headers=admin_auth_headers,
        )

        assert response.status_code == 403
        assert response.get_json()["error_code"] == "auth.super_admin_required"

    def test_get_unauthenticated_gets_401(self, client):
        """No Authorization header on GET gets 401."""
        response = client.get("/api/admin/settings/demo-feature")

        assert response.status_code == 401

    def test_put_unauthenticated_gets_401(self, client):
        """No Authorization header on PUT gets 401."""
        response = client.put(
            "/api/admin/settings/demo-feature",
            json={"enabled": False},
        )

        assert response.status_code == 401

    def test_put_missing_enabled_field_returns_400(self, client, super_admin_auth_headers):
        """PUT with no 'enabled' field returns 400, not a silent default.

        Flask-RESTX's @expect() is documentation only, not runtime
        enforcement — found during AT-152's whole-branch review that a
        missing/malformed field previously defaulted to True silently.
        """
        response = client.put(
            "/api/admin/settings/demo-feature",
            json={},
            headers=super_admin_auth_headers,
        )

        assert response.status_code == 400
        assert response.get_json()["error_code"] == "demo.enabled_field_invalid"

    def test_put_non_boolean_enabled_field_returns_400(self, client, super_admin_auth_headers):
        """PUT with a non-boolean 'enabled' value (e.g. an int) returns 400."""
        response = client.put(
            "/api/admin/settings/demo-feature",
            json={"enabled": 1},
            headers=super_admin_auth_headers,
        )

        assert response.status_code == 400
        assert response.get_json()["error_code"] == "demo.enabled_field_invalid"


class TestPlatformStats:
    """Test cases for GET /api/admin/organizations/platform-stats."""

    def test_super_admin_gets_platform_stats(self, client, super_admin_auth_headers):
        """A super admin gets the platform-wide stats shape back."""
        response = client.get(
            "/api/admin/organizations/platform-stats", headers=super_admin_auth_headers
        )

        assert response.status_code == 200
        data = response.get_json()
        assert "total_customer_accounts" in data
        assert "cross_org_customer_rate" in data
        assert "active_web_push_subscribers" in data

    def test_org_admin_user_gets_403(self, client, admin_auth_headers):
        """A regular org-admin User token gets 403 auth.super_admin_required."""
        response = client.get(
            "/api/admin/organizations/platform-stats", headers=admin_auth_headers
        )

        assert response.status_code == 403
        assert response.get_json()["error_code"] == "auth.super_admin_required"

    def test_unauthenticated_gets_401(self, client):
        """No Authorization header at all gets 401."""
        response = client.get("/api/admin/organizations/platform-stats")

        assert response.status_code == 401


class TestUsageStats:
    """Test cases for GET /api/admin/organizations/usage-stats (AT-154)."""

    def test_super_admin_gets_usage_stats(self, client, super_admin_auth_headers):
        """A super admin gets the usage-stats shape back."""
        response = client.get(
            "/api/admin/organizations/usage-stats", headers=super_admin_auth_headers
        )

        assert response.status_code == 200
        data = response.get_json()
        assert "active_organizations" in data
        assert "events_by_type" in data
        assert len(data["draws_per_month"]) == 12
        assert set(data["organization_states"]) == {"created", "active", "soft_deleted", "demo"}

    def test_org_admin_user_gets_403(self, client, admin_auth_headers):
        """A regular org-admin User token gets 403 auth.super_admin_required."""
        response = client.get(
            "/api/admin/organizations/usage-stats", headers=admin_auth_headers
        )

        assert response.status_code == 403
        assert response.get_json()["error_code"] == "auth.super_admin_required"

    def test_unauthenticated_gets_401(self, client):
        """No Authorization header at all gets 401."""
        response = client.get("/api/admin/organizations/usage-stats")

        assert response.status_code == 401


class TestDemoOrgPwaDefaultSetting:
    """Test cases for GET/PUT /api/admin/settings/demo-org-pwa-default (AT-233)."""

    URL = "/api/admin/settings/demo-org-pwa-default"

    def test_get_default_is_true(self, client, super_admin_auth_headers):
        """GET returns 200 with demo_org_pwa_default_enabled=True when unset."""
        response = client.get(self.URL, headers=super_admin_auth_headers)

        assert response.status_code == 200
        assert response.get_json()["demo_org_pwa_default_enabled"] is True

    def test_get_after_put_reflects_new_value(self, client, super_admin_auth_headers):
        """After PUT sets enabled=False, GET returns False."""
        put_response = client.put(
            self.URL, json={"enabled": False}, headers=super_admin_auth_headers
        )
        assert put_response.status_code == 200
        assert put_response.get_json()["demo_org_pwa_default_enabled"] is False

        get_response = client.get(self.URL, headers=super_admin_auth_headers)
        assert get_response.get_json()["demo_org_pwa_default_enabled"] is False

    def test_put_rejects_missing_enabled_field(self, client, super_admin_auth_headers):
        """PUT without 'enabled' returns 400 with the matching error_code."""
        response = client.put(self.URL, json={}, headers=super_admin_auth_headers)
        assert response.status_code == 400
        assert response.get_json()["error_code"] == "demo_org_pwa_default.enabled_field_invalid"

    def test_put_rejects_non_boolean_enabled_field(self, client, super_admin_auth_headers):
        """PUT with a non-boolean 'enabled' value returns 400."""
        response = client.put(
            self.URL, json={"enabled": "yes"}, headers=super_admin_auth_headers
        )
        assert response.status_code == 400
        assert response.get_json()["error_code"] == "demo_org_pwa_default.enabled_field_invalid"

    def test_non_super_admin_gets_403(self, client, admin_auth_headers):
        """A regular org-admin User token gets 403 on GET and PUT."""
        assert client.get(self.URL, headers=admin_auth_headers).status_code == 403
        response = client.put(self.URL, json={"enabled": False}, headers=admin_auth_headers)
        assert response.status_code == 403
        assert response.get_json()["error_code"] == "auth.super_admin_required"


class TestXlsxImportFeatureSetting:
    """Test cases for GET/PUT /api/admin/settings/xlsx-import."""

    def test_get_default_is_false(self, client, super_admin_auth_headers):
        """GET returns 200 with xlsx_import_enabled=False when unset."""
        response = client.get(
            "/api/admin/settings/xlsx-import",
            headers=super_admin_auth_headers,
        )

        assert response.status_code == 200
        data = response.get_json()
        assert data["xlsx_import_enabled"] is False

    def test_get_after_put_reflects_new_value(self, client, super_admin_auth_headers):
        """After PUT sets enabled=True, GET returns True."""
        put_response = client.put(
            "/api/admin/settings/xlsx-import",
            json={"enabled": True},
            headers=super_admin_auth_headers,
        )
        assert put_response.status_code == 200
        assert put_response.get_json()["xlsx_import_enabled"] is True

        get_response = client.get(
            "/api/admin/settings/xlsx-import",
            headers=super_admin_auth_headers,
        )
        assert get_response.status_code == 200
        assert get_response.get_json()["xlsx_import_enabled"] is True

    def test_put_rejects_missing_enabled_field(self, client, super_admin_auth_headers):
        """PUT without an 'enabled' field returns 400 with the matching error_code."""
        response = client.put(
            "/api/admin/settings/xlsx-import",
            json={},
            headers=super_admin_auth_headers,
        )
        assert response.status_code == 400
        assert response.get_json()["error_code"] == "xlsx_import.enabled_field_invalid"

    def test_put_rejects_non_boolean_enabled_field(self, client, super_admin_auth_headers):
        """PUT with a non-boolean 'enabled' value (e.g. an int) returns 400."""
        response = client.put(
            "/api/admin/settings/xlsx-import",
            json={"enabled": 1},
            headers=super_admin_auth_headers,
        )
        assert response.status_code == 400
        assert response.get_json()["error_code"] == "xlsx_import.enabled_field_invalid"

    def test_get_non_super_admin_gets_403(self, client, admin_auth_headers):
        """A regular org-admin User token gets 403 on GET.

        This is exactly why the org-readable
        ``GET /api/donators/import/status`` exists — see
        ``donator_import/api/routes_test.py``.
        """
        response = client.get(
            "/api/admin/settings/xlsx-import",
            headers=admin_auth_headers,
        )
        assert response.status_code == 403
        assert response.get_json()["error_code"] == "auth.super_admin_required"


class TestDemoOrgLifetimeSetting:
    """Test cases for GET/PUT /api/admin/settings/demo-org-lifetime (AT-215)."""

    def test_get_default_is_60(self, client, super_admin_auth_headers):
        """GET returns 200 with demo_org_lifetime_minutes=60 when unset."""
        response = client.get(
            "/api/admin/settings/demo-org-lifetime",
            headers=super_admin_auth_headers,
        )

        assert response.status_code == 200
        assert response.get_json()["demo_org_lifetime_minutes"] == 60

    def test_get_after_put_reflects_new_value(self, client, super_admin_auth_headers):
        """After PUT sets 30, GET returns 30."""
        put_response = client.put(
            "/api/admin/settings/demo-org-lifetime",
            json={"demo_org_lifetime_minutes": 30},
            headers=super_admin_auth_headers,
        )
        assert put_response.status_code == 200
        assert put_response.get_json()["demo_org_lifetime_minutes"] == 30

        get_response = client.get(
            "/api/admin/settings/demo-org-lifetime",
            headers=super_admin_auth_headers,
        )
        assert get_response.status_code == 200
        assert get_response.get_json()["demo_org_lifetime_minutes"] == 30

    def test_put_rejects_missing_field(self, client, super_admin_auth_headers):
        """PUT without a 'demo_org_lifetime_minutes' field returns 400."""
        response = client.put(
            "/api/admin/settings/demo-org-lifetime",
            json={},
            headers=super_admin_auth_headers,
        )
        assert response.status_code == 400
        assert response.get_json()["error_code"] == "demo_org_lifetime.minutes_field_invalid"

    def test_put_rejects_non_integer_field(self, client, super_admin_auth_headers):
        """PUT with a non-integer value (e.g. a string) returns 400."""
        response = client.put(
            "/api/admin/settings/demo-org-lifetime",
            json={"demo_org_lifetime_minutes": "30"},
            headers=super_admin_auth_headers,
        )
        assert response.status_code == 400
        assert response.get_json()["error_code"] == "demo_org_lifetime.minutes_field_invalid"

    def test_put_rejects_zero(self, client, super_admin_auth_headers):
        """PUT with 0 returns 400 — the lifetime must be positive."""
        response = client.put(
            "/api/admin/settings/demo-org-lifetime",
            json={"demo_org_lifetime_minutes": 0},
            headers=super_admin_auth_headers,
        )
        assert response.status_code == 400
        assert response.get_json()["error_code"] == "demo_org_lifetime.minutes_field_invalid"

    def test_put_rejects_negative_value(self, client, super_admin_auth_headers):
        """PUT with a negative value returns 400."""
        response = client.put(
            "/api/admin/settings/demo-org-lifetime",
            json={"demo_org_lifetime_minutes": -5},
            headers=super_admin_auth_headers,
        )
        assert response.status_code == 400
        assert response.get_json()["error_code"] == "demo_org_lifetime.minutes_field_invalid"

    def test_put_rejects_boolean_value(self, client, super_admin_auth_headers):
        """PUT with a boolean value returns 400 (Python bool is an int subclass)."""
        response = client.put(
            "/api/admin/settings/demo-org-lifetime",
            json={"demo_org_lifetime_minutes": True},
            headers=super_admin_auth_headers,
        )
        assert response.status_code == 400
        assert response.get_json()["error_code"] == "demo_org_lifetime.minutes_field_invalid"

    def test_get_non_super_admin_gets_403(self, client, admin_auth_headers):
        """A regular org-admin User token gets 403 on GET."""
        response = client.get(
            "/api/admin/settings/demo-org-lifetime",
            headers=admin_auth_headers,
        )
        assert response.status_code == 403
        assert response.get_json()["error_code"] == "auth.super_admin_required"

    def test_put_non_super_admin_gets_403(self, client, admin_auth_headers):
        """A regular org-admin User token gets 403 on PUT."""
        response = client.put(
            "/api/admin/settings/demo-org-lifetime",
            json={"demo_org_lifetime_minutes": 30},
            headers=admin_auth_headers,
        )
        assert response.status_code == 403
        assert response.get_json()["error_code"] == "auth.super_admin_required"

    def test_get_unauthenticated_gets_401(self, client):
        """No Authorization header on GET gets 401."""
        response = client.get("/api/admin/settings/demo-org-lifetime")
        assert response.status_code == 401

    def test_put_unauthenticated_gets_401(self, client):
        """No Authorization header on PUT gets 401."""
        response = client.put(
            "/api/admin/settings/demo-org-lifetime",
            json={"demo_org_lifetime_minutes": 30},
        )
        assert response.status_code == 401


class TestOrgRetentionDaysSetting:
    """Test cases for GET/PUT /api/admin/settings/org-retention-days (AT-216)."""

    def test_get_default_is_30(self, client, super_admin_auth_headers):
        """GET returns 200 with org_retention_days=30 when unset."""
        response = client.get(
            "/api/admin/settings/org-retention-days",
            headers=super_admin_auth_headers,
        )

        assert response.status_code == 200
        assert response.get_json()["org_retention_days"] == 30

    def test_get_after_put_reflects_new_value(self, client, super_admin_auth_headers):
        """After PUT sets 14, GET returns 14."""
        put_response = client.put(
            "/api/admin/settings/org-retention-days",
            json={"org_retention_days": 14},
            headers=super_admin_auth_headers,
        )
        assert put_response.status_code == 200
        assert put_response.get_json()["org_retention_days"] == 14

        get_response = client.get(
            "/api/admin/settings/org-retention-days",
            headers=super_admin_auth_headers,
        )
        assert get_response.status_code == 200
        assert get_response.get_json()["org_retention_days"] == 14

    def test_put_rejects_missing_field(self, client, super_admin_auth_headers):
        """PUT without an 'org_retention_days' field returns 400."""
        response = client.put(
            "/api/admin/settings/org-retention-days",
            json={},
            headers=super_admin_auth_headers,
        )
        assert response.status_code == 400
        assert response.get_json()["error_code"] == "org_retention.days_field_invalid"

    def test_put_rejects_non_integer_field(self, client, super_admin_auth_headers):
        """PUT with a non-integer value (e.g. a string) returns 400."""
        response = client.put(
            "/api/admin/settings/org-retention-days",
            json={"org_retention_days": "30"},
            headers=super_admin_auth_headers,
        )
        assert response.status_code == 400
        assert response.get_json()["error_code"] == "org_retention.days_field_invalid"

    def test_put_rejects_zero(self, client, super_admin_auth_headers):
        """PUT with 0 returns 400 — the retention window must be positive."""
        response = client.put(
            "/api/admin/settings/org-retention-days",
            json={"org_retention_days": 0},
            headers=super_admin_auth_headers,
        )
        assert response.status_code == 400
        assert response.get_json()["error_code"] == "org_retention.days_field_invalid"

    def test_put_rejects_negative_value(self, client, super_admin_auth_headers):
        """PUT with a negative value returns 400."""
        response = client.put(
            "/api/admin/settings/org-retention-days",
            json={"org_retention_days": -5},
            headers=super_admin_auth_headers,
        )
        assert response.status_code == 400
        assert response.get_json()["error_code"] == "org_retention.days_field_invalid"

    def test_put_rejects_boolean_value(self, client, super_admin_auth_headers):
        """PUT with a boolean value returns 400 (Python bool is an int subclass)."""
        response = client.put(
            "/api/admin/settings/org-retention-days",
            json={"org_retention_days": True},
            headers=super_admin_auth_headers,
        )
        assert response.status_code == 400
        assert response.get_json()["error_code"] == "org_retention.days_field_invalid"

    def test_get_non_super_admin_gets_403(self, client, admin_auth_headers):
        """A regular org-admin User token gets 403 on GET."""
        response = client.get(
            "/api/admin/settings/org-retention-days",
            headers=admin_auth_headers,
        )
        assert response.status_code == 403
        assert response.get_json()["error_code"] == "auth.super_admin_required"

    def test_put_non_super_admin_gets_403(self, client, admin_auth_headers):
        """A regular org-admin User token gets 403 on PUT."""
        response = client.put(
            "/api/admin/settings/org-retention-days",
            json={"org_retention_days": 14},
            headers=admin_auth_headers,
        )
        assert response.status_code == 403
        assert response.get_json()["error_code"] == "auth.super_admin_required"

    def test_get_unauthenticated_gets_401(self, client):
        """No Authorization header on GET gets 401."""
        response = client.get("/api/admin/settings/org-retention-days")
        assert response.status_code == 401

    def test_put_unauthenticated_gets_401(self, client):
        """No Authorization header on PUT gets 401."""
        response = client.put(
            "/api/admin/settings/org-retention-days",
            json={"org_retention_days": 14},
        )
        assert response.status_code == 401


class TestOrgRetentionDaysPreview:
    """Test cases for GET /api/admin/settings/org-retention-days/preview (AT-216)."""

    URL = "/api/admin/settings/org-retention-days/preview"

    def _soft_delete(self, app, org_id, days_ago):
        with app.app_context():
            organization = db.session.get(Organization, org_id)
            organization.deleted_at = datetime.now(UTC).replace(tzinfo=None) - timedelta(
                days=days_ago
            )
            db.session.commit()

    def test_lists_orgs_the_window_would_delete_now(
        self, client, app, super_admin_auth_headers, existing_org
    ):
        """An org soft-deleted 10 days ago is listed for a 7-day window, not a 30-day one."""
        self._soft_delete(app, existing_org, days_ago=10)

        short = client.get(f"{self.URL}?days=7", headers=super_admin_auth_headers)
        long = client.get(f"{self.URL}?days=30", headers=super_admin_auth_headers)

        assert short.status_code == 200
        assert [o["id"] for o in short.get_json()["organizations"]] == [str(existing_org)]
        assert long.get_json()["organizations"] == []

    def test_does_not_list_active_orgs(self, client, super_admin_auth_headers, existing_org):
        """Organizations that are not soft-deleted are never listed."""
        response = client.get(f"{self.URL}?days=1", headers=super_admin_auth_headers)

        assert response.get_json()["organizations"] == []

    def test_preview_has_no_side_effects(
        self, client, app, super_admin_auth_headers, existing_org
    ):
        """Previewing does not change the stored setting or delete anything."""
        self._soft_delete(app, existing_org, days_ago=10)

        client.get(f"{self.URL}?days=1", headers=super_admin_auth_headers)

        setting = client.get(
            "/api/admin/settings/org-retention-days", headers=super_admin_auth_headers
        )
        assert setting.get_json()["org_retention_days"] == 30
        with app.app_context():
            assert db.session.get(Organization, existing_org) is not None

    @pytest.mark.parametrize("query", ["", "?days=0", "?days=-3", "?days=abc"])
    def test_rejects_invalid_days(self, client, super_admin_auth_headers, query):
        """Missing, non-positive or non-numeric 'days' returns 400."""
        response = client.get(f"{self.URL}{query}", headers=super_admin_auth_headers)

        assert response.status_code == 400
        assert response.get_json()["error_code"] == "org_retention.days_field_invalid"

    def test_non_super_admin_gets_403(self, client, admin_auth_headers):
        """A regular org-admin token gets 403."""
        response = client.get(f"{self.URL}?days=7", headers=admin_auth_headers)

        assert response.status_code == 403
