"""
Tests for authentication endpoints.

Tests cover:
- User registration
- User login
- Token refresh
- User logout
- Protected routes
- Invalid credentials
- Edge cases
"""

import pytest

from app import limiter
from app.features.membership.auth.domain.user_model import User


@pytest.fixture(autouse=True)
def _reset_rate_limiter():
    """Reset Flask-Limiter's in-memory counters around each test in this file.

    The session-scoped `app` fixture means the Limiter's in-memory storage
    persists across every test in the whole pytest session — this file
    calls POST /api/auth/login dozens of times per test file, which would
    otherwise accumulate toward DSGVO-32-03's "5 per 15 minutes" limit
    (see customer_account/api/routes_test.py's fixture of the same name).
    """
    limiter.storage.reset()
    yield
    limiter.storage.reset()


class TestUserRegistration:
    """Test cases for user registration endpoint."""

    def test_register_success(self, client, db_session):
        """Test successful user registration."""
        response = client.post(
            "/api/auth/register",
            json={
                "username": "newuser",
                "email": "newuser@example.com",
                "password": "NewPass123!",
            },
        )

        assert (
            response.status_code == 201
        ), f"Unexpected status {response.status_code}, response: {response.get_json()}"
        data = response.get_json()
        assert data["message"] == "User created successfully"
        assert "access_token" in data
        assert "refresh_token" not in data
        assert "user" in data
        assert data["user"]["username"] == "newuser"
        assert data["user"]["email"] == "newuser@example.com"
        assert data["user"]["role"] == "user"
        assert data["user"]["currency"] == "EUR"

        # Verify user exists in database
        user = db_session.query(User).filter_by(username="newuser").first()
        assert user is not None
        assert user.email == "newuser@example.com"

    def test_register_duplicate_username(self, client, test_user):
        """Test registration with existing username."""
        response = client.post(
            "/api/auth/register",
            json={
                "username": "testuser",  # Already exists
                "email": "different@example.com",
                "password": "NewPass123!",
            },
        )

        assert response.status_code == 409
        data = response.get_json()
        assert "already exists" in data["error"].lower()

    def test_register_duplicate_email(self, client, test_user):
        """Test registration with existing email."""
        response = client.post(
            "/api/auth/register",
            json={
                "username": "differentuser",
                "email": "testuser@example.com",  # Already exists
                "password": "NewPass123!",
            },
        )

        assert response.status_code == 409
        data = response.get_json()
        assert "already exists" in data["error"].lower()

    def test_register_invalid_username(self, client):
        """Test registration with invalid username."""
        # Too short
        response = client.post(
            "/api/auth/register",
            json={
                "username": "ab",
                "email": "test@example.com",
                "password": "ValidPass123!",
            },
        )
        assert response.status_code == 400

        # Invalid characters
        response = client.post(
            "/api/auth/register",
            json={
                "username": "user@name",
                "email": "test@example.com",
                "password": "ValidPass123!",
            },
        )
        assert response.status_code == 400

    def test_register_invalid_email(self, client):
        """Test registration with invalid email."""
        response = client.post(
            "/api/auth/register",
            json={
                "username": "validuser",
                "email": "not-an-email",
                "password": "ValidPass123!",
            },
        )

        assert response.status_code == 400
        data = response.get_json()
        assert data["error_code"] == "user.email_invalid"
        assert "email" in data["error"].lower()

    def test_register_weak_password(self, client):
        """Test registration with weak password."""
        # No uppercase
        response = client.post(
            "/api/auth/register",
            json={
                "username": "validuser",
                "email": "valid@example.com",
                "password": "nouppercas3!",
            },
        )
        assert response.status_code == 400

        # No lowercase
        response = client.post(
            "/api/auth/register",
            json={
                "username": "validuser",
                "email": "valid@example.com",
                "password": "NOLOWERCASE3!",
            },
        )
        assert response.status_code == 400

        # No digit
        response = client.post(
            "/api/auth/register",
            json={
                "username": "validuser",
                "email": "valid@example.com",
                "password": "NoDigitHere!",
            },
        )
        assert response.status_code == 400

        # No special character
        response = client.post(
            "/api/auth/register",
            json={
                "username": "validuser",
                "email": "valid@example.com",
                "password": "NoSpecialChar123",
            },
        )
        assert response.status_code == 400

        # Too short
        response = client.post(
            "/api/auth/register",
            json={
                "username": "validuser",
                "email": "valid@example.com",
                "password": "Short1!",
            },
        )
        assert response.status_code == 400

    def test_register_missing_fields(self, client):
        """Test registration with missing required fields."""
        # Missing username
        response = client.post(
            "/api/auth/register",
            json={"email": "test@example.com", "password": "ValidPass123!"},
        )
        assert response.status_code == 400

        # Missing email
        response = client.post(
            "/api/auth/register",
            json={"username": "validuser", "password": "ValidPass123!"},
        )
        assert response.status_code == 400

        # Missing password
        response = client.post(
            "/api/auth/register",
            json={"username": "validuser", "email": "test@example.com"},
        )
        assert response.status_code == 400


