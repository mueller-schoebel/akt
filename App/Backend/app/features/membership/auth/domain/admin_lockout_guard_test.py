"""Last-admin and self-lockout guards (#991, audit F-2), including the concurrent path."""

import threading
from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import select
from sqlalchemy.exc import NoResultFound

from app import db
from app.core.shared.exceptions import (
    LockTimeoutError,
    PermissionError,
    ValidationError,
)
from app.features.membership.auth.domain import admin_lockout_guard, user_row_locks
from app.features.membership.auth.domain.admin_lockout_guard import (
    lock_target_for_change,
    reject_self_lockout,
    removes_active_admin,
)
from app.features.membership.auth.domain.admin_reauth import (
    ACTION_CHANGE_ADMIN_EMAIL,
    update_reauth_actions,
)
from app.features.membership.auth.domain.user_model import User
from app.features.membership.auth.domain.user_service import UserService


def _add_user(organization_id, username, role="admin", is_active=True):
    user = User(
        username=username,
        email=f"{username}@example.com",
        role=role,
        is_active=is_active,
        organization_id=organization_id,
    )
    user.set_password("SomePass123!")
    db.session.add(user)
    db.session.commit()
    return user.id


def _active_admin_ids(organization_id):
    db.session.expire_all()
    return {
        u.id
        for u in User.query.filter_by(organization_id=organization_id, role="admin", is_active=True).all()
    }


@pytest.fixture
def two_admins(app, test_organization):
    """Two active admins (and nothing else) in the test organization."""
    with app.app_context():
        return (
            _add_user(test_organization["id"], "admin_one"),
            _add_user(test_organization["id"], "admin_two"),
        )


class TestRemovesActiveAdmin:
    """Only a real loss of admin access counts as a removal."""

    @pytest.mark.parametrize(
        ("role", "is_active", "new_role", "new_is_active", "expected"),
        [
            ("admin", True, "user", None, True),
            ("admin", True, None, False, True),
            ("admin", True, "admin", True, False),
            ("admin", True, None, None, False),
            ("admin", False, "user", None, False),
            ("user", True, "user", False, False),
        ],
    )
    def test_cases(self, role, is_active, new_role, new_is_active, expected):
        user = User(username="x", email="x@example.com", role=role, is_active=is_active)

        assert removes_active_admin(user, new_role=new_role, new_is_active=new_is_active) is expected


class TestRejectSelfLockout:
    """An admin may not demote or deactivate their own account."""

    def _admin(self, user_id=1):
        user = User(username="me", email="me@example.com", role="admin", is_active=True)
        user.id = user_id
        return user

    @pytest.mark.parametrize(("new_role", "new_is_active"), [("user", None), (None, False), ("user", False)])
    def test_own_demotion_or_deactivation_is_refused(self, new_role, new_is_active):
        me = self._admin()

        with pytest.raises(ValidationError) as exc:
            reject_self_lockout(me, me, new_role=new_role, new_is_active=new_is_active)

        assert exc.value.error_code == "user.self_lockout"

    def test_unchanged_role_and_active_flag_pass(self):
        me = self._admin()

        reject_self_lockout(me, me, new_role="admin", new_is_active=True)

    def test_other_target_is_not_a_self_lockout(self):
        reject_self_lockout(self._admin(1), self._admin(2), new_role="user", new_is_active=False)


