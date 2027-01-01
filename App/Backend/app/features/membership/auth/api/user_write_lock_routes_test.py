"""Row locks of the user-management and profile routes: check and write share one transaction."""

import threading
from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import event, select
from sqlalchemy.exc import OperationalError

from app import db
from app.features.membership.auth.api import (
    profile_routes,
    user_password_routes,
    user_permission_routes,
    user_routes,
)
from app.features.membership.auth.domain.user_model import User
from app.features.membership.auth.domain.user_permission_model import UserPermission

ADMIN_PASSWORD = "AdminPass123!"
NEW_PASSWORD = "BrandNewPass123!"


def _in_other_session(app, work):
    """Run ``work`` in a second thread with its own session, as a parallel request would."""

    def _run():
        with app.app_context():
            try:
                return work()
            finally:
                db.session.rollback()

    with ThreadPoolExecutor(max_workers=1) as executor:
        return executor.submit(_run).result()


def _is_locked(app, user_id):
    """Return whether another transaction holds the user's row lock."""

    def _try_lock():
        try:
            db.session.query(User.id).filter_by(id=user_id).with_for_update(nowait=True).one()
        except OperationalError:
            return True
        return False

    return _in_other_session(app, _try_lock)


def _reset(client, target_id, headers):
    return client.post(
        f"/api/auth/users/{target_id}/reset-password",
        json={"password": NEW_PASSWORD, "current_password": ADMIN_PASSWORD},
        headers=headers,
    )


def _grant(client, target_id, headers):
    return client.put(
        f"/api/auth/users/{target_id}/permissions",
        json={"features": ["items:read"], "current_password": ADMIN_PASSWORD},
        headers=headers,
    )


ROUTES = pytest.mark.parametrize(
    ("module", "send"),
    [(user_password_routes, _reset), (user_permission_routes, _grant)],
    ids=["reset-password", "permissions"],
)


@ROUTES
def test_target_and_actor_rows_are_locked_before_the_reauth_decision(
    app, client, admin_user, test_user, admin_auth_headers, monkeypatch, module, send
):
    locked = {}
    original = module.require_admin_reauth

    def _probe(caller, **kwargs):
        locked["target"] = _is_locked(app, test_user["id"])
        locked["actor"] = _is_locked(app, admin_user["id"])
        return original(caller, **kwargs)

    monkeypatch.setattr(module, "require_admin_reauth", _probe)

    resp = send(client, test_user["id"], admin_auth_headers)

    assert resp.status_code == 200, resp.get_json()
    assert locked == {"target": True, "actor": True}


@ROUTES
def test_actor_role_is_read_again_under_the_lock(
    app, client, admin_user, test_user, admin_auth_headers, monkeypatch, module, send
):
    """A role change committed between the route's role check and the lock is respected."""
    original = module._target_user

    def _demote_actor():
        db.session.get(User, admin_user["id"]).role = "user"
        db.session.commit()

    def _target_then_demotion(*args):
        target = original(*args)
        _in_other_session(app, _demote_actor)
        return target

    monkeypatch.setattr(module, "_target_user", _target_then_demotion)

    resp = send(client, test_user["id"], admin_auth_headers)

    assert resp.status_code == 403, resp.get_json()
    assert resp.get_json()["error_code"] == "auth.admin_required"
    db.session.expire_all()
    assert not db.session.get(User, test_user["id"]).check_password(NEW_PASSWORD)
    assert UserPermission.query.filter_by(user_id=test_user["id"], feature="items:read").count() == 0


@ROUTES
def test_target_deleted_before_the_lock_is_not_found(
    app, client, test_user, admin_auth_headers, monkeypatch, module, send
):
    original = module._target_user

    def _delete_target():
        db.session.delete(db.session.get(User, test_user["id"]))
        db.session.commit()

    def _target_then_deletion(*args):
        target = original(*args)
        _in_other_session(app, _delete_target)
        return target

    monkeypatch.setattr(module, "_target_user", _target_then_deletion)

    resp = send(client, test_user["id"], admin_auth_headers)

    assert resp.status_code == 404, resp.get_json()
    assert resp.get_json()["error_code"] == "user.not_found"


USERS_URL = "/api/auth/users"
PROFILE_URL = "/api/auth/profile"
USER_PASSWORD = "TestPass123!"


def _add_user(organization_id, username, **fields):
    user = User(
        username=username,
        email=fields.pop("email", f"{username}@example.com"),
        organization_id=organization_id,
        **fields,
    )
    user.set_password("SomePass123!")
    db.session.add(user)
    db.session.commit()
    return user.id


def _set(user_id, **fields):
    user = db.session.get(User, user_id)
    for name, value in fields.items():
        setattr(user, name, value)
    db.session.commit()


def _after_target_lookup(app, monkeypatch, work):
    """Commit ``work`` in another session right after the route has loaded its target."""
    original = user_routes._target_user

    def _target_then_work(*args):
        target = original(*args)
        _in_other_session(app, work)
        return target

    monkeypatch.setattr(user_routes, "_target_user", _target_then_work)