class TestUserLogin:
    """Test cases for user login endpoint."""

    def test_login_success_with_username(self, client, test_user, test_organization):
        """Test successful login with username."""
        response = client.post(
            "/api/auth/login",
            json={
                "username": "testuser",
                "password": "TestPass123!",
                "org_slug": test_organization["slug"],
            },
        )

        assert response.status_code == 200
        data = response.get_json()
        assert "access_token" in data
        assert "refresh_token" not in data
        assert "user" in data
        assert data["user"]["username"] == "testuser"
        # A regular (non-demo) org's login response must say so explicitly,
        # so the frontend can hide the Benutzer tab only for the real demo
        # org, not for every org.
        assert data["user"]["is_demo_org"] is False
        assert data["user"]["currency"] == "EUR"

    def test_login_success_with_email(self, client, test_user, test_organization):
        """Test successful login with email."""
        response = client.post(
            "/api/auth/login",
            json={
                "username": "testuser@example.com",
                "password": "TestPass123!",
                "org_slug": test_organization["slug"],
            },
        )

        assert response.status_code == 200
        data = response.get_json()
        assert "access_token" in data
        assert data["user"]["username"] == "testuser"

    def test_login_invalid_credentials(self, client, test_user, test_organization):
        """Test login with invalid credentials."""
        response = client.post(
            "/api/auth/login",
            json={
                "username": "testuser",
                "password": "WrongPassword!",
                "org_slug": test_organization["slug"],
            },
        )

        assert response.status_code == 401
        data = response.get_json()
        assert "invalid" in data["error"].lower()

    @pytest.mark.parametrize("password", ["Aa1!" + "a" * 96, "Aa1!" + "ä" * 36])
    @pytest.mark.parametrize("org_login", [True, False])
    @pytest.mark.parametrize("username", ["testuser", "nobody"])
    def test_login_password_over_72_bytes_is_401_not_500(
        self, client, test_user, test_organization, password, org_login, username
    ):
        """bcrypt 5.x raises for >72 bytes; staff and super-admin logins must answer the generic 401."""
        payload = {"username": username, "password": password}
        if org_login:
            payload["org_slug"] = test_organization["slug"]

        response = client.post("/api/auth/login", json=payload)

        assert response.status_code == 401
        assert response.get_json()["error_code"] == "auth.invalid_credentials"

    def test_login_missing_fields(self, client):
        """Test login with missing fields."""
        # Missing username
        response = client.post("/api/auth/login", json={"password": "TestPass123!"})
        assert response.status_code == 400

        # Missing password
        response = client.post("/api/auth/login", json={"username": "testuser"})
        assert response.status_code == 400

    def test_login_with_org_slug_succeeds(self, client, test_organization):
        """Test logging in with a valid org_slug scopes the lookup correctly."""
        from app.features.membership.auth.domain.user_service import UserService

        UserService.create_user(
            username="orgadmin",
            email="orgadmin@test.example.com",
            password="AdminPass123!",
            role="admin",
            organization_id=test_organization["id"],
        )

        response = client.post(
            "/api/auth/login",
            json={
                "username": "orgadmin",
                "password": "AdminPass123!",
                "org_slug": test_organization["slug"],
            },
        )

        assert response.status_code == 200
        data = response.get_json()
        assert "access_token" in data

    def test_login_with_wrong_org_slug_fails(self, client, test_organization):
        """Test that a username valid in one org fails when logging in under a different org_slug."""
        from app import db
        from app.features.membership.auth.domain.user_service import UserService
        from app.features.membership.organization.domain.organization_model import (
            Organization,
        )

        UserService.create_user(
            username="orgadmin",
            email="orgadmin@test.example.com",
            password="AdminPass123!",
            role="admin",
            organization_id=test_organization["id"],
        )
        other_org = Organization(name="Other Org", slug="other-org")
        db.session.add(other_org)
        db.session.commit()

        response = client.post(
            "/api/auth/login",
            json={
                "username": "orgadmin",
                "password": "AdminPass123!",
                "org_slug": "other-org",
            },
        )

        assert response.status_code == 401


class TestTokenRefresh:
    """Test cases for token refresh endpoint."""

    def test_refresh_with_access_token_fails(self, client, auth_headers):
        """Test that access token cannot be used for refresh."""
        response = client.post("/api/auth/refresh", headers=auth_headers)

        # Should fail because we're using access token instead of refresh token
        assert response.status_code in [401, 422]

    def test_refresh_without_token(self, client):
        """Test refresh without token."""
        response = client.post("/api/auth/refresh")

        assert response.status_code == 401


class TestUserLogout:
    """Test cases for user logout endpoint."""

    def test_logout_without_token(self, client):
        """Test logout without authentication."""
        response = client.post("/api/auth/logout")

        assert response.status_code == 401

    def test_use_token_after_logout(self, client, test_user, test_organization):
        """Test that token cannot be used after logout."""
        # Login
        login_response = client.post(
            "/api/auth/login",
            json={
                "username": "testuser",
                "password": "TestPass123!",
                "org_slug": test_organization["slug"],
            },
        )
        token = login_response.get_json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # Logout (the SPA always sends the CSRF header along with the refresh cookie)
        csrf = {"X-CSRF-TOKEN": client.get_cookie("csrf_refresh_token", path="/").value}
        client.post("/api/auth/logout", headers={**headers, **csrf})

        # Try to use token after logout
        response = client.get("/api/auth/profile", headers=headers)
        assert response.status_code == 401

    def test_missing_refresh_token_does_not_break_logout(
        self, client, test_user, test_organization
    ):
        """No JSON body at all — logout still succeeds (backward compatible)."""
        login_response = client.post(
            "/api/auth/login",
            json={
                "username": "testuser",
                "password": "TestPass123!",
                "org_slug": test_organization["slug"],
            },
        )
        token = login_response.get_json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        csrf = {"X-CSRF-TOKEN": client.get_cookie("csrf_refresh_token", path="/").value}
        response = client.post("/api/auth/logout", headers={**headers, **csrf})

        assert response.status_code == 200


