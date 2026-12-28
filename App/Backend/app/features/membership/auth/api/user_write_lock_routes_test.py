"""Row locks of the reset-password and permissions routes: check and write share one transaction."""

from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy.exc import OperationalError

from app import db
from app.features.membership.auth.api import (
    user_password_routes,
    user_permission_routes,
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
