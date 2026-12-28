"""Tests for the super_admin_required decorator."""

import pytest

from app import db
from app.core.shared.exceptions import PermissionError as AppPermissionError
from app.core.shared.utils.auth import super_admin_required
from app.features.membership.auth.domain.auth_service import AuthService
from app.features.membership.customer_account.domain.models import CustomerAccount
from app.features.membership.super_admin.domain.super_admin_model import SuperAdmin


@super_admin_required
def _dummy_view():
    """A minimal view wrapped in super_admin_required, called directly.

    Called inside a manually-built ``app.test_request_context()`` rather
    than through a real registered Flask route: registering a new route on
    the shared ``api``/``app`` singleton (as an earlier version of this test
    module did) only works if this test module happens to run before any
    other test has made a request — Flask permanently locks its URL map
    after the first request is handled, so that approach breaks under the
    full test suite (``AssertionError: ... can no longer be called on the
    application``) even though it passes in isolation. Calling the
    decorated function directly sidesteps Flask's routing/URL-map lifecycle
    entirely, since ``super_admin_required`` only inspects the JWT via
    ``flask_jwt_extended``, which just needs an active request context.
    """
    return {"message": "success"}, 200


class TestSuperAdminRequired:
    """Test cases for super_admin_required."""

    def test_super_admin_token_is_allowed(self, app):
        """Test that a SuperAdmin JWT passes the decorator."""
        with app.app_context():
            super_admin = SuperAdmin(username="root", email="root@example.com")
            super_admin.set_password("RootPass123!")
            db.session.add(super_admin)
            db.session.commit()

            tokens = AuthService.generate_tokens(super_admin)
            access_token = tokens["access_token"]

        with app.test_request_context(
            "/", headers={"Authorization": f"Bearer {access_token}"}
        ):
            result = _dummy_view()

        assert result == ({"message": "success"}, 200)

    def test_org_scoped_user_token_is_rejected(self, app, auth_headers):
        """Test that a regular org User JWT (has organization_id) gets rejected."""
        with (
            app.test_request_context("/", headers=auth_headers),
            pytest.raises(AppPermissionError) as exc_info,
        ):
            _dummy_view()

        assert exc_info.value.error_code == "auth.super_admin_required"

    def test_customer_account_token_is_rejected(self, app):
        """A CustomerAccount JWT (also has no organization_id) must be rejected too.

        HAP-22: without this explicit check, a CustomerAccount token would
        pass the same absence-of-organization_id test a SuperAdmin token
        passes — the two principal types must not be conflated.
        """
        with app.app_context():
            account = CustomerAccount(email="buyer@example.com")
            account.set_password("SecurePass123!")
            db.session.add(account)
            db.session.commit()

            tokens = AuthService.generate_tokens(account)
            access_token = tokens["access_token"]

        with (
            app.test_request_context(
                "/", headers={"Authorization": f"Bearer {access_token}"}
            ),
            pytest.raises(AppPermissionError) as exc_info,
        ):
            _dummy_view()

        assert exc_info.value.error_code == "auth.super_admin_required"

    def test_org_admin_user_token_is_also_rejected(self, app, admin_auth_headers):
        """Test that even an org-admin User JWT (role=admin) is rejected.

        This is a crucial edge case: super_admin_required is NOT
        admin_required. They are mutually exclusive principal types, so an
        org-admin User token must be rejected here too, not just non-admin
        Users — a naive re-implementation might accidentally check `role`
        instead of claim presence and let org-admins through.
        """
        with (
            app.test_request_context("/", headers=admin_auth_headers),
            pytest.raises(AppPermissionError) as exc_info,
        ):
            _dummy_view()

        assert exc_info.value.error_code == "auth.super_admin_required"
