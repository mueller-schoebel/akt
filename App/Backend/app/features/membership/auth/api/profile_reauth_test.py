"""Re-authentication hardening around credential changes (#847 review findings 2-5).

``PUT /api/auth/profile`` needs ``current_password``; these tests make sure the
check cannot be sidestepped (admin endpoints on the own account), brute-forced
(rate limit), half-applied (password committed before a failing email) or
crashed (non-string fields).
"""

import pytest
from sqlalchemy.exc import OperationalError

from app import db
from app.features.membership.auth.domain.auth_service import AuthService
from app.features.membership.auth.domain.user_model import User
from app.features.membership.organization.domain.organization_model import Organization
from app.features.membership.super_admin.domain.super_admin_model import SuperAdmin

PROFILE_URL = "/api/auth/profile"
ADMIN_PASSWORD = "AdminPass123!"
USER_PASSWORD = "TestPass123!"


def _user(user_id):
    db.session.expire_all()
    return db.session.get(User, user_id)


class TestAdminEndpointsRejectOwnAccount:
    """A (leaked) admin access token must not change its own credentials without re-auth."""

    def test_reset_own_password_is_rejected(self, client, admin_user, admin_auth_headers):
        resp = client.post(
            f"/api/auth/users/{admin_user['id']}/reset-password",
            json={"password": "Hijacked123!"},
            headers=admin_auth_headers,
        )

        assert resp.status_code == 400, resp.get_json()
        assert resp.get_json()["error_code"] == "user.self_credentials_via_profile"
        assert _user(admin_user["id"]).check_password(ADMIN_PASSWORD)

    def test_reset_own_password_is_rejected_before_strength_check(self, client, admin_user, admin_auth_headers):
        """A weak password must not reveal the strength rules first: the self-ID check wins."""
        resp = client.post(
            f"/api/auth/users/{admin_user['id']}/reset-password",
            json={"password": "weak"},
            headers=admin_auth_headers,
        )

        assert resp.status_code == 400, resp.get_json()
        assert resp.get_json()["error_code"] == "user.self_credentials_via_profile"

    def test_change_own_email_is_rejected(self, client, admin_user, admin_auth_headers):
        resp = client.put(
            f"/api/auth/users/{admin_user['id']}",
            json={"email": "takeover@example.com"},
            headers=admin_auth_headers,
        )

        assert resp.status_code == 400, resp.get_json()
        assert resp.get_json()["error_code"] == "user.self_credentials_via_profile"
        assert _user(admin_user["id"]).email == admin_user["email"]

    @pytest.mark.parametrize("target", ["admin_user", "test_user"])
    def test_invalid_new_email_is_an_email_error(self, client, request, admin_auth_headers, target):
        """The format is checked first, for the own account and for others (#68)."""
        user = request.getfixturevalue(target)
        resp = client.put(
            f"/api/auth/users/{user['id']}", json={"email": "invalid-email"}, headers=admin_auth_headers
        )

        assert resp.status_code == 400, resp.get_json()
        assert resp.get_json()["error_code"] == "user.email_invalid"
        assert _user(user["id"]).email == user["email"]

    def test_taken_email_of_another_user_is_a_conflict(self, client, admin_user, test_user, admin_auth_headers):
        resp = client.put(
            f"/api/auth/users/{test_user['id']}",
            json={"email": admin_user["email"]},
            headers=admin_auth_headers,
        )

        assert resp.status_code == 409, resp.get_json()
        assert resp.get_json()["error_code"] == "user.email_exists"

    def test_own_unchanged_email_is_still_accepted(self, client, admin_user, admin_auth_headers):
        """The edit modal always sends the email; an unchanged one is not a credential change."""
        resp = client.put(
            f"/api/auth/users/{admin_user['id']}",
            json={"email": f"  {admin_user['email']} ", "role": "admin"},
            headers=admin_auth_headers,
        )

        assert resp.status_code == 200, resp.get_json()

    @pytest.mark.parametrize("legacy_email", ["Legacy.Admin@EXAMPLE.com", " legacy.admin@example.com "])
    def test_own_role_edit_with_unnormalized_legacy_email_is_accepted(
        self, client, admin_user, admin_auth_headers, legacy_email
    ):
        """Stored emails from old data or seeds may not be normalized; sending them back unchanged is no credential change."""
        admin = _user(admin_user["id"])
        admin.email = legacy_email
        db.session.commit()

        resp = client.put(
            f"/api/auth/users/{admin_user['id']}",
            json={"email": legacy_email, "role": "admin", "is_active": True},
            headers=admin_auth_headers,
        )

        assert resp.status_code == 200, resp.get_json()

    def test_other_users_are_unaffected(self, client, test_user, admin_auth_headers):
        reset = client.post(
            f"/api/auth/users/{test_user['id']}/reset-password",
            json={"password": "ResetPass123!", "current_password": ADMIN_PASSWORD},
            headers=admin_auth_headers,
        )
        update = client.put(
            f"/api/auth/users/{test_user['id']}",
            json={"email": "renamed@example.com"},
            headers=admin_auth_headers,
        )

        assert reset.status_code == 200 and update.status_code == 200


