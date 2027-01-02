"""Re-authentication for admin-privilege actions on other accounts (#868).

A leaked admin access token alone must not create, promote or take over an
admin account: these actions need the caller's ``current_password``, share the
profile's rate-limit budget and are written to the audit log without PII.
"""

import pytest

from app import db
from app.features.membership.auth.domain.user_model import User

USERS_URL = "/api/auth/users"
PROFILE_URL = "/api/auth/profile"
ADMIN_PASSWORD = "AdminPass123!"
NEW_PASSWORD = "BrandNewPass123!"
PRIVILEGED_EVENT = "audit.admin_privileged_action"
FAILED_EVENT = "audit.admin_reauth_failed"
MISSING_EVENT = "audit.admin_reauth_missing"
RATE_LIMITED_EVENT = "audit.reauth_rate_limited"


def _user(user_id):
    db.session.expire_all()
    return db.session.get(User, user_id)


def _audit_records(caplog, event):
    return [r for r in caplog.records if getattr(r, "event", None) == event]


@pytest.fixture
def other_admin(app, test_organization):
    """A second admin in the caller's organization."""
    with app.app_context():
        user = User(
            username="secondadmin",
            email="second.admin@example.com",
            role="admin",
            organization_id=test_organization["id"],
        )
        user.set_password("SecondPass123!")
        db.session.add(user)
        db.session.commit()
        return {"id": user.id, "email": user.email, "username": user.username}


def _new_admin_body(**extra):
    return {
        "username": "freshadmin",
        "email": "fresh.admin@example.com",
        "password": NEW_PASSWORD,
        "role": "admin",
        **extra,
    }


class TestCreateAdmin:
    """POST /users with role admin needs the caller's current password."""

    def test_without_current_password_is_rejected_and_audited(self, client, admin_user, admin_auth_headers, caplog):
        with caplog.at_level("INFO"):
            resp = client.post(USERS_URL, json=_new_admin_body(), headers=admin_auth_headers)

        assert resp.status_code == 400, resp.get_json()
        assert resp.get_json()["error_code"] == "auth.reauth_required"
        assert User.query.filter_by(username="freshadmin").first() is None
        [record] = _audit_records(caplog, MISSING_EVENT)
        assert (record.actor_id, record.target_id, record.action) == (admin_user["id"], None, "create_admin")
        assert "freshadmin" not in f"{record.getMessage()} {vars(record)}"

    def test_wrong_current_password_is_rejected_with_403_not_401(self, client, admin_user, admin_auth_headers, caplog):
        """403, never 401: the frontend would refresh the token and replay a 401."""
        with caplog.at_level("INFO"):
            resp = client.post(
                USERS_URL, json=_new_admin_body(current_password="WrongPass123!"), headers=admin_auth_headers
            )

        assert resp.status_code == 403, resp.get_json()
        assert resp.get_json()["error_code"] == "auth.reauth_invalid"
        assert User.query.filter_by(username="freshadmin").first() is None
        [record] = _audit_records(caplog, FAILED_EVENT)
        assert (record.actor_id, record.target_id, record.action) == (admin_user["id"], None, "create_admin")

    def test_reauth_precedes_password_strength_check(self, client, admin_user, admin_auth_headers):
        resp = client.post(USERS_URL, json=_new_admin_body(password="weak"), headers=admin_auth_headers)

        assert resp.get_json()["error_code"] == "auth.reauth_required"

    def test_with_current_password_creates_and_audits_without_pii(self, client, admin_user, admin_auth_headers, caplog):
        with caplog.at_level("INFO"):
            resp = client.post(
                USERS_URL, json=_new_admin_body(current_password=ADMIN_PASSWORD), headers=admin_auth_headers
            )

        assert resp.status_code == 201, resp.get_json()
        new_id = resp.get_json()["user"]["id"]
        [record] = _audit_records(caplog, PRIVILEGED_EVENT)
        assert (record.actor_id, record.target_id, record.action) == (admin_user["id"], new_id, "create_admin")
        assert record.organization_id == str(admin_user["organization_id"])
        rendered = f"{record.getMessage()} {vars(record)}"
        for pii in ("freshadmin", "fresh.admin@example.com", admin_user["username"], admin_user["email"], ADMIN_PASSWORD):
            assert pii not in rendered

    def test_plain_user_needs_no_current_password(self, client, admin_auth_headers, caplog):
        with caplog.at_level("INFO"):
            resp = client.post(
                USERS_URL, json={**_new_admin_body(), "role": "user"}, headers=admin_auth_headers
            )

        assert resp.status_code == 201, resp.get_json()
        assert not _audit_records(caplog, PRIVILEGED_EVENT)