class TestProtectedRoutes:
    """Test cases for protected routes."""

    def test_profile_without_token(self, client):
        """Test accessing profile without token."""
        response = client.get("/api/auth/profile")

        assert response.status_code == 401
        data = response.get_json()
        assert data["error_code"] == "auth.token_missing"
        assert data["status"] == 401
        assert "timestamp" in data

    def test_profile_with_invalid_token(self, client):
        """An invalid (malformed) token gets the same error-body shape as other auth failures (AT-179)."""
        response = client.get(
            "/api/auth/profile", headers={"Authorization": "Bearer not-a-real-token"}
        )

        assert response.status_code == 401
        data = response.get_json()
        assert data["error_code"] == "auth.token_invalid"
        assert data["status"] == 401
        assert "timestamp" in data

    def test_profile_with_expired_token(self, app, client, test_user, test_organization):
        """An expired access token yields the translatable ``auth.token_expired`` code."""
        from datetime import timedelta

        from flask_jwt_extended import create_access_token

        with app.app_context():
            expired = create_access_token(
                identity=str(test_user["id"]),
                additional_claims={"organization_id": str(test_organization["id"])},
                expires_delta=timedelta(seconds=-10),
            )

        response = client.get("/api/auth/profile", headers={"Authorization": f"Bearer {expired}"})

        assert response.status_code == 401
        assert response.get_json()["error_code"] == "auth.token_expired"

    def test_admin_route_as_user(self, client, auth_headers):
        """Test accessing admin route as regular user."""
        # This test assumes there's an admin-only route
        # Adjust endpoint as needed based on your implementation
        response = client.get("/api/admin/users", headers=auth_headers)

        # Should be forbidden (403) or not found (404) if route doesn't exist yet
        assert response.status_code in [403, 404]

    def test_admin_route_as_admin(self, client, admin_auth_headers):
        """Test accessing admin route as admin user."""
        # This test assumes there's an admin-only route
        # Adjust endpoint as needed based on your implementation
        response = client.get("/api/admin/users", headers=admin_auth_headers)

        # Should succeed or not found if route doesn't exist yet
        assert response.status_code in [200, 404]


class TestProfileRoutes:
    """Test cases for profile-related routes."""

    def test_get_profile_success(self, client, test_user, auth_headers):
        """Test successful profile retrieval."""
        response = client.get("/api/auth/profile", headers=auth_headers)

        assert response.status_code == 200
        data = response.get_json()
        assert "user" in data
        user_data = data["user"]
        assert user_data["username"] == test_user["username"]
        assert user_data["email"] == test_user["email"]
        assert user_data["role"] == test_user["role"]
        assert "id" in user_data
        assert "created_at" in user_data
        assert "permissions" in user_data
        assert user_data["currency"] == "EUR"
        # The conftest org is pwa_enabled=True; admin UI reads this flag (AT-235).
        assert user_data["pwa_enabled"] is True

    def test_get_profile_reflects_disabled_pwa_flag(self, app, client, auth_headers, test_organization):
        """A normal org user's profile carries pwa_enabled=False when the org flag is off."""
        from app import db
        from app.features.membership.organization.domain.organization_model import (
            Organization,
        )

        with app.app_context():
            org = db.session.get(Organization, test_organization["id"])
            org.pwa_enabled = False
            db.session.commit()

        response = client.get("/api/auth/profile", headers=auth_headers)

        assert response.status_code == 200
        assert response.get_json()["user"]["pwa_enabled"] is False

    def test_get_profile_with_customer_account_token_returns_404_not_500(self, client, app):
        """A CustomerAccount JWT gets a clean 404, not a raw int()-conversion crash.

        HAP-22: get_current_principal()'s SuperAdmin branch does
        `db.session.get(SuperAdmin, int(identity))` — a CustomerAccount's
        identity is a UUID string, which would raise a message-leaking
        ValueError there if get_current_principal() didn't check
        principal_type first and return None for this token type instead.
        """
        from app import db
        from app.features.membership.auth.domain.auth_service import AuthService
        from app.features.membership.customer_account.domain.models import (
            CustomerAccount,
        )

        with app.app_context():
            account = CustomerAccount(email="buyer@example.com")
            account.set_password("SecurePass123!")
            db.session.add(account)
            db.session.commit()

            tokens = AuthService.generate_tokens(account)
            access_token = tokens["access_token"]

        response = client.get(
            "/api/auth/profile", headers={"Authorization": f"Bearer {access_token}"}
        )

        assert response.status_code == 404
        assert response.get_json()["error_code"] == "user.not_found"

    def test_get_profile_without_token(self, client):
        """Test profile access without authentication."""
        response = client.get("/api/auth/profile")

        assert response.status_code == 401
        data = response.get_json()
        assert "error" in data

    def test_get_profile_with_invalid_token(self, client):
        """Test profile access with invalid token."""
        headers = {"Authorization": "Bearer invalid_token"}
        response = client.get("/api/auth/profile", headers=headers)

        assert response.status_code == 401
        data = response.get_json()
        assert "error" in data

    def test_update_profile_success(self, client, test_user, auth_headers):
        """Test successful profile update."""
        update_data = {"email": "updated@example.com", "current_password": "TestPass123!"}
        response = client.put(
            "/api/auth/profile", json=update_data, headers=auth_headers
        )

        assert response.status_code == 200
        data = response.get_json()
        assert data["message"] == "Profile updated successfully"
        assert "user" in data
        user_data = data["user"]
        assert user_data["email"] == "updated@example.com"
        assert user_data["username"] == test_user["username"]
        assert user_data["currency"] == "EUR"

    def test_update_profile_password_success(self, client, test_user, auth_headers):
        """Test successful password update via profile."""
        update_data = {"password": "NewSecurePass123!", "current_password": "TestPass123!"}
        response = client.put(
            "/api/auth/profile", json=update_data, headers=auth_headers
        )

        assert response.status_code == 200
        data = response.get_json()
        assert data["message"] == "Profile updated successfully"

        # Verify password was actually changed
        from app import db
        from app.features.membership.auth.domain.user_model import User

        updated_user = db.session.get(User, test_user["id"])
        assert updated_user.check_password("NewSecurePass123!")

    def test_update_profile_weak_password(self, client, test_user, auth_headers):
        """Test updating profile with weak password."""
        update_data = {"password": "weak", "current_password": "TestPass123!"}
        response = client.put(
            "/api/auth/profile", json=update_data, headers=auth_headers
        )

        assert response.status_code == 400
        data = response.get_json()
        assert "error" in data

    def test_update_profile_duplicate_email(self, client, test_user, auth_headers):
        """Test updating profile with email that already exists."""
        # Create another user
        from app.features.membership.auth.domain.user_service import UserService

        UserService.create_user(
            username="otheruser",
            email="other@example.com",
            password="OtherPass123!",
            organization_id=test_user["organization_id"],
        )

        update_data = {
            "email": "other@example.com",  # Already exists
            "current_password": "TestPass123!",
        }
        response = client.put(
            "/api/auth/profile", json=update_data, headers=auth_headers
        )

        assert response.status_code == 409
        assert response.get_json()["error_code"] == "user.email_exists"

    def test_update_profile_invalid_email(self, client, test_user, auth_headers):
        """Test updating profile with invalid email."""
        update_data = {"email": "invalid-email", "current_password": "TestPass123!"}
        response = client.put(
            "/api/auth/profile", json=update_data, headers=auth_headers
        )

        assert response.status_code == 400
        data = response.get_json()
        assert "error" in data

    @pytest.mark.parametrize(
        "update_data",
        [
            {"password": "NewSecurePass123!"},
            {"password": "NewSecurePass123!", "current_password": "WrongPass123!"},
            {"password": "NewSecurePass123!", "current_password": ""},
            {"email": "takeover@example.com"},
            {"email": "takeover@example.com", "current_password": "WrongPass123!"},
        ],
    )
    def test_update_profile_requires_current_password(self, client, test_user, auth_headers, update_data):
        """An access token alone must not change password or email (re-auth required)."""
        from app import db

        response = client.put("/api/auth/profile", json=update_data, headers=auth_headers)

        expected = (403, "auth.reauth_invalid") if update_data.get("current_password") else (400, "auth.reauth_required")
        assert (response.status_code, response.get_json()["error_code"]) == expected
        assert "refresh_token_cookie=" not in "".join(response.headers.getlist("Set-Cookie"))
        unchanged = db.session.get(User, test_user["id"])
        assert unchanged.check_password("TestPass123!")
        assert unchanged.email != "takeover@example.com"
        # The session itself stays valid (no token_version bump happened).
        assert client.get("/api/auth/profile", headers=auth_headers).status_code == 200

    def test_update_profile_empty_request(self, client, test_user, auth_headers):
        """Test updating profile with empty request."""
        response = client.put("/api/auth/profile", json={}, headers=auth_headers)

        assert response.status_code == 400
        data = response.get_json()
        assert "error" in data


