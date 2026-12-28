"""Tests proving SuperAdmin tokens are rejected (not crashed on) by business endpoints."""

from app import db
from app.features.membership.auth.domain.auth_service import AuthService
from app.features.membership.super_admin.domain.super_admin_model import SuperAdmin


class TestSuperAdminBusinessEndpointRejection:
    """Test cases proving a SuperAdmin token can't reach org-scoped business data."""

    def test_super_admin_token_gets_403_on_donators_list(self, client, app):
        """Test that a SuperAdmin JWT hitting a business endpoint gets a clean 403."""
        with app.app_context():
            super_admin = SuperAdmin(username="root", email="root@example.com")
            super_admin.set_password("RootPass123!")
            db.session.add(super_admin)
            db.session.commit()

            tokens = AuthService.generate_tokens(super_admin)
            access_token = tokens["access_token"]

        response = client.get(
            "/api/donators",
            headers={"Authorization": f"Bearer {access_token}"},
        )

        assert response.status_code == 403
        data = response.get_json()
        assert data.get("error_code") == "auth.feature_permission_required"
