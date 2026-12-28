"""User service - Business logic for user management.

See ``user_queries.py`` for read-only lookups, split out to stay under
this project's 200-line-per-file convention.
"""

from datetime import UTC, datetime

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from app import db
from app.core.shared.exceptions import (
    AlreadyExistsError,
    DatabaseError,
    NotFoundError,
)
from app.core.shared.utils.user_validation import validate_username
from app.features.membership.auth.domain.admin_lockout_guard import (
    lock_target_for_change,
)
from app.features.membership.auth.domain.token_version import revoke_principal_tokens
from app.features.membership.auth.domain.user_demo_guard import reject_if_demo_org
from app.features.membership.auth.domain.user_integrity_errors import user_write_error
from app.features.membership.auth.domain.user_model import User
from app.features.membership.auth.domain.user_queries import (
    USER_SORTABLE_FIELDS,
    UserQueries,
)

__all__ = ["USER_SORTABLE_FIELDS", "UserService"]


class UserService:
    """Service class for user-related operations."""

    # Demo-org guard lives in user_demo_guard.py (keeps this file under the
    # 200-line limit); exposed here so callers keep using
    # ``UserService.reject_if_demo_org(...)``.
    reject_if_demo_org = staticmethod(reject_if_demo_org)

    @staticmethod
    def create_user(username, email, password, organization_id, role="user"):
        """Create a new user within an organization."""
        UserService.reject_if_demo_org(organization_id)

        username = validate_username(username or "")  # same rules + NFKC/lowercase on every path (F-13)
        validated_email = User.validate_email_format(email)

        # Case-insensitive, so a legacy mixed-case row also blocks its lowercase twin.
        if User.query.filter(
            func.lower(User.username) == username, User.organization_id == organization_id
        ).first():
            raise AlreadyExistsError(f"Username '{username}' already exists", error_code="user.username_exists")

        if User.query.filter_by(
            email=validated_email, organization_id=organization_id
        ).first():
            raise AlreadyExistsError(f"Email '{validated_email}' already exists", error_code="user.email_exists")

        user = User(
            username=username,
            email=validated_email,
            role=role,
            organization_id=organization_id,
        )
        user.set_password(password)

        try:
            db.session.add(user)
            db.session.commit()
        except IntegrityError as e:
            db.session.rollback()
            raise user_write_error(e, message="Failed to create user", error_code="user.create_failed") from e
        else:
            return user

    @staticmethod
    def update_user(user_id, organization_id=None, commit=True, actor_id=None, **kwargs):
        """Update user information.

        Args:
            user_id: The user to update.
            organization_id: If given, the update is rejected as not-found
                unless the user belongs to this organization — required by
                the admin user-management routes so one org's admin can
                never edit another org's user. Omitted by self-service
                profile editing (a user may always update their own
                record).
            commit: ``False`` leaves the commit to the caller, so several
                changes can share one transaction (see
                ``own_credentials_service``).
            actor_id: The acting admin, re-checked under the admin lock (#991).
            **kwargs: Fields to update (email, is_active, role).
        """
        user = UserQueries.get_user_by_id(user_id, organization_id=organization_id)
        if not user:
            raise NotFoundError("User not found", error_code="user.not_found")
        # #991: never the last admin; locks before any write
        lock_target_for_change(user, new_role=kwargs.get("role"), new_email=kwargs.get("email"), new_is_active=kwargs.get("is_active"), actor_id=actor_id)

        allowed_fields = ["email", "is_active", "role"]
        for field, value in kwargs.items():
            if field in allowed_fields:
                if field == "email":
                    value = User.validate_email_format(value)
                    existing = User.query.filter(
                        User.email == value,
                        User.id != user_id,
                        User.organization_id == user.organization_id,
                    ).first()
                    if existing:
                        raise AlreadyExistsError(
                            "Failed to update user: Email address already exists",
                            error_code="user.email_exists",
                        )
                deactivated = field == "is_active" and user.is_active and not value
                if deactivated or (field == "role" and user.role != value):
                    revoke_principal_tokens(user)  # AT-348: deactivation/role change ends live sessions
                setattr(user, field, value)

        if not commit:
            return user
        try:
            db.session.commit()
        except IntegrityError as e:
            db.session.rollback()
            raise user_write_error(e, message="Failed to update user", error_code="user.update_failed") from e
        else:
            return user

    @staticmethod
    def update_password(user_id, new_password, organization_id=None, commit=True):
        """Update user password.

        Args:
            user_id: The user whose password to update.
            new_password: The new plaintext password.
            organization_id: If given, rejects as not-found unless the
                user belongs to this organization — required by the admin
                reset-password route, omitted for self-service.
            commit: ``False`` leaves the commit to the caller (see
                ``own_credentials_service``).
        """
        user = UserQueries.get_user_by_id(user_id, organization_id=organization_id)
        if not user:
            raise NotFoundError(f"User with id {user_id} not found", error_code="user.not_found")

        user.set_password(new_password)
        if commit:
            db.session.commit()
        return user

    @staticmethod
    def update_last_login(user_id):
        """Update user's last login timestamp."""
        user = db.session.get(User, user_id)
        if user:
            user.last_login = datetime.now(UTC)
            db.session.commit()
        return user

    @staticmethod
    def _set_user_active(user_id, is_active: bool):
        """Set a user's active flag. Shared by activate_user/deactivate_user."""
        user = db.session.get(User, user_id)
        if not user:
            raise NotFoundError(f"User with id {user_id} not found", error_code="user.not_found")
        lock_target_for_change(user, new_is_active=is_active)  # #991
        if user.is_active and not is_active:
            revoke_principal_tokens(user)  # AT-348: deactivation ends live sessions
        user.is_active = is_active
        db.session.commit()
        return user

    @staticmethod
    def deactivate_user(user_id):
        """Deactivate a user account."""
        return UserService._set_user_active(user_id, False)

    @staticmethod
    def activate_user(user_id):
        """Activate a user account."""
        return UserService._set_user_active(user_id, True)

    @staticmethod
    def delete_user(user_id, organization_id=None, actor_id=None):
        """Delete a user (hard delete).

        Args:
            user_id: The user to delete.
            organization_id: If given, rejects as not-found unless the
                user belongs to this organization — required by the admin
                delete-user route. Omitted by trusted CLI tooling, which
                legitimately operates across every org.
            actor_id: The acting admin, re-checked under the admin lock (#991).
        """
        user = UserQueries.get_user_by_id(user_id, organization_id=organization_id)
        if not user:
            raise NotFoundError("User not found", error_code="user.not_found")
        lock_target_for_change(user, deleting=True, actor_id=actor_id)  # #991: never the last admin

        try:
            db.session.delete(user)
            db.session.commit()
        except IntegrityError as e:
            db.session.rollback()
            raise DatabaseError(f"Failed to delete user: {str(e)}", error_code="user.delete_failed") from e
        else:
            return True