class TestLastAdmin:
    """The last active admin of an organization can never be removed."""

    @pytest.mark.parametrize("change", [{"role": "user"}, {"is_active": False}])
    def test_update_of_the_last_admin_is_refused(self, app, test_organization, change):
        with app.app_context():
            only = _add_user(test_organization["id"], "only_admin")

            with pytest.raises(ValidationError) as exc:
                UserService.update_user(only, organization_id=test_organization["id"], **change)

            assert exc.value.error_code == "user.last_admin"
            db.session.rollback()
            assert _active_admin_ids(test_organization["id"]) == {only}

    def test_delete_of_the_last_admin_is_refused_even_without_org_scope(self, app, test_organization):
        """The CLI deletes without an organization scope; it must not orphan an org either."""
        with app.app_context():
            only = _add_user(test_organization["id"], "only_admin")

            with pytest.raises(ValidationError) as exc:
                UserService.delete_user(only)

            assert exc.value.error_code == "user.last_admin"
            db.session.rollback()
            assert _active_admin_ids(test_organization["id"]) == {only}

    def test_deactivating_the_last_admin_is_refused_without_org_scope(self, app, test_organization):
        with app.app_context():
            only = _add_user(test_organization["id"], "only_admin")

            with pytest.raises(ValidationError) as exc:
                UserService.update_user(only, is_active=False)

            assert exc.value.error_code == "user.last_admin"

    def test_inactive_admins_do_not_count(self, app, test_organization):
        with app.app_context():
            only = _add_user(test_organization["id"], "only_admin")
            _add_user(test_organization["id"], "dormant_admin", is_active=False)

            with pytest.raises(ValidationError):
                UserService.update_user(only, organization_id=test_organization["id"], role="user")

    def test_removing_one_of_two_admins_is_allowed(self, app, test_organization, two_admins):
        first, second = two_admins
        with app.app_context():
            UserService.update_user(first, organization_id=test_organization["id"], actor_id=second, role="user")

            assert _active_admin_ids(test_organization["id"]) == {second}

    def test_changes_to_plain_users_are_not_guarded(self, app, test_organization):
        with app.app_context():
            only = _add_user(test_organization["id"], "only_admin")
            plain = _add_user(test_organization["id"], "plain", role="user")

            UserService.update_user(plain, organization_id=test_organization["id"], actor_id=only, is_active=False)
            UserService.delete_user(plain, organization_id=test_organization["id"], actor_id=only)

    def test_actor_who_lost_admin_access_is_refused(self, app, test_organization, two_admins):
        first, second = two_admins
        with app.app_context():
            third = _add_user(test_organization["id"], "admin_three")
            UserService.update_user(second, organization_id=test_organization["id"], actor_id=first, role="user")

            with pytest.raises(PermissionError) as exc:
                UserService.update_user(third, organization_id=test_organization["id"], actor_id=second, role="user")

            assert exc.value.error_code == "auth.admin_required"


class TestConcurrentRemoval:
    """Check and write are atomic: two admins removing each other leave one admin."""

    def test_second_removal_waits_for_the_admin_lock(self, app, test_organization, two_admins, monkeypatch):
        """While one removal is uncommitted, a second one blocks on the locked admin rows."""
        monkeypatch.setitem(app.config, "DB_LOCK_TIMEOUT_MS", 300)
        first, second = two_admins
        org_id = test_organization["id"]

        def _competing_removal():
            with app.app_context():
                try:
                    UserService.update_user(second, organization_id=org_id, actor_id=first, role="user")
                except LockTimeoutError:
                    return "lock_timeout"
                finally:
                    db.session.rollback()
                return "applied"

        with app.app_context():
            UserService.update_user(first, organization_id=org_id, actor_id=second, role="user", commit=False)
            with ThreadPoolExecutor(max_workers=1) as executor:
                assert executor.submit(_competing_removal).result() == "lock_timeout"
            db.session.commit()

        def _removal_after_commit():
            with app.app_context():
                try:
                    UserService.update_user(second, organization_id=org_id, role="user")
                except ValidationError as err:
                    return err.error_code
                finally:
                    db.session.rollback()
                return "applied"

        with ThreadPoolExecutor(max_workers=1) as executor:
            assert executor.submit(_removal_after_commit).result() == "user.last_admin"
        with app.app_context():
            assert _active_admin_ids(org_id) == {second}

    def test_mutual_demotion_at_the_same_time_leaves_one_admin(self, app, test_organization, two_admins):
        first, second = two_admins
        org_id = test_organization["id"]
        barrier = threading.Barrier(2)

        def _demote(target, actor):
            barrier.wait()
            with app.app_context():
                try:
                    UserService.update_user(target, organization_id=org_id, actor_id=actor, role="user")
                except (PermissionError, ValidationError) as err:
                    db.session.rollback()
                    return err.error_code
                return "applied"

        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(_demote, (first, second), (second, first)))

        assert results.count("applied") == 1, results
        assert {"auth.admin_required", "user.last_admin"} & set(results), results
        with app.app_context():
            assert len(_active_admin_ids(org_id)) == 1