@pytest.fixture
def second_admin(app, test_organization):
    """A second active admin in the caller's organization."""
    with app.app_context():
        return _add_user(test_organization["id"], "secondadmin", role="admin")


class TestUpdateAndDeleteReadTheLockedRows:
    """PUT and DELETE /users/<id> decide on the target and the actor as locked."""

    @pytest.mark.parametrize(
        ("method", "body"),
        [("put", {"email": "renamed@example.com"}), ("put", {"role": "admin"}), ("delete", {})],
        ids=["edit", "promote", "delete"],
    )
    def test_deleted_target_is_not_found(self, app, client, test_user, admin_auth_headers, monkeypatch, method, body):
        def _delete_target():
            db.session.delete(db.session.get(User, test_user["id"]))
            db.session.commit()

        _after_target_lookup(app, monkeypatch, _delete_target)

        resp = getattr(client, method)(
            f"{USERS_URL}/{test_user['id']}",
            json={**body, "current_password": ADMIN_PASSWORD},
            headers=admin_auth_headers,
        )

        assert resp.status_code == 404, resp.get_json()
        assert resp.get_json()["error_code"] == "user.not_found"

    @pytest.mark.parametrize(
        ("target_state", "change"),
        [
            ({"role": "user"}, {"role": "admin"}),
            ({}, {"email": "changed@example.com"}),
            ({"is_active": False}, {"is_active": True}),
            ({"is_active": False}, {"role": "user"}),
            ({"is_active": False}, None),
        ],
        ids=["promote", "admin-email", "reactivate", "demote-inactive", "delete-inactive"],
    )
    def test_protected_change_needs_an_actor_who_is_still_admin(
        self, app, client, admin_user, second_admin, admin_auth_headers, monkeypatch, target_state, change
    ):
        _in_other_session(app, lambda: _set(second_admin, **target_state))
        _after_target_lookup(app, monkeypatch, lambda: _set(admin_user["id"], role="user"))

        method = client.delete if change is None else client.put
        resp = method(
            f"{USERS_URL}/{second_admin}",
            json={**(change or {}), "current_password": ADMIN_PASSWORD},
            headers=admin_auth_headers,
        )

        assert resp.status_code == 403, resp.get_json()
        assert resp.get_json()["error_code"] == "auth.admin_required"

    def test_creating_an_admin_needs_an_actor_who_is_still_admin(
        self, app, client, admin_user, admin_auth_headers, monkeypatch
    ):
        original = user_routes.validate_role

        def _validate_then_demotion(role):
            _in_other_session(app, lambda: _set(admin_user["id"], role="user"))
            return original(role)

        monkeypatch.setattr(user_routes, "validate_role", _validate_then_demotion)

        resp = client.post(
            USERS_URL,
            json={
                "username": "freshadmin",
                "email": "fresh@example.com",
                "password": NEW_PASSWORD,
                "role": "admin",
                "current_password": ADMIN_PASSWORD,
            },
            headers=admin_auth_headers,
        )

        assert resp.status_code == 403, resp.get_json()
        assert resp.get_json()["error_code"] == "auth.admin_required"
        assert User.query.filter_by(username="freshadmin").first() is None


class TestTakenEmailAtCommit:
    """The unique constraint on the email answers like the pre-check: 409 ``user.email_exists``."""

    @pytest.fixture
    def email_taken_at_flush(self, app, test_organization):
        """Another session commits ``taken@example.com`` just before the request writes."""
        done = []

        def _take_email(*_args):
            if not done:
                done.append(True)
                _in_other_session(
                    app, lambda: _add_user(test_organization["id"], "firstcomer", email="taken@example.com")
                )

        event.listen(db.session, "before_flush", _take_email)
        yield done
        event.remove(db.session, "before_flush", _take_email)

    def test_create(self, client, admin_auth_headers, email_taken_at_flush):
        resp = client.post(
            USERS_URL,
            json={"username": "latecomer", "email": "taken@example.com", "password": NEW_PASSWORD},
            headers=admin_auth_headers,
        )

        assert email_taken_at_flush
        assert (resp.status_code, resp.get_json()["error_code"]) == (409, "user.email_exists")

    def test_update(self, client, test_user, admin_auth_headers, email_taken_at_flush):
        resp = client.put(
            f"{USERS_URL}/{test_user['id']}", json={"email": "taken@example.com"}, headers=admin_auth_headers
        )

        assert email_taken_at_flush
        assert (resp.status_code, resp.get_json()["error_code"]) == (409, "user.email_exists")