class TestProfileUpdateRateLimit:
    """Wrong current passwords on PUT /profile are limited like /login."""

    def test_sixth_attempt_is_rate_limited(self, client, test_user, auth_headers):
        body = {"password": "NewSecurePass123!", "current_password": "WrongPass123!"}
        statuses = [client.put(PROFILE_URL, json=body, headers=auth_headers).status_code for _ in range(6)]

        assert statuses == [403] * 5 + [429]

    def test_limit_is_per_user_not_only_per_ip(self, client, test_user, admin_user, auth_headers, admin_auth_headers):
        body = {"email": "x@example.com", "current_password": "WrongPass123!"}
        for _ in range(5):
            client.put(PROFILE_URL, json=body, headers=auth_headers)

        other = client.put(PROFILE_URL, json=body, headers=admin_auth_headers)

        assert other.status_code == 403

    def test_successful_changes_count_too(self, client, test_user, auth_headers):
        """Every request is counted on entry, so N parallel guesses cannot all pass the pre-check (#867)."""
        for i in range(5):
            ok = client.put(
                PROFILE_URL,
                json={"email": f"ok{i}@example.com", "current_password": USER_PASSWORD},
                headers=auth_headers,
            )
            assert ok.status_code == 200, ok.get_json()

        sixth = client.put(
            PROFILE_URL,
            json={"email": "ok5@example.com", "current_password": USER_PASSWORD},
            headers=auth_headers,
        )

        assert sixth.status_code == 429
        assert _user(test_user["id"]).email == "ok4@example.com"

    def test_failures_and_successes_share_one_budget(self, client, test_user, auth_headers):
        wrong = {"email": "x@example.com", "current_password": "WrongPass123!"}
        first = [client.put(PROFILE_URL, json=wrong, headers=auth_headers).status_code for _ in range(4)]
        ok = client.put(PROFILE_URL, json={"email": "ok@example.com", "current_password": USER_PASSWORD}, headers=auth_headers)
        sixth = client.put(PROFILE_URL, json=wrong, headers=auth_headers)

        assert first == [403] * 4
        assert ok.status_code == 200, ok.get_json()
        assert sixth.status_code == 429

    @staticmethod
    def _wrong_password_put(client, token):
        return client.put(
            PROFILE_URL,
            json={"email": "x@example.com", "current_password": "WrongPass123!"},
            headers={"Authorization": f"Bearer {token}"},
        )

    def _exhaust(self, client, token):
        statuses = [self._wrong_password_put(client, token).status_code for _ in range(6)]
        assert 429 not in statuses[:5] and statuses[5] == 429, statuses

    @pytest.fixture
    def colliding_tokens(self, app, test_organization):
        """Access tokens of a User and a SuperAdmin with the same integer id, i.e. the same ``sub``."""
        from flask_jwt_extended import decode_token

        shared_id = 987654  # explicit, far above both sequences
        with app.app_context():
            user = User(id=shared_id, username="collide", email="collide@example.com", organization_id=test_organization["id"])
            user.set_password(USER_PASSWORD)
            super_admin = SuperAdmin(id=shared_id, username="collide", email="collide@example.com")
            super_admin.set_password(USER_PASSWORD)
            db.session.add_all([user, super_admin])
            db.session.commit()
            tokens = {
                "user": AuthService.generate_tokens(user)["access_token"],
                "super_admin": AuthService.generate_tokens(super_admin)["access_token"],
            }
            assert {decode_token(token)["sub"] for token in tokens.values()} == {str(shared_id)}
        return tokens

    @pytest.mark.parametrize(("exhausted", "other"), [("user", "super_admin"), ("super_admin", "user")])
    def test_user_and_super_admin_with_the_same_id_have_separate_buckets(self, client, colliding_tokens, exhausted, other):
        self._exhaust(client, colliding_tokens[exhausted])

        assert self._wrong_password_put(client, colliding_tokens[other]).status_code != 429

    @pytest.mark.parametrize("exhaust_customer", [True, False])
    def test_customer_token_is_counted_in_its_own_bucket(self, app, client, auth_headers, exhaust_customer):
        """A CustomerAccount token reaches the limiter and counts, but never against a User's budget.

        CustomerAccount ids are UUIDs, so its ``sub`` cannot equal a User's
        integer id; the key test below covers an equal ``sub`` directly.
        """
        from app.features.membership.customer_account.domain.models import (
            CustomerAccount,
        )

        with app.app_context():
            account = CustomerAccount(email="buyer@example.com")
            account.set_password("SecurePass123!")
            db.session.add(account)
            db.session.commit()
            customer_token = AuthService.generate_tokens(account)["access_token"]
        user_token = auth_headers["Authorization"].removeprefix("Bearer ")

        exhausted, other = (customer_token, user_token) if exhaust_customer else (user_token, customer_token)
        self._exhaust(client, exhausted)

        assert self._wrong_password_put(client, other).status_code != 429

    def test_each_unsupported_principal_has_its_own_code(self, app, client, colliding_tokens):
        """PUT /profile serves org users only; customers and super admins get their own code (#68)."""
        from app.features.membership.customer_account.domain.models import (
            CustomerAccount,
        )

        with app.app_context():
            account = CustomerAccount(email="buyer@example.com")
            account.set_password("SecurePass123!")
            db.session.add(account)
            db.session.commit()
            customer_token = AuthService.generate_tokens(account)["access_token"]

        customer = self._wrong_password_put(client, customer_token)
        super_admin = self._wrong_password_put(client, colliding_tokens["super_admin"])

        assert (customer.status_code, customer.get_json()["error_code"]) == (400, "auth.customer_profile_unsupported")
        assert (super_admin.status_code, super_admin.get_json()["error_code"]) == (
            400,
            "auth.super_admin_profile_unsupported",
        )

    @pytest.mark.parametrize(
        ("claims_a", "claims_b"),
        [
            ({"sub": "1", "principal_type": "customer_account"}, {"sub": "1"}),
            ({"sub": "1", "organization_id": "org-a"}, {"sub": "1", "organization_id": "org-b"}),
            ({"sub": "1", "organization_id": "org-a"}, {"sub": "1"}),
        ],
    )
    def test_rate_limit_keys_never_collide_across_principals(self, app, monkeypatch, claims_a, claims_b):
        from app.features.membership.auth.api import reauth_rate_limit

        keys = []
        for claims in (claims_a, claims_b):
            monkeypatch.setattr(reauth_rate_limit, "get_jwt", lambda claims=claims: claims)
            keys.append(reauth_rate_limit.reauth_rate_limit_key())

        assert keys[0] != keys[1]


