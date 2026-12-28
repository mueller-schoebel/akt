"""UserPermissionService — admin management of per-user feature grants (AT-167).

Split out of ``user_service.py`` (mutation-side user operations) to keep
that file under this project's 200-line-per-file convention, mirroring the
existing ``user_demo_guard.py``/``user_queries.py`` split.
"""

from sqlalchemy.exc import IntegrityError

from app import db
from app.core.config.constants import (
    PERMISSION_KEYS,
    PERMISSION_LEVEL_READ,
    PERMISSION_LEVEL_WRITE,
)
from app.core.shared.exceptions import (
    DatabaseError,
    NotFoundError,
    PermissionError,
    ValidationError,
)
from app.core.shared.utils.feature_permission import permission_key
from app.features.membership.auth.domain.user_demo_guard import reject_if_demo_org
from app.features.membership.auth.domain.user_model import User
from app.features.membership.auth.domain.user_permission_model import UserPermission
from app.features.membership.auth.domain.user_queries import UserQueries


def _with_implied_reads(keys: set[str]) -> set[str]:
    """Add the read grant for every feature granted at write level."""
    suffix = f":{PERMISSION_LEVEL_WRITE}"
    implied = {
        permission_key(key.removesuffix(suffix), PERMISSION_LEVEL_READ)
        for key in keys
        if key.endswith(suffix)
    }
    return keys | implied


class UserPermissionService:
    """Service for reading and setting a user's granted feature permissions."""

    @staticmethod
    def adds_grants(user_id, features) -> bool:
        """Return whether setting ``features`` would grant anything the user lacks (#991 re-auth).

        Args:
            user_id: The user whose grants would be set.
            features: The requested full list of grant keys.

        Returns:
            ``True`` if the effective set (with implied reads) has a new grant.
        """
        current = {p.feature for p in UserPermission.query.filter_by(user_id=user_id).all()}
        known = set(features) & set(PERMISSION_KEYS)  # unknown keys fail validation, not re-auth
        return bool(_with_implied_reads(known) - current)

    @staticmethod
    def set_user_permissions(user_id, features, organization_id=None, *, actor: User):
        """Replace a user's granted features with exactly the given list.

        Idempotent "set to this list" semantics — diffs against the user's
        current grants in one transaction (missing features are revoked,
        new ones are granted) rather than requiring the caller to compute
        a delta of individual grant/revoke calls.

        Args:
            user_id: The user whose grants are being set.
            features: The full target list of grant keys
                (``"<feature>:<level>"``, AT-353). Every entry must be a
                known ``PERMISSION_KEYS`` value. A write grant always adds
                the matching read grant.
            organization_id: If given, the user must belong to this
                organization or the call is treated as not-found —
                required by the admin route so one org's admin can never
                edit another org's user's grants.
            actor: The user making the change (required, keyword-only, so no
                caller can skip the check by omission). Must be an org admin:
                user management is admin-only (owner decision 2026-10-29), and
                this re-checks it below the route's ``admin_required`` as
                defense in depth. There is no system path without an actor;
                if one is ever needed, add an explicit flag rather than
                making this optional.

        Returns:
            list[str]: The user's granted features after the update.

        Raises:
            NotFoundError: If no such user exists in the given organization.
            ValidationError: If ``features`` contains an unknown feature key.
            PermissionError: If the organization is the shared demo org,
                or ``actor`` is not an org admin.
        """
        if actor.role != "admin":
            raise PermissionError("Admin access required", error_code="auth.admin_required")
        reject_if_demo_org(organization_id)

        user = UserQueries.get_user_by_id(user_id, organization_id=organization_id)
        if not user:
            raise NotFoundError("User not found", error_code="user.not_found")

        unknown = [f for f in features if f not in PERMISSION_KEYS]
        if unknown:
            raise ValidationError(
                f"Unknown permission feature(s): {', '.join(unknown)}",
                error_code="user.invalid_permission_feature",
            )

        target = _with_implied_reads(set(features))
        current = {
            p.feature: p
            for p in UserPermission.query.filter_by(user_id=user_id).all()
        }

        for feature, row in current.items():
            if feature not in target:
                db.session.delete(row)

        for feature in target - current.keys():
            db.session.add(UserPermission(user_id=user_id, feature=feature))

        try:
            db.session.commit()
        except IntegrityError as e:
            db.session.rollback()
            raise DatabaseError(
                f"Failed to set permissions for user {user_id}: {str(e)}",
                error_code="user.set_permissions_failed",
            ) from e

        return sorted(target)
