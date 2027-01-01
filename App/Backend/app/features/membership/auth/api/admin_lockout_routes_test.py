"""Self-lockout guard and re-auth for removing admin access or granting permissions (#991, audit F-2).

Demoting, deactivating or deleting an admin and granting a feature permission
need the caller's ``current_password`` (same mechanism, budget and audit log as
#868). An admin may never demote or deactivate their own account.
"""

import pytest
from sqlalchemy.exc import IntegrityError

from app import db
from app.features.membership.auth.domain.user_model import User
from app.features.membership.auth.domain.user_permission_model import UserPermission

USERS_URL = "/api/auth/users"
ADMIN_PASSWORD = "AdminPass123!"
PRIVILEGED_EVENT = "audit.admin_privileged_action"
MISSING_EVENT = "audit.admin_reauth_missing"


def _user(user_id):
    db.session.expire_all()
    return db.session.get(User, user_id)


def _audit_actions(caplog, event):
    return [(r.target_id, r.action) for r in caplog.records if getattr(r, "event", None) == event]


@pytest.fixture
def other_admin(app, test_organization):
    """A second active admin in the caller's organization."""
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
        return {"id": user.id}


class TestSelfLockout:
    """PUT on the caller's own account must not take its admin access away."""

    @pytest.mark.parametrize("change", [{"role": "user"}, {"is_active": False}])
    def test_own_demotion_or_deactivation_is_refused_before_reauth(
        self, client, admin_user, other_admin, admin_auth_headers, change
    ):
        """Refused even with a correct password, and before the password is checked."""
        for body in (change, {**change, "current_password": ADMIN_PASSWORD}):
            resp = client.put(f"{USERS_URL}/{admin_user['id']}", json=body, headers=admin_auth_headers)

            assert resp.status_code == 400, resp.get_json()
            assert resp.get_json()["error_code"] == "user.self_lockout"
        me = _user(admin_user["id"])
        assert (me.role, me.is_active) == ("admin", True)

    def test_harmless_own_edit_resending_unchanged_values_passes(self, client, admin_user, admin_auth_headers):
        """The edit dialog always sends email, role and active flag."""
        resp = client.put(
            f"{USERS_URL}/{admin_user['id']}",
            json={"email": "admin@example.com", "role": "admin", "is_active": True},
            headers=admin_auth_headers,
        )

        assert resp.status_code == 200, resp.get_json()


