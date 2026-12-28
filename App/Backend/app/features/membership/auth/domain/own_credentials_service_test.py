"""Tests for the self-service own-credentials change (#867)."""

import pytest
from sqlalchemy.exc import IntegrityError

from app import db
from app.core.shared.exceptions import (
    AlreadyExistsError,
    DatabaseError,
    NotFoundError,
    PermissionError,
)
from app.features.membership.auth.domain import own_credentials_service
from app.features.membership.auth.domain.own_credentials_service import (
    update_own_credentials,
)
from app.features.membership.auth.domain.user_model import User
from app.features.membership.auth.domain.user_service import UserService

USER_PASSWORD = "TestPass123!"


def _user(user_id):
    db.session.expire_all()
    return db.session.get(User, user_id)


class TestUpdateOwnCredentials:
    def test_unknown_user_is_not_found(self, app):
        with pytest.raises(NotFoundError) as exc:
            update_own_credentials(987654, current_password=USER_PASSWORD, email="x@example.com")

        assert exc.value.error_code == "user.not_found"

    def test_email_only_keeps_password_and_sessions(self, app, test_user):
        version_before = _user(test_user["id"]).token_version

        update_own_credentials(test_user["id"], current_password=USER_PASSWORD, email="only-email@example.com")

        user = _user(test_user["id"])
        assert user.email == "only-email@example.com"
        assert user.check_password(USER_PASSWORD)
        assert user.token_version == version_before

    def test_password_only_keeps_email_and_revokes_tokens(self, app, test_user):
        version_before = _user(test_user["id"]).token_version

        update_own_credentials(test_user["id"], current_password=USER_PASSWORD, password="NewSecurePass123!")

        user = _user(test_user["id"])
        assert user.email == test_user["email"]
        assert user.check_password("NewSecurePass123!")
        assert user.token_version > version_before

    def test_wrong_current_password_changes_nothing(self, app, test_user):
        with pytest.raises(PermissionError) as exc:
            update_own_credentials(test_user["id"], current_password="WrongPass123!", email="new@example.com")

        assert exc.value.error_code == "auth.reauth_invalid"
        assert _user(test_user["id"]).email == test_user["email"]


class TestConcurrentEmailConflict:
    """An email taken between the pre-check and the commit hits ``uq_user_org_email``."""

    def test_unique_email_violation_at_commit_is_email_exists(self, app, test_user, monkeypatch):
        UserService.create_user(
            username="otheruser",
            email="taken@example.com",
            password="OtherPass123!",
            organization_id=test_user["organization_id"],
        )

        def update_without_precheck(user_id, commit=True, **kwargs):
            # Simulates the race: the other user took the email after the pre-check passed.
            user = db.session.get(User, user_id)
            user.email = kwargs["email"]
            return user

        monkeypatch.setattr(UserService, "update_user", staticmethod(update_without_precheck))

        with pytest.raises(AlreadyExistsError) as exc:
            update_own_credentials(test_user["id"], current_password=USER_PASSWORD, email="taken@example.com", password="NewSecurePass123!")

        assert exc.value.error_code == "user.email_exists"
        user = _user(test_user["id"])
        assert user.email == test_user["email"]
        assert user.check_password(USER_PASSWORD)

    def test_other_integrity_errors_stay_update_failed(self, app, test_user, monkeypatch):
        class _Diag:
            constraint_name = "some_other_constraint"

        class _DriverError(Exception):
            diag = _Diag()

        def failing_commit():
            raise IntegrityError("UPDATE user", {}, _DriverError("violation"))

        monkeypatch.setattr(own_credentials_service.db.session, "commit", failing_commit)

        with pytest.raises(DatabaseError) as exc:
            update_own_credentials(test_user["id"], current_password=USER_PASSWORD, email="new@example.com")

        assert exc.value.error_code == "user.update_failed"
