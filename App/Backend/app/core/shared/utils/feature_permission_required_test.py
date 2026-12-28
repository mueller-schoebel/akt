"""Tests for the feature_permission_required decorator."""

import pytest

from app import db
from app.core.shared.exceptions import PermissionError as AppPermissionError
from app.core.shared.utils.auth import feature_permission_required
from app.features.membership.auth.domain.auth_service import AuthService
from app.features.membership.auth.domain.user_permission_model import UserPermission
from app.features.membership.super_admin.domain.super_admin_model import SuperAdmin


@feature_permission_required("items")
def _dummy_view():
    """A minimal view wrapped in feature_permission_required, called directly.

    See test_super_admin_required.py's _dummy_view docstring for why this
    is called directly rather than through a registered Flask route.
    """
    return {"message": "success"}, 200


class TestFeaturePermissionRequired:
    """Test cases for feature_permission_required."""

    def test_unknown_feature_raises_at_decoration_time(self):
        """Test that decorating with an unlisted feature fails immediately."""
        with pytest.raises(ValueError, match="Unknown permission feature"):

            @feature_permission_required("not_a_real_feature")
            def _unused():
                return {"message": "unreachable"}, 200

    def test_admin_bypasses_without_any_grant(self, app, admin_auth_headers):
        """Test that an admin JWT passes with zero UserPermission rows."""
        with app.test_request_context(
            "/", headers=admin_auth_headers
        ):
            result = _dummy_view()

        assert result == ({"message": "success"}, 200)

    def test_super_admin_token_is_rejected(self, app):
        """Test that a SuperAdmin JWT (no organization_id claim) is rejected."""
        with app.app_context():
            super_admin = SuperAdmin(username="root2", email="root2@example.com")
            super_admin.set_password("RootPass123!")
            db.session.add(super_admin)
            db.session.commit()

            tokens = AuthService.generate_tokens(super_admin)
            access_token = tokens["access_token"]

        with app.test_request_context(
            "/", headers={"Authorization": f"Bearer {access_token}"}
        ), pytest.raises(AppPermissionError) as exc_info:
            _dummy_view()

        assert exc_info.value.error_code == "auth.feature_permission_required"

    def test_non_admin_without_grant_is_rejected(self, app, auth_headers):
        """Test that a non-admin User JWT with no matching grant is rejected."""
        with app.test_request_context("/", headers=auth_headers), pytest.raises(
            AppPermissionError
        ) as exc_info:
            _dummy_view()

        assert exc_info.value.error_code == "auth.feature_permission_required"

    def test_non_admin_with_matching_grant_is_allowed(
        self, app, test_user, auth_headers
    ):
        """Test that a non-admin User JWT with a matching grant passes."""
        with app.app_context():
            db.session.add(UserPermission(user_id=test_user["id"], feature="items:read"))
            db.session.commit()

        with app.test_request_context("/", headers=auth_headers):
            result = _dummy_view()

        assert result == ({"message": "success"}, 200)

    def test_non_admin_with_different_feature_grant_is_still_rejected(
        self, app, test_user, auth_headers
    ):
        """Test that a grant for a different feature doesn't satisfy this check."""
        with app.app_context():
            db.session.add(
                UserPermission(user_id=test_user["id"], feature="customers:write")
            )
            db.session.commit()

        with app.test_request_context("/", headers=auth_headers), pytest.raises(
            AppPermissionError
        ) as exc_info:
            _dummy_view()

        assert exc_info.value.error_code == "auth.feature_permission_required"


def _grant(app, user_id, *keys):
    """Store the given grant keys for ``user_id``."""
    with app.app_context():
        for key in keys:
            db.session.add(UserPermission(user_id=user_id, feature=key))
        db.session.commit()


class TestReadWriteLevels:
    """AT-353: GET/HEAD need read, every other method needs write."""

    def test_unknown_level_raises_at_decoration_time(self):
        """Test that an unknown fixed level fails at decoration time."""
        with pytest.raises(ValueError, match="Unknown permission level"):
            feature_permission_required("items", level="admin")

    @pytest.mark.parametrize("method", ["POST", "PUT", "PATCH", "DELETE"])
    def test_read_only_grant_rejects_writes_with_write_error_code(
        self, app, test_user, auth_headers, method
    ):
        """Test that a read-only user gets auth.write_permission_required on writes."""
        _grant(app, test_user["id"], "items:read")

        with app.test_request_context("/", method=method, headers=auth_headers), pytest.raises(
            AppPermissionError
        ) as exc_info:
            _dummy_view()

        assert exc_info.value.error_code == "auth.write_permission_required"

    @pytest.mark.parametrize("method", ["GET", "HEAD"])
    def test_read_only_grant_allows_reads(self, app, test_user, auth_headers, method):
        """Test that a read grant is enough for safe methods."""
        _grant(app, test_user["id"], "items:read")

        with app.test_request_context("/", method=method, headers=auth_headers):
            assert _dummy_view() == ({"message": "success"}, 200)

    def test_write_grant_allows_writes(self, app, test_user, auth_headers):
        """Test that a write grant passes a write request."""
        _grant(app, test_user["id"], "items:read", "items:write")

        with app.test_request_context("/", method="DELETE", headers=auth_headers):
            assert _dummy_view() == ({"message": "success"}, 200)

    def test_write_grant_alone_also_satisfies_reads(self, app, test_user, auth_headers):
        """Test that write implies read even if the read row is missing."""
        _grant(app, test_user["id"], "items:write")

        with app.test_request_context("/", method="GET", headers=auth_headers):
            assert _dummy_view() == ({"message": "success"}, 200)

    def test_legacy_bare_feature_row_grants_nothing(self, app, test_user, auth_headers):
        """Test that an unmigrated pre-AT-353 row is not treated as a grant."""
        _grant(app, test_user["id"], "items")

        with app.test_request_context("/", method="GET", headers=auth_headers), pytest.raises(
            AppPermissionError
        ) as exc_info:
            _dummy_view()

        assert exc_info.value.error_code == "auth.feature_permission_required"

    def test_fixed_read_level_ignores_http_method(self, app, test_user, auth_headers):
        """Test that level="read" lets a read-only user call a POST route."""

        @feature_permission_required("items", level="read")
        def _read_post_view():
            return {"message": "success"}, 200

        _grant(app, test_user["id"], "items:read")

        with app.test_request_context("/", method="POST", headers=auth_headers):
            assert _read_post_view() == ({"message": "success"}, 200)