class TestPromoteToAdmin:
    """PUT /users/<id> changing the role to admin needs the caller's current password."""

    def test_without_current_password_is_rejected(self, client, test_user, admin_auth_headers):
        resp = client.put(f"{USERS_URL}/{test_user['id']}", json={"role": "admin"}, headers=admin_auth_headers)

        assert resp.status_code == 400, resp.get_json()
        assert resp.get_json()["error_code"] == "auth.reauth_required"
        assert _user(test_user["id"]).role == "user"

    def test_wrong_current_password_is_rejected(self, client, test_user, admin_auth_headers):
        resp = client.put(
            f"{USERS_URL}/{test_user['id']}",
            json={"role": "admin", "current_password": "WrongPass123!"},
            headers=admin_auth_headers,
        )

        assert resp.status_code == 403, resp.get_json()
        assert resp.get_json()["error_code"] == "auth.reauth_invalid"
        assert _user(test_user["id"]).role == "user"

    @pytest.mark.parametrize("current_password", [123, ["x"], True])
    def test_non_string_current_password_is_rejected(self, client, test_user, admin_auth_headers, current_password):
        resp = client.put(
            f"{USERS_URL}/{test_user['id']}",
            json={"role": "admin", "current_password": current_password},
            headers=admin_auth_headers,
        )

        assert resp.status_code in (400, 403), resp.get_json()
        assert _user(test_user["id"]).role == "user"

    def test_with_current_password_promotes_and_audits(self, client, admin_user, test_user, admin_auth_headers, caplog):
        with caplog.at_level("INFO"):
            resp = client.put(
                f"{USERS_URL}/{test_user['id']}",
                json={"role": "admin", "current_password": ADMIN_PASSWORD},
                headers=admin_auth_headers,
            )

        assert resp.status_code == 200, resp.get_json()
        assert _user(test_user["id"]).role == "admin"
        [record] = _audit_records(caplog, PRIVILEGED_EVENT)
        assert (record.actor_id, record.target_id, record.action) == (
            admin_user["id"],
            test_user["id"],
            "promote_to_admin",
        )

    def test_ordinary_edit_of_a_user_needs_no_password(self, client, test_user, admin_auth_headers):
        resp = client.put(
            f"{USERS_URL}/{test_user['id']}",
            json={"email": "renamed.user@example.com", "role": "user", "is_active": True},
            headers=admin_auth_headers,
        )

        assert resp.status_code == 200, resp.get_json()

    def test_demoting_an_admin_needs_a_password_since_991(self, client, other_admin, admin_auth_headers):
        """#868 left demotion open; #991 gates it (see admin_lockout_routes_test.py)."""
        resp = client.put(f"{USERS_URL}/{other_admin['id']}", json={"role": "user"}, headers=admin_auth_headers)

        assert resp.get_json()["error_code"] == "auth.reauth_required"
        assert _user(other_admin["id"]).role == "admin"

    def test_other_org_target_is_404_before_reauth(self, client, app, admin_auth_headers):
        from app.features.membership.organization.domain.organization_service import (
            OrganizationService,
        )

        with app.app_context():
            _org, foreign = OrganizationService.create_organization(
                name="Fremder Verein e.V.",
                slug="fremder-verein",
                admin_username="foreignadmin",
                admin_email="foreign@fremder-verein.example.com",
                admin_password="ForeignPass123!",
            )
            foreign_id = foreign.id

        resp = client.put(f"{USERS_URL}/{foreign_id}", json={"role": "admin"}, headers=admin_auth_headers)

        assert resp.status_code == 404, resp.get_json()