class TestUsersRoutes:
    """Test cases for users management routes (admin only)."""

    def test_get_all_users_as_admin(self, client, admin_user, admin_auth_headers):
        """Test getting all users as admin."""
        response = client.get("/api/auth/users", headers=admin_auth_headers)

        assert response.status_code == 200
        data = response.get_json()
        assert "users" in data
        assert len(data["users"]) >= 1  # At least the admin user

    def test_get_all_users_as_regular_user(self, client, test_user, auth_headers):
        """Test getting all users as regular user (should fail)."""
        response = client.get("/api/auth/users", headers=auth_headers)

        assert response.status_code == 403
        data = response.get_json()
        assert "error" in data

    def test_get_all_users_without_auth(self, client):
        """Test getting all users without authentication."""
        response = client.get("/api/auth/users")

        assert response.status_code == 401
        data = response.get_json()
        assert "error" in data

    def test_get_all_users_pagination(self, client, test_organization):
        """Test users pagination."""
        # Create admin user and get auth headers
        from app.features.membership.auth.domain.user_service import UserService

        UserService.create_user(
            username="testadmin",
            email="testadmin@example.com",
            password="TestPass123!",
            role="admin",
            organization_id=test_organization["id"],
        )

        # Login to get token
        response = client.post(
            "/api/auth/login",
            json={
                "username": "testadmin",
                "password": "TestPass123!",
                "org_slug": test_organization["slug"],
            },
        )
        data = response.get_json()
        access_token = data["access_token"]
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
        }

        # Create multiple users
        for i in range(5):
            UserService.create_user(
                username=f"user{i}",
                email=f"user{i}@example.com",
                password="TestPass123!",
                organization_id=test_organization["id"],
            )

        # Test pagination
        response = client.get("/api/auth/users?page=1&per_page=3", headers=headers)

        assert response.status_code == 200
        data = response.get_json()
        assert len(data["users"]) == 3
        assert data["pagination"]["page"] == 1
        assert data["pagination"]["per_page"] == 3
        assert data["pagination"]["total"] == 6  # admin + 5 users

    def test_get_all_users_search(self, client, test_organization):
        """Test users search functionality."""
        # Create admin user and get auth headers
        from app.features.membership.auth.domain.user_service import UserService

        UserService.create_user(
            username="testadmin",
            email="testadmin@example.com",
            password="TestPass123!",
            role="admin",
            organization_id=test_organization["id"],
        )

        # Login to get token
        response = client.post(
            "/api/auth/login",
            json={
                "username": "testadmin",
                "password": "TestPass123!",
                "org_slug": test_organization["slug"],
            },
        )
        data = response.get_json()
        access_token = data["access_token"]
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
        }

        # Create users with searchable names
        UserService.create_user(
            username="john_doe",
            email="john@example.com",
            password="TestPass123!",
            organization_id=test_organization["id"],
        )
        UserService.create_user(
            username="jane_smith",
            email="jane@example.com",
            password="TestPass123!",
            organization_id=test_organization["id"],
        )

        # Search by username
        response = client.get("/api/auth/users?search=john", headers=headers)

        assert response.status_code == 200
        data = response.get_json()
        assert len(data["users"]) == 1
        assert data["users"][0]["username"] == "john_doe"

    def test_get_all_users_empty_search(self, client, test_organization):
        """Test users search with no results."""
        # Create admin user and get auth headers
        from app.features.membership.auth.domain.user_service import UserService

        UserService.create_user(
            username="testadmin",
            email="testadmin@example.com",
            password="TestPass123!",
            role="admin",
            organization_id=test_organization["id"],
        )

        # Login to get token
        response = client.post(
            "/api/auth/login",
            json={
                "username": "testadmin",
                "password": "TestPass123!",
                "org_slug": test_organization["slug"],
            },
        )
        data = response.get_json()
        access_token = data["access_token"]
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
        }

        response = client.get(
            "/api/auth/users?search=nonexistent&page=1&per_page=10", headers=headers
        )

        assert response.status_code == 200
        data = response.get_json()
        assert len(data["users"]) == 0
        assert data["pagination"]["total"] == 0