class TestFreshTargetAfterLock:
    """The re-auth decision is made on the target as locked, not on an older snapshot (#991 review)."""

    def test_promotion_committed_after_the_snapshot_is_seen_after_the_lock(self, app, test_organization):
        org_id = test_organization["id"]
        with app.app_context():
            target_id = _add_user(org_id, "soon_admin", role="user")

        with app.app_context():
            target = db.session.get(User, target_id)  # stale snapshot: role user

            def _promote():
                with app.app_context():
                    db.session.get(User, target_id).role = "admin"
                    db.session.commit()

            with ThreadPoolExecutor(max_workers=1) as executor:
                executor.submit(_promote).result()
            assert update_reauth_actions(target, None, "new@example.com") == []

            lock_target_for_change(target, new_role=None)

            assert target.role == "admin"
            assert update_reauth_actions(target, None, "new@example.com") == [ACTION_CHANGE_ADMIN_EMAIL]
            db.session.rollback()

    def test_non_admin_target_takes_only_its_own_row_lock(self, app, test_organization, two_admins, monkeypatch):
        """Cheap path: changing a plain user does not block on the admin rows."""
        monkeypatch.setitem(app.config, "DB_LOCK_TIMEOUT_MS", 300)
        first, second = two_admins
        org_id = test_organization["id"]
        with app.app_context():
            plain = _add_user(org_id, "plain", role="user")

        def _deactivate_plain():
            with app.app_context():
                try:
                    UserService.update_user(plain, organization_id=org_id, actor_id=second, is_active=False)
                except LockTimeoutError:
                    return "lock_timeout"
                finally:
                    db.session.rollback()
                return "applied"

        with app.app_context():
            UserService.update_user(first, organization_id=org_id, actor_id=second, role="user", commit=False)
            with ThreadPoolExecutor(max_workers=1) as executor:
                assert executor.submit(_deactivate_plain).result() == "applied"
            db.session.rollback()


class TestLockOrderAndMode:
    """Admin rows are locked before a single target row, in a mode that fits the change."""

    @staticmethod
    def _row_is_free(app, user_id):
        def _try():
            with app.app_context():
                try:
                    db.session.execute(
                        select(User.id).where(User.id == user_id).with_for_update(skip_locked=True)
                    ).scalar_one()
                except NoResultFound:
                    return False
                finally:
                    db.session.rollback()
                return True

        with ThreadPoolExecutor(max_workers=1) as executor:
            return executor.submit(_try).result()

    def test_target_is_free_while_the_admin_rows_are_awaited(self, app, test_organization, two_admins, monkeypatch):
        """Also when the locked target turns out to be an admin the snapshot did not show."""
        first, second = two_admins
        org_id = test_organization["id"]
        with app.app_context():
            target_id = _add_user(org_id, "soon_admin", role="user")
        free = []
        original = user_row_locks.lock_active_admins

        def _probe(*args, **kwargs):
            free.append(self._row_is_free(app, target_id))
            return original(*args, **kwargs)

        monkeypatch.setattr(admin_lockout_guard, "lock_active_admins", _probe)

        with app.app_context():
            target = db.session.get(User, target_id)

            def _promote():
                with app.app_context():
                    db.session.get(User, target_id).role = "admin"
                    db.session.commit()

            with ThreadPoolExecutor(max_workers=1) as executor:
                executor.submit(_promote).result()

            lock_target_for_change(target, new_role="user", actor_id=first)

            assert free == [True]
            assert target.role == "admin"
            assert not self._row_is_free(app, target_id)
            db.session.rollback()

    def test_own_email_change_of_an_admin_takes_only_the_own_row(self, app, two_admins):
        first, second = two_admins
        with app.app_context():
            UserService.update_user(first, commit=False, email="renamed@example.com")

            assert self._row_is_free(app, second)
            db.session.rollback()

    @pytest.mark.parametrize(
        ("change", "allows_references"),
        [
            ({"new_is_active": False}, True),
            ({"new_email": "plain@example.com"}, True),
            ({"new_email": "renamed@example.com"}, False),
            ({"deleting": True}, False),
        ],
    )
    def test_only_key_changes_block_referencing_rows(self, app, test_organization, two_admins, change, allows_references):
        first, _second = two_admins
        with app.app_context():
            plain = _add_user(test_organization["id"], "plain", role="user")

            def _reference():
                with app.app_context():
                    try:
                        return db.session.execute(
                            select(User.id)
                            .where(User.id == plain)
                            .with_for_update(read=True, key_share=True, skip_locked=True)
                        ).first() is not None
                    finally:
                        db.session.rollback()

            lock_target_for_change(db.session.get(User, plain), actor_id=first, **change)
            with ThreadPoolExecutor(max_workers=1) as executor:
                assert executor.submit(_reference).result() is allows_references
            db.session.rollback()
