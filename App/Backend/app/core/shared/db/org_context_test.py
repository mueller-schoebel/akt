"""Tests for the per-request org-session hook and accessor."""

import pytest

from app.core.shared.db.org_context import (
    get_current_org_session,
    get_public_org_session,
)
from app.core.shared.exceptions import NotFoundError, PermissionError


class TestOrgContextHook:
    """Test cases for the before_request/teardown_request org-session hook."""

    def test_sets_org_session_for_request_with_organization_id_claim(
        self, client, test_user, auth_headers, test_organization
    ):
        """Test that a request with a User JWT gets a real org-scoped session."""
        # /api/auth/profile is a convenient authenticated endpoint that doesn't
        # itself touch business data — it's enough to prove the hook ran
        # without raising, for a token that DOES carry organization_id.
        response = client.get("/api/auth/profile", headers=auth_headers)

        assert response.status_code == 200

    def test_no_jwt_leaves_org_session_unset(self, client):
        """Test that an unauthenticated request doesn't crash the hook."""
        response = client.get("/api/health")

        assert response.status_code == 200

    def test_cors_preflight_options_request_does_not_crash_the_hook(self, client):
        """Test that a real OPTIONS preflight (no Authorization header) doesn't 500.

        flask_jwt_extended's verify_jwt_in_request() short-circuits for
        OPTIONS before setting up the g._jwt_extended_* attributes get_jwt()
        reads, so a naive unconditional get_jwt() call after it raises a
        bare RuntimeError for every CORS preflight — discovered via manual
        real-browser verification (no existing test previously sent an
        actual OPTIONS request).
        """
        response = client.options("/api/auth/login")

        assert response.status_code == 200

    def test_get_current_org_session_raises_without_org_context(self, app):
        """Test that calling get_current_org_session outside a request with org context raises."""
        with app.test_request_context("/"), pytest.raises(PermissionError):
            get_current_org_session()


class TestGetPublicOrgSession:
    """Test cases for the unauthenticated, slug-based org-session resolver."""

    def test_resolves_session_for_known_slug(self, app, test_organization):
        """A known, active org slug resolves to a usable org-scoped session."""
        with app.app_context():
            session = get_public_org_session(test_organization["slug"])

            assert session is not None
            session.close()

    def test_unknown_slug_raises_not_found(self, app):
        """An unknown org slug raises NotFoundError with a stable error_code."""
        with app.app_context(), pytest.raises(NotFoundError) as exc_info:
            get_public_org_session("does-not-exist")

        assert exc_info.value.error_code == "organization.not_found"

    def test_pwa_disabled_org_raises_permission_error(self, app, test_organization):
        """A known slug whose org has the PWA disabled raises PermissionError (HAP-49)."""
        from app import db
        from app.features.membership.organization.domain.organization_model import (
            Organization,
        )

        with app.app_context():
            org = db.session.get(Organization, test_organization["id"])
            org.pwa_enabled = False
            db.session.commit()

            with pytest.raises(PermissionError) as exc_info:
                get_public_org_session(test_organization["slug"])

            assert exc_info.value.error_code == "organization.pwa_disabled"

    def test_pwa_enabled_org_resolves_normally(self, app, test_organization):
        """A known slug whose org has the PWA enabled resolves without error."""
        from app import db
        from app.features.membership.organization.domain.organization_model import (
            Organization,
        )

        with app.app_context():
            org = db.session.get(Organization, test_organization["id"])
            org.pwa_enabled = True
            db.session.commit()

            session = get_public_org_session(test_organization["slug"])

            assert session is not None
            session.close()