class TestUserAdminOperations:
    """Test cases for user admin operations (create, update, delete, reset-password)."""

    def test_create_user_success(self, client, admin_auth_headers, db_session):
        """Test admin successfully creates a new user."""
        response = client.post(
            "/api/auth/users",
            json={
                "username": "admincreated",
                "email": "createdbyadmin@example.com",
                "password": "SecurePass123!",
                "role": "admin",
                "current_password": "AdminPass123!",
            },
            headers=admin_auth_headers,
        )

        assert response.status_code == 201
        data = response.get_json()
        assert data["message"] == "User created successfully"
        assert data["user"]["username"] == "admincreated"
        assert data["user"]["email"] == "createdbyadmin@example.com"
        assert data["user"]["role"] == "admin"

        # Verify in DB
        user = db_session.query(User).filter_by(username="admincreated").first()
        assert user is not None
        assert user.role == "admin"

    def test_create_user_weak_password(self, client, admin_auth_headers):
        """Test admin fails to create a user with a weak password."""
        response = client.post(
            "/api/auth/users",
            json={
                "username": "admincreated2",
                "email": "createdbyadmin2@example.com",
                "password": "weak",
                "role": "user",
            },
            headers=admin_auth_headers,
        )

        assert response.status_code == 400
        data = response.get_json()
        assert "password" in data["error"].lower()

    def test_create_user_as_regular_user(self, client, auth_headers):
        """Test regular user cannot create a user."""
        response = client.post(
            "/api/auth/users",
            json={
                "username": "unauthorized",
                "email": "unauth@example.com",
                "password": "SecurePass123!",
                "role": "user",
            },
            headers=auth_headers,
        )

        assert response.status_code == 403

    def test_list_users_sorted_by_username_desc(self, client, admin_auth_headers):
        """Test that sort_by=username&sort_order=desc orders the full dataset."""
        for username in ["aaa_user", "zzz_user"]:
            client.post(
                "/api/auth/users",
                json={
                    "username": username,
                    "email": f"{username}@example.com",
                    "password": "SecurePass123!",
                    "role": "user",
                },
                headers=admin_auth_headers,
            )

        response = client.get(
            "/api/auth/users?sort_by=username&sort_order=desc", headers=admin_auth_headers
        )
        assert response.status_code == 200
        usernames = [u["username"] for u in response.get_json()["users"]]
        assert usernames.index("zzz_user") < usernames.index("aaa_user")

    def test_list_users_sorted_by_is_active_desc(self, client, admin_auth_headers, db_session):
        """Test that sort_by=is_active&sort_order=desc orders active users first."""
        client.post(
            "/api/auth/users",
            json={
                "username": "inactive_user",
                "email": "inactive_user@example.com",
                "password": "SecurePass123!",
                "role": "user",
            },
            headers=admin_auth_headers,
        )
        from app.features.membership.auth.domain.user_model import User

        inactive = User.query.filter_by(username="inactive_user").first()
        inactive.is_active = False
        db_session.commit()

        response = client.get(
            "/api/auth/users?sort_by=is_active&sort_order=desc", headers=admin_auth_headers
        )
        assert response.status_code == 200
        users = response.get_json()["users"]
        usernames = [u["username"] for u in users]
        assert usernames.index("inactive_user") > 0
        assert users[0]["is_active"] is True

    def test_list_users_invalid_sort_by(self, client, admin_auth_headers):
        """Test that an unrecognized sort_by value is rejected with a clean 400."""
        response = client.get(
            "/api/auth/users?sort_by=notacolumn", headers=admin_auth_headers
        )
        assert response.status_code == 400
        assert response.get_json()["error_code"] == "pagination.invalid_sort_by"

    def test_list_users_filtered_by_role(self, client, admin_auth_headers):
        """Test that ?role=user only returns users with that role."""
        client.post(
            "/api/auth/users",
            json={
                "username": "role_filter_test",
                "email": "role_filter_test@example.com",
                "password": "SecurePass123!",
                "role": "user",
            },
            headers=admin_auth_headers,
        )

        response = client.get("/api/auth/users?role=user", headers=admin_auth_headers)
        assert response.status_code == 200
        roles = {u["role"] for u in response.get_json()["users"]}
        assert roles == {"user"}

    def test_list_users_invalid_role_filter(self, client, admin_auth_headers):
        """Test that an unrecognized role filter value is rejected with a clean 400."""
        response = client.get("/api/auth/users?role=superadmin", headers=admin_auth_headers)
        assert response.status_code == 400
        assert response.get_json()["error_code"] == "user.invalid_role_filter"

    def test_list_users_filtered_by_is_active(self, client, admin_auth_headers, db_session):
        """Test that ?is_active=false only returns deactivated users."""
        create_resp = client.post(
            "/api/auth/users",
            json={
                "username": "inactive_filter_test",
                "email": "inactive_filter_test@example.com",
                "password": "SecurePass123!",
                "role": "user",
            },
            headers=admin_auth_headers,
        )
        created_id = create_resp.get_json()["user"]["id"]
        deactivated = db_session.get(User, created_id)
        deactivated.is_active = False
        db_session.commit()

        response = client.get("/api/auth/users?is_active=false", headers=admin_auth_headers)
        assert response.status_code == 200
        usernames = {u["username"] for u in response.get_json()["users"]}
        assert usernames == {"inactive_filter_test"}

    def test_get_user_detail_success(self, client, admin_auth_headers, test_user):
        """Test admin gets user detail."""
        response = client.get(
            f"/api/auth/users/{test_user['id']}",
            headers=admin_auth_headers,
        )

        assert response.status_code == 200
        data = response.get_json()
        assert data["user"]["id"] == test_user["id"]
        assert data["user"]["username"] == test_user["username"]

    def test_update_user_success(self, client, admin_auth_headers, test_user):
        """Test admin updates user details."""
        response = client.put(
            f"/api/auth/users/{test_user['id']}",
            json={
                "email": "newemail@example.com",
                "role": "admin",
                "is_active": False,
                "current_password": "AdminPass123!",
            },
            headers=admin_auth_headers,
        )

        assert response.status_code == 200
        data = response.get_json()
        assert data["user"]["email"] == "newemail@example.com"
        assert data["user"]["role"] == "admin"
        assert data["user"]["is_active"] is False

    def test_update_user_as_regular_user(self, client, auth_headers, test_user):
        """Test regular user cannot update user details."""
        response = client.put(
            f"/api/auth/users/{test_user['id']}",
            json={
                "role": "admin",
            },
            headers=auth_headers,
        )

        assert response.status_code == 403

    def test_reset_password_success(
        self, client, admin_auth_headers, test_user, test_organization
    ):
        """Test admin resets user password."""
        response = client.post(
            f"/api/auth/users/{test_user['id']}/reset-password",
            json={
                "password": "NewSecurePass123!",
                "current_password": "AdminPass123!",
            },
            headers=admin_auth_headers,
        )

        assert response.status_code == 200
        data = response.get_json()
        assert "password reset successfully" in data["message"].lower()

        # Try logging in with new password
        login_response = client.post(
            "/api/auth/login",
            json={
                "username": test_user["username"],
                "password": "NewSecurePass123!",
                "org_slug": test_organization["slug"],
            },
        )
        assert login_response.status_code == 200

    def test_reset_password_weak(self, client, admin_auth_headers, test_user):
        """Test admin resets user password with weak password."""
        response = client.post(
            f"/api/auth/users/{test_user['id']}/reset-password",
            json={
                "password": "weak",
                "current_password": "AdminPass123!",
            },
            headers=admin_auth_headers,
        )

        assert response.status_code == 400
        assert response.get_json()["error_code"] == "user.password_too_weak"

    def test_delete_user_success(
        self, client, admin_auth_headers, test_user, db_session
    ):
        """Test admin deletes a user."""
        response = client.delete(
            f"/api/auth/users/{test_user['id']}",
            headers=admin_auth_headers,
        )

        assert response.status_code == 200
        data = response.get_json()
        assert "user deleted successfully" in data["message"].lower()

        # Verify DB deletion
        deleted_user = db_session.get(User, test_user["id"])
        assert deleted_user is None

    def test_delete_self_fails(self, client, admin_user, admin_auth_headers):
        """Test admin cannot delete their own account."""
        response = client.delete(
            f"/api/auth/users/{admin_user['id']}",
            headers=admin_auth_headers,
        )

        assert response.status_code == 400
        data = response.get_json()
        assert "cannot delete their own" in data["error"].lower()

    def test_delete_user_as_regular_user(self, client, auth_headers, test_user):
        """Test regular user cannot delete a user."""
        response = client.delete(
            f"/api/auth/users/{test_user['id']}",
            headers=auth_headers,
        )

        assert response.status_code == 403