class TestOtherAdminCredentials:
    """Email change and password reset of another admin need the caller's current password."""

    def test_email_change_without_current_password_is_rejected(self, client, other_admin, admin_auth_headers):
        resp = client.put(
            f"{USERS_URL}/{other_admin['id']}",
            json={"email": "takeover@example.com", "role": "admin", "is_active": True},
            headers=admin_auth_headers,
        )

        assert resp.status_code == 400, resp.get_json()
        assert resp.get_json()["error_code"] == "auth.reauth_required"
        assert _user(other_admin["id"]).email == other_admin["email"]

    def test_unchanged_email_of_an_admin_needs_no_password(self, client, other_admin, admin_auth_headers):
        """The edit dialog always sends email and role; unchanged values are no protected change."""
        resp = client.put(
            f"{USERS_URL}/{other_admin['id']}",
            json={"email": " second.admin@EXAMPLE.com ", "role": "admin", "is_active": True},
            headers=admin_auth_headers,
        )

        assert resp.status_code == 200, resp.get_json()
        assert _user(other_admin["id"]).email == "second.admin@example.com"

    def test_email_change_with_current_password_is_applied_and_audited(
        self, client, admin_user, other_admin, admin_auth_headers, caplog
    ):
        with caplog.at_level("INFO"):
            resp = client.put(
                f"{USERS_URL}/{other_admin['id']}",
                json={"email": "new.second@example.com", "current_password": ADMIN_PASSWORD},
                headers=admin_auth_headers,
            )

        assert resp.status_code == 200, resp.get_json()
        assert _user(other_admin["id"]).email == "new.second@example.com"
        [record] = _audit_records(caplog, PRIVILEGED_EVENT)
        assert record.action == "change_admin_email"
        assert "new.second@example.com" not in f"{record.getMessage()} {vars(record)}"

    def test_reset_without_current_password_is_rejected(self, client, other_admin, admin_auth_headers):
        resp = client.post(
            f"{USERS_URL}/{other_admin['id']}/reset-password",
            json={"password": NEW_PASSWORD},
            headers=admin_auth_headers,
        )

        assert resp.status_code == 400, resp.get_json()
        assert resp.get_json()["error_code"] == "auth.reauth_required"
        assert _user(other_admin["id"]).check_password("SecondPass123!")

    def test_reset_with_wrong_current_password_is_rejected(self, client, other_admin, admin_auth_headers):
        resp = client.post(
            f"{USERS_URL}/{other_admin['id']}/reset-password",
            json={"password": NEW_PASSWORD, "current_password": "WrongPass123!"},
            headers=admin_auth_headers,
        )

        assert resp.status_code == 403, resp.get_json()
        assert resp.get_json()["error_code"] == "auth.reauth_invalid"
        assert _user(other_admin["id"]).check_password("SecondPass123!")

    def test_reset_with_current_password_is_applied_and_audited(
        self, client, admin_user, other_admin, admin_auth_headers, caplog
    ):
        with caplog.at_level("INFO"):
            resp = client.post(
                f"{USERS_URL}/{other_admin['id']}/reset-password",
                json={"password": NEW_PASSWORD, "current_password": ADMIN_PASSWORD},
                headers=admin_auth_headers,
            )

        assert resp.status_code == 200, resp.get_json()
        assert _user(other_admin["id"]).check_password(NEW_PASSWORD)
        [record] = _audit_records(caplog, PRIVILEGED_EVENT)
        assert (record.actor_id, record.target_id, record.action) == (
            admin_user["id"],
            other_admin["id"],
            "reset_admin_password",
        )

    @pytest.mark.parametrize(
        ("extra", "status", "error_code"),
        [
            ({}, 400, "auth.reauth_required"),
            ({"current_password": "WrongPass123!"}, 403, "auth.reauth_invalid"),
        ],
    )
    def test_reset_of_a_plain_user_needs_the_current_password(
        self, client, test_user, admin_auth_headers, extra, status, error_code
    ):
        resp = client.post(
            f"{USERS_URL}/{test_user['id']}/reset-password",
            json={"password": NEW_PASSWORD, **extra},
            headers=admin_auth_headers,
        )

        assert resp.status_code == status, resp.get_json()
        assert resp.get_json()["error_code"] == error_code
        assert not _user(test_user["id"]).check_password(NEW_PASSWORD)

    def test_reset_of_a_plain_user_with_current_password_is_audited(
        self, client, admin_user, test_user, admin_auth_headers, caplog
    ):
        with caplog.at_level("INFO"):
            resp = client.post(
                f"{USERS_URL}/{test_user['id']}/reset-password",
                json={"password": NEW_PASSWORD, "current_password": ADMIN_PASSWORD},
                headers=admin_auth_headers,
            )

        assert resp.status_code == 200, resp.get_json()
        assert _user(test_user["id"]).check_password(NEW_PASSWORD)
        [record] = _audit_records(caplog, PRIVILEGED_EVENT)
        assert (record.actor_id, record.target_id, record.action) == (
            admin_user["id"],
            test_user["id"],
            "reset_user_password",
        )