class TestPasswordAndEmailChangeIsAtomic:
    """A failing email change must not leave a half-applied password change behind."""

    @pytest.mark.parametrize(
        ("email", "status", "error_code"),
        [("invalid-email", 400, "user.email_invalid"), ("other@example.com", 409, "user.email_exists")],
    )
    def test_bad_email_keeps_old_password_and_session(self, client, test_user, auth_headers, email, status, error_code):
        from app.features.membership.auth.domain.user_service import UserService

        UserService.create_user(
            username="otheruser",
            email="other@example.com",
            password="OtherPass123!",
            organization_id=test_user["organization_id"],
        )
        version_before = _user(test_user["id"]).token_version

        resp = client.put(
            PROFILE_URL,
            json={"email": email, "password": "NewSecurePass123!", "current_password": USER_PASSWORD},
            headers=auth_headers,
        )

        assert resp.status_code == status, resp.get_json()
        assert resp.get_json()["error_code"] == error_code
        user = _user(test_user["id"])
        assert user.check_password(USER_PASSWORD)
        assert user.token_version == version_before
        assert client.get(PROFILE_URL, headers=auth_headers).status_code == 200

    def test_db_error_in_password_step_changes_nothing(self, client, test_user, auth_headers, monkeypatch):
        """A DB failure after the email step must not leave the new email persisted (one transaction)."""
        original_set_password = User.set_password

        def failing_set_password(self, password):
            original_set_password(self, password)  # hash set and token_version bumped, then the DB fails
            raise OperationalError("UPDATE users", {}, Exception("connection lost"))

        monkeypatch.setattr(User, "set_password", failing_set_password)
        version_before = _user(test_user["id"]).token_version

        resp = client.put(
            PROFILE_URL,
            json={"email": "half@example.com", "password": "NewSecurePass123!", "current_password": USER_PASSWORD},
            headers=auth_headers,
        )

        assert resp.status_code == 500, resp.get_json()
        db.session.rollback()
        user = _user(test_user["id"])
        assert user.email == test_user["email"]
        assert user.check_password(USER_PASSWORD)
        assert user.token_version == version_before

    def test_weak_password_keeps_old_email(self, client, test_user, auth_headers):
        resp = client.put(
            PROFILE_URL,
            json={"email": "new@example.com", "password": "weak", "current_password": USER_PASSWORD},
            headers=auth_headers,
        )

        assert resp.status_code == 400
        assert _user(test_user["id"]).email == test_user["email"]

    def test_both_changes_apply_together(self, client, test_user, auth_headers):
        resp = client.put(
            PROFILE_URL,
            json={"email": "both@example.com", "password": "NewSecurePass123!", "current_password": USER_PASSWORD},
            headers=auth_headers,
        )

        assert resp.status_code == 200, resp.get_json()
        user = _user(test_user["id"])
        assert user.email == "both@example.com"
        assert user.check_password("NewSecurePass123!")