class TestUserAdminOperationsCrossTenantIsolation:
    """Test cases proving admin user-management is scoped per-organization.

    Found during a post-AT-152 review: these routes predate AT-150's
    per-org business-endpoint scoping and were never brought in line with
    it (User lives in the shared schema, not a per-org one, so it was
    missed). Before this fix, ANY org-admin could list/view/edit/delete
    ANY other organization's users, and newly admin-created users always
    silently attached to "Default Organization" regardless of the
    creating admin's real org.
    """

    @staticmethod
    def _second_org_admin(app):
        """Create a second, independent organization with its own admin.

        Returns:
            tuple: (organization, admin_user, auth_headers dict).
        """
        from app.features.membership.auth.domain.auth_service import AuthService
        from app.features.membership.organization.domain.organization_service import (
            OrganizationService,
        )

        with app.app_context():
            organization, admin = OrganizationService.create_organization(
                name="Other Verein e.V.",
                slug="other-verein",
                admin_username="otheradmin",
                admin_email="otheradmin@other-verein.example.com",
                admin_password="OtherPass123!",
            )
            tokens = AuthService.generate_tokens(admin)
            headers = {"Authorization": f"Bearer {tokens['access_token']}"}
            return organization, admin, headers

    def test_created_user_attaches_to_the_creating_admins_own_org_not_default(
        self, client, app, admin_auth_headers, admin_user
    ):
        """A user created by an org-admin attaches to THAT admin's org, not Default."""
        from app.features.membership.auth.domain.user_model import User

        response = client.post(
            "/api/auth/users",
            json={
                "username": "scopedcreate",
                "email": "scopedcreate@example.com",
                "password": "SecurePass123!",
                "role": "user",
            },
            headers=admin_auth_headers,
        )

        assert response.status_code == 201
        assert response.get_json()["user"]["organization_id"] == str(
            admin_user["organization_id"]
        )

        with app.app_context():
            created = User.query.filter_by(username="scopedcreate").first()
            assert str(created.organization_id) == str(admin_user["organization_id"])
            created_id = created.id

        # Cleanup
        with app.app_context():
            from app import db

            user = db.session.get(User, created_id)
            if user:
                db.session.delete(user)
                db.session.commit()

    def test_list_users_excludes_other_organizations(
        self, client, app, admin_auth_headers, admin_user
    ):
        """GET /users never returns a user belonging to a different org."""
        _organization, other_admin, _headers = self._second_org_admin(app)

        response = client.get("/api/auth/users", headers=admin_auth_headers)

        assert response.status_code == 200
        returned_ids = {u["id"] for u in response.get_json()["users"]}
        assert other_admin.id not in returned_ids

        self._cleanup_org(app, other_admin.organization_id)

    def test_get_user_detail_of_other_org_user_returns_404(
        self, client, app, admin_auth_headers
    ):
        """GET a specific user id belonging to a different org is 404, not 200."""
        _organization, other_admin, _headers = self._second_org_admin(app)

        response = client.get(
            f"/api/auth/users/{other_admin.id}", headers=admin_auth_headers
        )

        assert response.status_code == 404

        self._cleanup_org(app, other_admin.organization_id)

    def test_update_other_org_user_returns_404(self, client, app, admin_auth_headers):
        """PUT on a different org's user id is rejected as not-found, not applied."""
        _organization, other_admin, _headers = self._second_org_admin(app)

        response = client.put(
            f"/api/auth/users/{other_admin.id}",
            json={"role": "user"},
            headers=admin_auth_headers,
        )

        assert response.status_code == 404

        with app.app_context():
            from app import db
            from app.features.membership.auth.domain.user_model import User

            unchanged = db.session.get(User, other_admin.id)
            assert unchanged.role == "admin"

        self._cleanup_org(app, other_admin.organization_id)

    def test_delete_other_org_user_returns_404_and_does_not_delete(
        self, client, app, admin_auth_headers
    ):
        """DELETE on a different org's user id is rejected, the user still exists."""
        _organization, other_admin, _headers = self._second_org_admin(app)

        response = client.delete(
            f"/api/auth/users/{other_admin.id}", headers=admin_auth_headers
        )

        assert response.status_code == 404

        with app.app_context():
            from app import db
            from app.features.membership.auth.domain.user_model import User

            assert db.session.get(User, other_admin.id) is not None

        self._cleanup_org(app, other_admin.organization_id)

    def test_reset_password_of_other_org_user_returns_404(
        self, client, app, admin_auth_headers
    ):
        """POST reset-password on a different org's user id is rejected."""
        _organization, other_admin, _headers = self._second_org_admin(app)

        response = client.post(
            f"/api/auth/users/{other_admin.id}/reset-password",
            json={"password": "BrandNewPass123!"},
            headers=admin_auth_headers,
        )

        assert response.status_code == 404

        self._cleanup_org(app, other_admin.organization_id)

    @staticmethod
    def _cleanup_org(app, organization_id):
        """Drop the second test org's schema and rows, mirroring test_organization_service.py."""
        from sqlalchemy import text

        from app import db
        from app.core.shared.db.org_engine import dispose_org_engine, get_org_engine
        from app.features.membership.auth.domain.user_model import User
        from app.features.membership.organization.domain.organization_model import (
            Organization,
        )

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