class TestReauthRateLimit:
    """Current-password guesses share one budget per principal with PUT /profile."""

    def _wrong_reset(self, client, target_id, headers):
        return client.post(
            f"{USERS_URL}/{target_id}/reset-password",
            json={"password": NEW_PASSWORD, "current_password": "WrongPass123!"},
            headers=headers,
        )

    def test_sixth_guess_is_rate_limited(self, client, other_admin, admin_auth_headers):
        statuses = [self._wrong_reset(client, other_admin["id"], admin_auth_headers).status_code for _ in range(6)]

        assert statuses == [403] * 5 + [429]

    def test_breach_answers_with_an_error_code(self, client, other_admin, admin_auth_headers):
        for _ in range(5):
            self._wrong_reset(client, other_admin["id"], admin_auth_headers)

        resp = self._wrong_reset(client, other_admin["id"], admin_auth_headers)

        assert resp.status_code == 429
        assert resp.get_json()["error_code"] == "auth.rate_limited"

    def test_requests_without_current_password_are_not_counted(self, client, test_user, other_admin, admin_auth_headers):
        """Ordinary user management must not be throttled by the re-auth budget."""
        for i in range(6):
            resp = client.put(
                f"{USERS_URL}/{test_user['id']}",
                json={"email": f"user{i}@example.com", "role": "user", "is_active": True},
                headers=admin_auth_headers,
            )
            assert resp.status_code == 200, resp.get_json()

        assert self._wrong_reset(client, other_admin["id"], admin_auth_headers).status_code == 403

    def test_non_json_content_type_never_reaches_a_password_check_or_the_budget(
        self, client, other_admin, admin_auth_headers
    ):
        """The limiter and the verifier parse the body the same way: no JSON object, no password."""
        for _ in range(6):
            resp = client.post(
                f"{USERS_URL}/{other_admin['id']}/reset-password",
                data=f'{{"password": "{NEW_PASSWORD}", "current_password": "{ADMIN_PASSWORD}"}}',
                content_type="text/plain",
                headers=admin_auth_headers,
            )
            assert resp.status_code in (400, 415), resp.get_data(as_text=True)

        assert _user(other_admin["id"]).check_password("SecondPass123!")
        assert self._wrong_reset(client, other_admin["id"], admin_auth_headers).status_code == 403

    @pytest.mark.parametrize("value", [123, ["WrongPass123!"]])
    def test_non_string_current_password_is_rejected(self, client, other_admin, admin_auth_headers, value):
        resp = client.post(
            f"{USERS_URL}/{other_admin['id']}/reset-password",
            json={"password": NEW_PASSWORD, "current_password": value},
            headers=admin_auth_headers,
        )

        assert resp.status_code in (400, 403), resp.get_json()
        assert _user(other_admin["id"]).check_password("SecondPass123!")

    def test_breach_is_audited_without_pii(self, client, admin_user, other_admin, admin_auth_headers, caplog):
        with caplog.at_level("INFO"):
            statuses = [self._wrong_reset(client, other_admin["id"], admin_auth_headers).status_code for _ in range(6)]

        assert statuses[-1] == 429
        [record] = _audit_records(caplog, RATE_LIMITED_EVENT)
        assert record.actor_id == str(admin_user["id"])
        assert record.endpoint and record.method == "POST"
        rendered = f"{record.getMessage()} {vars(record)}"
        for pii in (admin_user["username"], admin_user["email"], other_admin["email"], "WrongPass123!"):
            assert pii not in rendered

    def test_budget_is_shared_with_profile(self, client, admin_user, other_admin, admin_auth_headers):
        body = {"email": "x@example.com", "current_password": "WrongPass123!"}
        for _ in range(5):
            client.put(PROFILE_URL, json=body, headers=admin_auth_headers)

        assert self._wrong_reset(client, other_admin["id"], admin_auth_headers).status_code == 429