class TestProfileUpdateFieldTypes:
    """Non-string fields are a 400, never a 500."""

    @pytest.mark.parametrize(
        "body",
        [
            {"email": 5, "current_password": USER_PASSWORD},
            {"email": None, "current_password": USER_PASSWORD},
            {"password": 12345678, "current_password": USER_PASSWORD},
            {"password": ["NewSecurePass123!"], "current_password": USER_PASSWORD},
        ],
    )
    def test_non_string_new_values_are_rejected(self, client, test_user, auth_headers, body):
        resp = client.put(PROFILE_URL, json=body, headers=auth_headers)

        assert resp.status_code == 400, resp.get_data(as_text=True)
        user = _user(test_user["id"])
        assert user.email == test_user["email"] and user.check_password(USER_PASSWORD)

    @pytest.mark.parametrize("current_password", [12345678, ["TestPass123!"], {"a": 1}])
    def test_non_string_current_password_is_rejected(self, client, test_user, auth_headers, current_password):
        resp = client.put(
            PROFILE_URL,
            json={"email": "x@example.com", "current_password": current_password},
            headers=auth_headers,
        )

        assert resp.status_code == 403, resp.get_data(as_text=True)
        assert resp.get_json()["error_code"] == "auth.reauth_invalid"
        assert _user(test_user["id"]).email == test_user["email"]

    @pytest.mark.parametrize("extra", [{}, {"current_password": None}, {"current_password": ""}])
    def test_missing_current_password_is_asked_for(self, client, test_user, auth_headers, extra):
        resp = client.put(PROFILE_URL, json={"email": "x@example.com", **extra}, headers=auth_headers)

        assert resp.status_code == 400, resp.get_json()
        assert resp.get_json()["error_code"] == "auth.reauth_required"
        assert _user(test_user["id"]).email == test_user["email"]