class TestUserAdminOperationsDemoOrgRestriction:
    """An org-admin row inside the demo org cannot manage users (AT-152).

    Since the principal lookup refuses every non-demo user of a demo org, such a
    token is rejected with 401 before ``reject_if_demo_org`` runs; that inner
    guard is covered directly in ``auth/domain/user_demo_guard_test.py``.
    """

    @pytest.fixture(autouse=True)
    def _cleanup_demo_org(self, app):
        """Hard-delete whatever demo org this test class creates, after each test.

        Without this, the demo org's Postgres schema outlives the test
        session (the session-scoped ``app`` fixture's ``db.drop_all()``
        only clears the shared 'public' schema, not per-org schemas) —
        every subsequent pytest invocation would then see no
        ``Organization`` row (a fresh 'public' schema) and create a BRAND
        NEW demo org, orphaning the previous run's schema. Found via a
        real accumulation of 10 orphaned schemas during this task's own
        test development.
        """
        yield
        from app.features.membership.organization.domain.organization_deletion_service import (
            OrganizationDeletionService,
        )
        from app.features.membership.organization.domain.organization_model import (
            Organization,
        )

        with app.app_context():
            demo_org = Organization.query.filter_by(is_demo=True).first()
            if demo_org is not None:
                OrganizationDeletionService.hard_delete_organization(demo_org.id)

    @staticmethod
    def _demo_admin_headers(app):
        """Get-or-create the singleton demo org and mint tokens for its admin.

        Returns:
            dict: Authorization headers for the demo org's admin.
        """
        from app import db
        from app.features.membership.auth.domain.auth_service import AuthService
        from app.features.membership.auth.domain.user_model import User
        from app.features.membership.organization.domain.demo_org_service import (
            DemoOrgService,
        )

        with app.app_context():
            organization = DemoOrgService.get_or_create_demo_org()
            # The visitor user is role "demo" (AT-152 hardening). An org-admin row
            # inside the demo org (legacy or manual) is what these tests attack.
            admin = User.query.filter_by(organization_id=organization.id, role="admin").first()
            if admin is None:
                admin = User(
                    username="demo-org-admin",
                    email="demo-org-admin@example.com",
                    role="admin",
                    organization_id=organization.id,
                )
                admin.set_password("AdminPass123!")
                db.session.add(admin)
                db.session.commit()
            tokens = AuthService.generate_tokens(admin)
            return {"Authorization": f"Bearer {tokens['access_token']}"}

    def test_create_user_in_demo_org_is_rejected(self, client, app):
        """POST /users as the demo org's own admin is rejected, not silently allowed."""
        headers = self._demo_admin_headers(app)

        response = client.post(
            "/api/auth/users",
            json={
                "username": "demospam",
                "email": "demospam@example.com",
                "password": "SecurePass123!",
                "role": "user",
            },
            headers=headers,
        )

        assert response.status_code == 401
        assert response.get_json()["error_code"] == "auth.user_not_found_or_inactive"

    def test_update_user_in_demo_org_is_rejected(self, client, app):
        """PUT /users/<id> as the demo org's own admin is rejected."""
        from app.features.membership.auth.domain.user_model import User
        from app.features.membership.organization.domain.demo_org_service import (
            DemoOrgService,
        )

        headers = self._demo_admin_headers(app)
        with app.app_context():
            organization = DemoOrgService.get_or_create_demo_org()
            demo_admin_id = User.query.filter_by(
                organization_id=organization.id
            ).first().id

        response = client.put(
            f"/api/auth/users/{demo_admin_id}",
            json={"role": "user"},
            headers=headers,
        )

        assert response.status_code == 401
        assert response.get_json()["error_code"] == "auth.user_not_found_or_inactive"

    def test_delete_user_in_demo_org_is_rejected(self, client, app):
        """DELETE /users/<id> as the demo org's own admin is rejected."""
        headers = self._demo_admin_headers(app)

        # A non-existent id is enough to prove the restriction fires before
        # any lookup/self-delete-check even happens.
        response = client.delete(
            "/api/auth/users/999999",
            headers=headers,
        )

        assert response.status_code == 401
        assert response.get_json()["error_code"] == "auth.user_not_found_or_inactive"

    def test_reset_password_in_demo_org_is_rejected(self, client, app):
        """POST /users/<id>/reset-password as the demo org's own admin is rejected."""
        headers = self._demo_admin_headers(app)

        response = client.post(
            "/api/auth/users/999999/reset-password",
            json={"password": "BrandNewPass123!"},
            headers=headers,
        )

        assert response.status_code == 401
        assert response.get_json()["error_code"] == "auth.user_not_found_or_inactive"

    def test_list_users_in_demo_org_is_rejected_too(self, client, app):
        """Even read-only GET /users is refused: the token itself is no longer accepted."""
        headers = self._demo_admin_headers(app)

        response = client.get("/api/auth/users", headers=headers)

        assert response.status_code == 401

    def test_set_permissions_in_demo_org_is_rejected(self, client, app):
        """PUT /users/<id>/permissions as the demo org's own admin is rejected."""
        headers = self._demo_admin_headers(app)

        response = client.put(
            "/api/auth/users/999999/permissions",
            json={"features": ["items"]},
            headers=headers,
        )

        assert response.status_code == 401
        assert response.get_json()["error_code"] == "auth.user_not_found_or_inactive"