class TestRemovingAnotherAdminNeedsReauth:
    """Demote, deactivate and delete of another admin need the caller's password."""

    @pytest.mark.parametrize(
        ("change", "action"),
        [({"role": "user"}, "demote_admin"), ({"is_active": False}, "deactivate_admin")],
    )
    def test_update_without_password_is_refused_and_audited(
        self, client, other_admin, admin_auth_headers, caplog, change, action
    ):
        with caplog.at_level("INFO"):
            resp = client.put(f"{USERS_URL}/{other_admin['id']}", json=change, headers=admin_auth_headers)

        assert resp.status_code == 400, resp.get_json()
        assert resp.get_json()["error_code"] == "auth.reauth_required"
        target = _user(other_admin["id"])
        assert (target.role, target.is_active) == ("admin", True)
        assert _audit_actions(caplog, MISSING_EVENT) == [(other_admin["id"], action)]

    @pytest.mark.parametrize(
        ("change", "action"),
        [({"role": "user"}, "demote_admin"), ({"is_active": False}, "deactivate_admin")],
    )
    def test_update_with_password_is_applied_and_audited(
        self, client, other_admin, admin_auth_headers, caplog, change, action
    ):
        with caplog.at_level("INFO"):
            resp = client.put(
                f"{USERS_URL}/{other_admin['id']}",
                json={**change, "current_password": ADMIN_PASSWORD},
                headers=admin_auth_headers,
            )

        assert resp.status_code == 200, resp.get_json()
        assert _audit_actions(caplog, PRIVILEGED_EVENT) == [(other_admin["id"], action)]

    def test_wrong_password_is_403(self, client, other_admin, admin_auth_headers):
        resp = client.put(
            f"{USERS_URL}/{other_admin['id']}",
            json={"role": "user", "current_password": "WrongPass123!"},
            headers=admin_auth_headers,
        )

        assert resp.status_code == 403, resp.get_json()
        assert resp.get_json()["error_code"] == "auth.reauth_invalid"

    def test_delete_without_password_is_refused(self, client, other_admin, admin_auth_headers):
        resp = client.delete(f"{USERS_URL}/{other_admin['id']}", headers=admin_auth_headers)

        assert resp.status_code == 400, resp.get_json()
        assert resp.get_json()["error_code"] == "auth.reauth_required"
        assert _user(other_admin["id"]) is not None

    def test_delete_with_wrong_password_is_403(self, client, other_admin, admin_auth_headers):
        resp = client.delete(
            f"{USERS_URL}/{other_admin['id']}",
            json={"current_password": "WrongPass123!"},
            headers=admin_auth_headers,
        )

        assert resp.status_code == 403, resp.get_json()
        assert _user(other_admin["id"]) is not None

    def test_delete_with_password_is_applied_and_audited(self, client, other_admin, admin_auth_headers, caplog):
        with caplog.at_level("INFO"):
            resp = client.delete(
                f"{USERS_URL}/{other_admin['id']}",
                json={"current_password": ADMIN_PASSWORD},
                headers=admin_auth_headers,
            )

        assert resp.status_code == 200, resp.get_json()
        assert _user(other_admin["id"]) is None
        assert _audit_actions(caplog, PRIVILEGED_EVENT) == [(other_admin["id"], "delete_admin")]


class TestPlainUserChangesNeedNoPassword:
    """Deactivating or deleting a non-admin cannot set up access, so no password."""

    def test_deactivate_plain_user(self, client, test_user, admin_auth_headers):
        resp = client.put(f"{USERS_URL}/{test_user['id']}", json={"is_active": False}, headers=admin_auth_headers)

        assert resp.status_code == 200, resp.get_json()

    def test_delete_plain_user(self, client, test_user, admin_auth_headers):
        resp = client.delete(f"{USERS_URL}/{test_user['id']}", headers=admin_auth_headers)

        assert resp.status_code == 200, resp.get_json()


class TestPermissionGrantsNeedReauth:
    """A new feature grant needs the password; revoking or resending the same set does not."""

    def _url(self, user_id):
        return f"{USERS_URL}/{user_id}/permissions"

    def _grant(self, app, user_id, *features):
        with app.app_context():
            for feature in features:
                db.session.add(UserPermission(user_id=user_id, feature=feature))
            db.session.commit()

    def test_new_grant_without_password_is_refused(self, client, test_user, admin_auth_headers):
        resp = client.put(self._url(test_user["id"]), json={"features": ["items:read"]}, headers=admin_auth_headers)

        assert resp.status_code == 400, resp.get_json()
        assert resp.get_json()["error_code"] == "auth.reauth_required"
        assert UserPermission.query.filter_by(user_id=test_user["id"]).count() == 0

    def test_new_grant_with_password_is_applied_and_audited(self, client, test_user, admin_auth_headers, caplog):
        with caplog.at_level("INFO"):
            resp = client.put(
                self._url(test_user["id"]),
                json={"features": ["items:read"], "current_password": ADMIN_PASSWORD},
                headers=admin_auth_headers,
            )

        assert resp.status_code == 200, resp.get_json()
        assert resp.get_json()["permissions"] == ["items:read"]
        assert _audit_actions(caplog, PRIVILEGED_EVENT) == [(test_user["id"], "grant_permissions")]

    def test_revoking_and_unchanged_sets_need_no_password(self, app, client, test_user, admin_auth_headers):
        self._grant(app, test_user["id"], "items:read", "items:write")

        unchanged = client.put(
            self._url(test_user["id"]), json={"features": ["items:write"]}, headers=admin_auth_headers
        )
        revoked = client.put(self._url(test_user["id"]), json={"features": []}, headers=admin_auth_headers)

        assert unchanged.status_code == 200, unchanged.get_json()
        assert revoked.status_code == 200, revoked.get_json()

    def test_other_org_target_is_404_before_reauth(self, client, admin_auth_headers):
        resp = client.put(self._url(999999), json={"features": ["items:read"]}, headers=admin_auth_headers)

        assert resp.status_code == 404, resp.get_json()


