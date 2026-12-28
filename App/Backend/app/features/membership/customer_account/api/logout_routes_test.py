"""Tests for the customer-account server-side logout route (DSGVO-32-02)."""

from flask_jwt_extended import create_refresh_token, decode_token

from app.features.membership.auth.domain.token_blacklist_model import TokenBlacklist
from app.features.membership.auth.domain.token_issuance import principal_claims
from app.features.membership.customer_account.domain.models import CustomerAccount


def _register(client, email="buyer@example.com"):
    response = client.post(
        "/api/public/customer-portal/account/register",
        json={"email": email, "password": "SecurePass123!"},
    )
    return response.get_json()


def _register_and_get_headers(client, email="buyer@example.com"):
    data = _register(client, email)
    return {"Authorization": f"Bearer {data['access_token']}"}


class TestCustomerAccountLogout:
    """Test cases for POST .../account/logout."""

    def test_revokes_the_current_token(self, client, app):
        """After logout, the same token is rejected on a subsequent request."""
        headers = _register_and_get_headers(client)

        logout_response = client.post(
            "/api/public/customer-portal/account/logout", headers=headers
        )

        assert logout_response.status_code == 200
        response = client.get(
            "/api/public/customer-portal/account/organizations", headers=headers
        )
        assert response.status_code == 401

    def test_stores_the_customer_account_id_on_the_blacklist_row(self, client, app):
        """The blacklisted row records which CustomerAccount revoked it."""
        headers = _register_and_get_headers(client, email="buyer2@example.com")

        client.post("/api/public/customer-portal/account/logout", headers=headers)

        with app.app_context():
            token = TokenBlacklist.query.filter(
                TokenBlacklist.customer_account_id.isnot(None)
            ).first()
            assert token is not None
            assert token.user_id is None

    def test_unauthenticated_gets_401(self, client):
        """No Authorization header at all gets 401."""
        response = client.post("/api/public/customer-portal/account/logout")

        assert response.status_code == 401

    def test_also_revokes_the_refresh_token_when_provided(self, client, app):
        """A pre-#996 refresh_token (no ``fid``) passed in the body is revoked too.

        Old PWA bundles still hold such a token in localStorage and send it at
        logout; its row must carry the account id (owner_ids) so it cascades.
        """
        data = _register(client, email="buyer3@example.com")
        headers = {"Authorization": f"Bearer {data['access_token']}"}
        with app.app_context():
            account = CustomerAccount.query.filter_by(email="buyer3@example.com").one()
            legacy_refresh = create_refresh_token(
                identity=str(account.id), additional_claims=principal_claims(account)
            )
            legacy_jti = decode_token(legacy_refresh)["jti"]

        logout_response = client.post(
            "/api/public/customer-portal/account/logout",
            headers=headers,
            json={"refresh_token": legacy_refresh},
        )
        assert logout_response.status_code == 200

        with app.app_context():
            row = TokenBlacklist.query.filter_by(jti=legacy_jti).one()
            assert row.token_type == "refresh"
            assert row.customer_account_id == account.id

    def test_non_string_refresh_token_is_ignored(self, client):
        """A malformed body value does not break logout."""
        headers = _register_and_get_headers(client, email="buyer5@example.com")

        response = client.post(
            "/api/public/customer-portal/account/logout",
            headers=headers,
            json={"refresh_token": 42},
        )

        assert response.status_code == 200

    def test_missing_refresh_token_does_not_break_logout(self, client, app):
        """No refresh_token in the body at all — logout still succeeds (backward compatible)."""
        headers = _register_and_get_headers(client, email="buyer4@example.com")

        response = client.post(
            "/api/public/customer-portal/account/logout",
            headers=headers,
            json={},
        )

        assert response.status_code == 200
