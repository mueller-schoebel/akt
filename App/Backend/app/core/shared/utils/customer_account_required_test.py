"""Tests for the customer_account_required decorator."""

import pytest

from app import db
from app.core.shared.exceptions import PermissionError as AppPermissionError
from app.core.shared.utils.customer_account_auth import (
    customer_account_required,
    get_current_customer_account_id,
)
from app.features.membership.auth.domain.auth_service import AuthService
from app.features.membership.customer_account.domain.models import CustomerAccount


@customer_account_required
def _dummy_view():
    """A minimal view wrapped in customer_account_required, called directly.

    Same rationale as super_admin_required_test.py's _dummy_view: calling
    the decorated function directly (inside a manually-built
    test_request_context) sidesteps Flask's URL-map lock, which breaks
    route-registration-based tests once any other test has made a request.
    """
    return {"id": get_current_customer_account_id()}, 200


class TestCustomerAccountRequired:
    """Test cases for customer_account_required."""

    def test_customer_account_token_is_allowed(self, app):
        """A CustomerAccount JWT passes the decorator."""
        with app.app_context():
            account = CustomerAccount(email="buyer@example.com")
            account.set_password("SecurePass123!")
            db.session.add(account)
            db.session.commit()
            account_id = str(account.id)

            tokens = AuthService.generate_tokens(account)
            access_token = tokens["access_token"]

        with app.test_request_context(
            "/", headers={"Authorization": f"Bearer {access_token}"}
        ):
            result = _dummy_view()

        assert result == ({"id": account_id}, 200)

    def test_org_scoped_user_token_is_rejected(self, app, auth_headers):
        """A regular org User JWT is rejected — it has no principal_type claim."""
        with (
            app.test_request_context("/", headers=auth_headers),
            pytest.raises(AppPermissionError) as exc_info,
        ):
            _dummy_view()

        assert exc_info.value.error_code == "auth.customer_account_required"

    def test_super_admin_token_is_rejected(self, app):
        """A SuperAdmin JWT is rejected — it also has no principal_type claim."""
        from app.features.membership.super_admin.domain.super_admin_model import (
            SuperAdmin,
        )

        with app.app_context():
            super_admin = SuperAdmin(username="root", email="root@example.com")
            super_admin.set_password("RootPass123!")
            db.session.add(super_admin)
            db.session.commit()

            tokens = AuthService.generate_tokens(super_admin)
            access_token = tokens["access_token"]

        with (
            app.test_request_context(
                "/", headers={"Authorization": f"Bearer {access_token}"}
            ),
            pytest.raises(AppPermissionError) as exc_info,
        ):
            _dummy_view()

        assert exc_info.value.error_code == "auth.customer_account_required"

    def test_no_token_is_rejected(self, app):
        """No Authorization header at all is rejected (still requires a JWT)."""
        with (
            app.test_request_context("/"),
            pytest.raises(Exception),  # noqa: B017 - flask_jwt_extended's NoAuthorizationError
        ):
            _dummy_view()