class TestReactivatingAnAdminNeedsReauth:
    """Reactivating a deactivated admin restores admin access, so it needs the password (#991 review)."""

    @pytest.fixture
    def dormant_admin(self, app, other_admin):
        with app.app_context():
            db.session.get(User, other_admin["id"]).is_active = False
            db.session.commit()
        return other_admin

    def test_without_password_is_refused(self, client, dormant_admin, admin_auth_headers):
        resp = client.put(f"{USERS_URL}/{dormant_admin['id']}", json={"is_active": True}, headers=admin_auth_headers)

        assert resp.status_code == 400, resp.get_json()
        assert resp.get_json()["error_code"] == "auth.reauth_required"
        assert _user(dormant_admin["id"]).is_active is False

    def test_with_password_is_applied_and_audited(self, client, dormant_admin, admin_auth_headers, caplog):
        with caplog.at_level("INFO"):
            resp = client.put(
                f"{USERS_URL}/{dormant_admin['id']}",
                json={"is_active": True, "current_password": ADMIN_PASSWORD},
                headers=admin_auth_headers,
            )

        assert resp.status_code == 200, resp.get_json()
        assert _audit_actions(caplog, PRIVILEGED_EVENT) == [(dormant_admin["id"], "reactivate_admin")]


class TestStatusChangesOfPlainUsersAreAudited:
    """Deactivating or reactivating a non-admin is recorded like for an admin, without a password."""

    def _set_stored_status(self, app, user_id, is_active):
        with app.app_context():
            db.session.get(User, user_id).is_active = is_active
            db.session.commit()

    @pytest.mark.parametrize(
        ("before", "after", "action"), [(True, False, "deactivate_user"), (False, True, "reactivate_user")]
    )
    def test_status_change_is_applied_and_audited_with_ids_only(
        self, app, client, test_user, admin_user, admin_auth_headers, caplog, before, after, action
    ):
        self._set_stored_status(app, test_user["id"], before)

        with caplog.at_level("INFO"):
            resp = client.put(f"{USERS_URL}/{test_user['id']}", json={"is_active": after}, headers=admin_auth_headers)

        assert resp.status_code == 200, resp.get_json()
        assert _user(test_user["id"]).is_active is after
        [record] = [r for r in caplog.records if getattr(r, "event", None) == PRIVILEGED_EVENT]
        assert (record.actor_id, record.target_id, record.action) == (admin_user["id"], test_user["id"], action)
        assert record.organization_id == str(admin_user["organization_id"])
        assert test_user["username"] not in str(record.__dict__)

    @pytest.mark.parametrize("is_active", [True, False])
    def test_resending_the_unchanged_status_is_not_audited(
        self, app, client, test_user, admin_auth_headers, caplog, is_active
    ):
        self._set_stored_status(app, test_user["id"], is_active)

        with caplog.at_level("INFO"):
            resp = client.put(
                f"{USERS_URL}/{test_user['id']}", json={"is_active": is_active}, headers=admin_auth_headers
            )

        assert resp.status_code == 200, resp.get_json()
        assert _audit_actions(caplog, PRIVILEGED_EVENT) == []

    def test_refused_update_is_not_audited(self, client, test_user, admin_auth_headers, caplog):
        with caplog.at_level("INFO"):
            resp = client.put(
                f"{USERS_URL}/{test_user['id']}",
                json={"is_active": False, "email": "admin@example.com"},
                headers=admin_auth_headers,
            )

        assert resp.status_code == 409, resp.get_json()
        assert _audit_actions(caplog, PRIVILEGED_EVENT) == []

    def test_promotion_with_reactivation_audits_both_and_still_needs_the_password(
        self, app, client, test_user, admin_auth_headers, caplog
    ):
        self._set_stored_status(app, test_user["id"], False)
        url, body = f"{USERS_URL}/{test_user['id']}", {"role": "admin", "is_active": True}

        with caplog.at_level("INFO"):
            refused = client.put(url, json=body, headers=admin_auth_headers)
            assert _audit_actions(caplog, PRIVILEGED_EVENT) == []
            applied = client.put(url, json={**body, "current_password": ADMIN_PASSWORD}, headers=admin_auth_headers)

        assert refused.status_code == 400, refused.get_json()
        assert _audit_actions(caplog, MISSING_EVENT) == [(test_user["id"], "promote_to_admin")]
        assert applied.status_code == 200, applied.get_json()
        assert _audit_actions(caplog, PRIVILEGED_EVENT) == [
            (test_user["id"], "promote_to_admin"),
            (test_user["id"], "reactivate_user"),
        ]