class TestBoundedWait:
    """A row held by another request is answered with 409 ``user.busy`` after the configured wait."""

    REQUESTS = pytest.mark.parametrize(
        ("method", "path", "body"),
        [
            ("put", "/users/{target}", {"email": "renamed@example.com"}),
            ("put", "/users/{target}", {"role": "admin"}),
            ("delete", "/users/{target}", {}),
            ("post", "/users/{target}/reset-password", {"password": NEW_PASSWORD}),
            ("put", "/users/{target}/permissions", {"features": ["items:read"]}),
        ],
        ids=["edit", "promote", "delete", "reset-password", "permissions"],
    )

    @staticmethod
    def _send_while_locked(app, client, monkeypatch, user_id, send):
        """Send the request while a second session (own thread) holds the user's row."""
        monkeypatch.setitem(app.config, "DB_LOCK_TIMEOUT_MS", 200)
        locked, answered = threading.Event(), threading.Event()

        def _hold():
            db.session.execute(select(User.id).where(User.id == user_id).with_for_update())
            locked.set()
            return answered.wait(timeout=5)  # False: the request waited longer than its bound

        with ThreadPoolExecutor(max_workers=1) as executor:
            holder = executor.submit(_in_other_session, app, _hold)
            assert locked.wait(timeout=5)
            try:
                resp = send(client)
            finally:
                answered.set()
            assert holder.result() is True
        return resp

    @REQUESTS
    def test_user_management(self, app, client, test_user, admin_auth_headers, monkeypatch, method, path, body):
        resp = self._send_while_locked(
            app, client, monkeypatch, test_user["id"],
            lambda c: getattr(c, method)(
                "/api/auth" + path.format(target=test_user["id"]),
                json={**body, "current_password": ADMIN_PASSWORD},
                headers=admin_auth_headers,
            ),
        )

        assert (resp.status_code, resp.get_json()["error_code"]) == (409, "user.busy")

    def test_profile(self, app, client, test_user, auth_headers, monkeypatch):
        resp = self._send_while_locked(
            app, client, monkeypatch, test_user["id"],
            lambda c: c.put(
                PROFILE_URL,
                json={"email": "renamed@example.com", "current_password": USER_PASSWORD},
                headers=auth_headers,
            ),
        )

        assert (resp.status_code, resp.get_json()["error_code"]) == (409, "user.busy")

    @pytest.mark.parametrize(
        ("body", "error_code"),
        [
            ({"password": NEW_PASSWORD}, "auth.reauth_required"),
            ({"password": "weak", "current_password": ADMIN_PASSWORD}, "user.password_too_weak"),
        ],
    )
    def test_incomplete_reset_is_refused_without_waiting(
        self, app, client, test_user, admin_auth_headers, monkeypatch, body, error_code
    ):
        resp = self._send_while_locked(
            app, client, monkeypatch, test_user["id"],
            lambda c: c.post(f"{USERS_URL}/{test_user['id']}/reset-password", json=body, headers=admin_auth_headers),
        )

        assert (resp.status_code, resp.get_json()["error_code"]) == (400, error_code)

    @pytest.mark.parametrize(
        ("method", "path", "body"),
        [
            ("post", "", {"username": "newadmin", "email": "new@example.com", "password": NEW_PASSWORD, "role": "admin"}),
            ("put", "/{target}", {"role": "admin"}),
            ("put", "/{target}/permissions", {"features": ["items:read"]}),
        ],
        ids=["create-admin", "promote", "permissions"],
    )
    def test_missing_current_password_is_refused_without_waiting(
        self, app, client, admin_user, test_user, admin_auth_headers, monkeypatch, method, path, body
    ):
        resp = self._send_while_locked(
            app, client, monkeypatch, admin_user["id"],
            lambda c: getattr(c, method)(
                USERS_URL + path.format(target=test_user["id"]), json=body, headers=admin_auth_headers
            ),
        )

        assert (resp.status_code, resp.get_json()["error_code"]) == (400, "auth.reauth_required")


class TestProfileReadsTheLockedRow:
    """PUT /profile compares the current password with the locked own row."""

    def test_password_is_compared_under_the_lock(self, app, client, test_user, auth_headers, monkeypatch):
        locked = []
        original = User.check_password

        def _probe(self, password):
            locked.append(_is_locked(app, test_user["id"]))
            return original(self, password)

        monkeypatch.setattr(User, "check_password", _probe)

        resp = client.put(
            PROFILE_URL,
            json={"password": NEW_PASSWORD, "current_password": USER_PASSWORD},
            headers=auth_headers,
        )

        assert resp.status_code == 200, resp.get_json()
        assert locked == [True]

    def test_current_password_is_the_stored_one(self, app, client, test_user, auth_headers, monkeypatch):
        original = profile_routes._validate_new_email

        def _change_password():
            db.session.get(User, test_user["id"]).set_password("ChangedPass123!")
            db.session.commit()

        def _validate_then_change(email):
            original(email)
            _in_other_session(app, _change_password)

        monkeypatch.setattr(profile_routes, "_validate_new_email", _validate_then_change)

        resp = client.put(
            PROFILE_URL,
            json={"email": "renamed@example.com", "password": NEW_PASSWORD, "current_password": USER_PASSWORD},
            headers=auth_headers,
        )

        assert (resp.status_code, resp.get_json()["error_code"]) == (403, "auth.reauth_invalid")
        db.session.expire_all()
        user = db.session.get(User, test_user["id"])
        assert user.email == test_user["email"]
        assert user.check_password("ChangedPass123!")
