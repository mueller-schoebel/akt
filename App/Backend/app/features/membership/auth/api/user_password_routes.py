"""Admin password reset of another user in the caller's own organization.

Every reset needs the caller's ``current_password``; an admin's own password changes only through ``PUT /api/auth/profile``.
"""

from flask_jwt_extended import get_current_user
from flask_restx import Resource

from app.core.shared.common_models import error_model
from app.core.shared.utils.auth import admin_required
from app.core.shared.utils.validation import validate_password_strength
from app.features.membership.auth.api.reauth_rate_limit import (
    reauth_limit,
    require_admin_reauth,
    require_submitted_password,
)
from app.features.membership.auth.api.routes import auth_ns
from app.features.membership.auth.api.user_api_models import user_reset_password_model
from app.features.membership.auth.api.user_routes import (
    _current_organization_id,
    _target_user,
)
from app.features.membership.auth.domain.admin_lockout_guard import (
    lock_actor_and_target,
)
from app.features.membership.auth.domain.admin_reauth import (
    ACTION_RESET_ADMIN_PASSWORD,
    ACTION_RESET_USER_PASSWORD,
    ADMIN_ROLE,
    log_admin_privileged_action,
)
from app.features.membership.auth.domain.user_model import User
from app.features.membership.auth.domain.user_role_guard import (
    reject_own_credentials_change,
)
from app.features.membership.auth.domain.user_service import UserService


def _reset_actions(target: User) -> list[str]:
    """Return the audit action of a reset for the target's role."""
    return [ACTION_RESET_ADMIN_PASSWORD if target.role == ADMIN_ROLE else ACTION_RESET_USER_PASSWORD]


@auth_ns.route("/users/<int:user_id>/reset-password")
@auth_ns.param("user_id", "The user identifier")
class UserResetPassword(Resource):
    """Handle resetting a user's password (admin only)."""

    @auth_ns.doc("reset_user_password", security="jwt")
    @auth_ns.expect(user_reset_password_model, validate=True)
    @auth_ns.response(200, "Password reset successfully")
    @auth_ns.response(400, "Validation error or current password missing", error_model)
    @auth_ns.response(403, "Admin access required or current password wrong", error_model)
    @auth_ns.response(404, "User not found", error_model)
    @auth_ns.response(409, "User busy", error_model)
    @auth_ns.response(429, "Rate limit exceeded", error_model)
    @admin_required
    @reauth_limit()
    def post(self, user_id):
        """Reset a user's password (admin only, scoped to the caller's own organization).

        Every reset requires the caller's ``current_password``.
        """
        organization_id = _current_organization_id()
        UserService.reject_if_demo_org(organization_id)
        caller = get_current_user()
        reject_own_credentials_change(caller, user_id)

        data = auth_ns.payload or {}
        target = _target_user(user_id, organization_id)
        require_submitted_password(caller, actions=_reset_actions(target), target_id=user_id)
        password = data.get("password", "")
        validate_password_strength(password)

        lock_actor_and_target(target, caller.id)
        actions = _reset_actions(target)
        require_admin_reauth(caller, actions=actions, target_id=user_id)
        UserService.update_password(user_id, password, organization_id=organization_id)
        log_admin_privileged_action(caller, user_id, actions)
        return {"message": "Password reset successfully"}, 200