class TestProfileDemoOrgGuard:
    """The demo org's shared account must not change its credentials (#954)."""

    @staticmethod
    def _make_demo(user_id, organization_id):
        """Turn the org into the demo org and the user into its shared demo-role account."""
        db.session.get(Organization, organization_id).is_demo = True
        db.session.get(User, user_id).role = "demo"
        db.session.commit()

    @pytest.mark.parametrize(
        "body",
        [
            {"password": "NewSecurePass123!", "current_password": USER_PASSWORD},
            {"email": "demo-new@example.com", "current_password": USER_PASSWORD},
        ],
    )
    @pytest.mark.parametrize(
        ("allowlisted", "error_code"),
        [
            # The deny-by-default demo allowlist (demo_access.py) already refuses the route.
            (False, "demo.action_not_allowed"),
            # Should the route ever be allowlisted, the route's own guard still refuses it.
            (True, "user.demo_org_restricted"),
        ],
    )
    def test_demo_org_user_is_rejected_and_nothing_changes(
        self, client, test_user, auth_headers, monkeypatch, body, allowlisted, error_code
    ):
        from app.core.shared.utils import demo_access

        if allowlisted:
            monkeypatch.setattr(demo_access, "is_demo_action_allowed", lambda _method, _rule: True)
        self._make_demo(test_user["id"], test_user["organization_id"])
        version_before = _user(test_user["id"]).token_version

        resp = client.put(PROFILE_URL, json=body, headers=auth_headers)

        assert resp.status_code == 403, resp.get_json()
        assert resp.get_json()["error_code"] == error_code
        assert "access_token" not in resp.get_json()
        user = _user(test_user["id"])
        assert user.check_password(USER_PASSWORD)
        assert user.email == test_user["email"]
        assert user.token_version == version_before

    def test_regular_org_user_can_still_change_password(self, client, test_user, auth_headers):
        resp = client.put(
            PROFILE_URL,
            json={"password": "NewSecurePass123!", "current_password": USER_PASSWORD},
            headers=auth_headers,
        )

        assert resp.status_code == 200, resp.get_json()
        assert "access_token" in resp.get_json()


class TestProfileValidationErrorCodes:
    """Distinct codes let the dialog tell a bad email from a weak password (#954)."""

    def test_weak_password_has_its_own_code(self, client, test_user, auth_headers):
        resp = client.put(
            PROFILE_URL,
            json={"password": "weak", "current_password": USER_PASSWORD},
            headers=auth_headers,
        )

        assert resp.status_code == 400
        assert resp.get_json()["error_code"] == "user.password_too_weak"

    def test_password_over_72_bytes_has_its_own_code(self, client, test_user, auth_headers):
        resp = client.put(
            PROFILE_URL,
            json={"password": "Aa1!" + "ä" * 36, "current_password": USER_PASSWORD},
            headers=auth_headers,
        )

        assert resp.status_code == 400
        assert resp.get_json()["error_code"] == "user.password_too_long"

    def test_over_long_current_password_is_wrong_not_a_crash(self, client, test_user, auth_headers):
        resp = client.put(
            PROFILE_URL,
            json={"email": "new@example.com", "current_password": "Aa1!" + "a" * 96},
            headers=auth_headers,
        )

        assert resp.status_code == 403
        assert resp.get_json()["error_code"] == "auth.reauth_invalid"

    def test_invalid_email_with_valid_password_is_an_email_error(self, client, test_user, auth_headers):
        version_before = _user(test_user["id"]).token_version

        resp = client.put(
            PROFILE_URL,
            json={"email": "invalid-email", "password": "NewSecurePass123!", "current_password": USER_PASSWORD},
            headers=auth_headers,
        )

        assert resp.status_code == 400
        assert resp.get_json()["error_code"] == "user.email_invalid"
        user = _user(test_user["id"])
        assert user.check_password(USER_PASSWORD)
        assert user.token_version == version_before

    def test_invalid_email_alone_has_the_email_code(self, client, test_user, auth_headers):
        resp = client.put(
            PROFILE_URL,
            json={"email": "invalid-email", "current_password": USER_PASSWORD},
            headers=auth_headers,
        )

        assert resp.status_code == 400
        assert resp.get_json()["error_code"] == "user.email_invalid"