class TestDeletionsOfPlainUsersAreAudited:
    """Deleting a non-admin is recorded like deleting an admin, without a password."""

    def test_delete_is_applied_and_audited_with_ids_only(
        self, client, test_user, admin_user, admin_auth_headers, caplog
    ):
        with caplog.at_level("INFO"):
            resp = client.delete(f"{USERS_URL}/{test_user['id']}", headers=admin_auth_headers)

        assert resp.status_code == 200, resp.get_json()
        assert _user(test_user["id"]) is None
        [record] = [r for r in caplog.records if getattr(r, "event", None) == PRIVILEGED_EVENT]
        assert (record.actor_id, record.target_id, record.action) == (admin_user["id"], test_user["id"], "delete_user")
        assert record.organization_id == str(admin_user["organization_id"])
        assert test_user["username"] not in str(record.__dict__)

    def test_failed_delete_is_not_audited(self, client, test_user, admin_auth_headers, caplog, monkeypatch):
        def _fail():
            raise IntegrityError("DELETE", {}, Exception("boom"))

        with caplog.at_level("INFO"), monkeypatch.context() as patch:
            patch.setattr(db.session, "commit", _fail)
            resp = client.delete(f"{USERS_URL}/{test_user['id']}", headers=admin_auth_headers)

        assert resp.status_code >= 400, resp.get_json()
        assert _user(test_user["id"]) is not None
        assert _audit_actions(caplog, PRIVILEGED_EVENT) == []


class TestIsActiveMustBeBoolean:
    """``bool("false")`` is ``True``: a non-boolean ``is_active`` must be refused, not coerced."""

    @pytest.mark.parametrize("value", ["false", "true", 0, 1, None])
    def test_non_boolean_is_refused(self, client, test_user, admin_auth_headers, value):
        resp = client.put(f"{USERS_URL}/{test_user['id']}", json={"is_active": value}, headers=admin_auth_headers)

        assert resp.status_code == 400, resp.get_json()
        assert _user(test_user["id"]).is_active is True


class TestCorrectPasswordsDoNotDrainTheBudget:
    """Only wrong passwords count toward the 15-minute re-auth budget (#991 review)."""

    def test_six_correct_grants_then_a_wrong_guess_is_403_not_429(self, client, test_user, admin_auth_headers):
        features = ["items:read", "draws:read", "reports:read", "customers:read", "donors:read", "analytics:read"]
        held = []
        for feature in features:
            held.append(feature)
            resp = client.put(
                f"{USERS_URL}/{test_user['id']}/permissions",
                json={"features": held, "current_password": ADMIN_PASSWORD},
                headers=admin_auth_headers,
            )
            assert resp.status_code == 200, resp.get_json()

        wrong = client.put(
            f"{USERS_URL}/{test_user['id']}/permissions",
            json={"features": [*held, "draws:write"], "current_password": "WrongPass123!"},
            headers=admin_auth_headers,
        )

        assert wrong.status_code == 403, wrong.get_json()