class TestUserPermissionsRoute:
    """Test cases for PUT /auth/users/<id>/permissions (AT-167)."""

    def test_set_permissions_success(self, client, admin_auth_headers, test_user):
        """Admin sets a user's permissions and gets the granted list back."""
        response = client.put(
            f"/api/auth/users/{test_user['id']}/permissions",
            json={"features": ["items:write", "draws:read"], "current_password": "AdminPass123!"},
            headers=admin_auth_headers,
        )

        assert response.status_code == 200
        data = response.get_json()
        assert sorted(data["permissions"]) == ["draws:read", "items:read", "items:write"]

    def test_set_permissions_reflected_on_subsequent_get(
        self, client, admin_auth_headers, test_user
    ):
        """A user's GET detail reflects previously-set permissions (AT-166's to_dict change)."""
        client.put(
            f"/api/auth/users/{test_user['id']}/permissions",
            json={"features": ["reports:read"], "current_password": "AdminPass123!"},
            headers=admin_auth_headers,
        )

        response = client.get(
            f"/api/auth/users/{test_user['id']}", headers=admin_auth_headers
        )

        assert response.status_code == 200
        assert response.get_json()["user"]["permissions"] == ["reports:read"]

    def test_set_permissions_as_regular_user_forbidden(
        self, client, auth_headers, test_user
    ):
        """A non-admin cannot set anyone's permissions."""
        response = client.put(
            f"/api/auth/users/{test_user['id']}/permissions",
            json={"features": ["items"]},
            headers=auth_headers,
        )

        assert response.status_code == 403

    def test_set_permissions_invalid_feature(self, client, admin_auth_headers, test_user):
        """An unknown feature key is rejected with the dedicated error_code."""
        response = client.put(
            f"/api/auth/users/{test_user['id']}/permissions",
            json={"features": ["not-a-real-feature"]},
            headers=admin_auth_headers,
        )

        assert response.status_code == 400
        assert response.get_json()["error_code"] == "user.invalid_permission_feature"

    def test_set_permissions_user_not_found(self, client, admin_auth_headers):
        """Setting permissions for a nonexistent user id is 404."""
        response = client.put(
            "/api/auth/users/999999/permissions",
            json={"features": ["items"]},
            headers=admin_auth_headers,
        )

        assert response.status_code == 404

    def test_set_permissions_of_other_org_user_returns_404(
        self, client, app, admin_auth_headers
    ):
        """PUT on a different org's user id is rejected as not-found, not applied."""
        _organization, other_admin, _headers = (
            TestUserAdminOperationsCrossTenantIsolation._second_org_admin(app)
        )

        response = client.put(
            f"/api/auth/users/{other_admin.id}/permissions",
            json={"features": ["items"]},
            headers=admin_auth_headers,
        )

        assert response.status_code == 404

        TestUserAdminOperationsCrossTenantIsolation._cleanup_org(
            app, other_admin.organization_id
        )
