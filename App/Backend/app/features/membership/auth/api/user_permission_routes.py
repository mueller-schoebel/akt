"""Admin route for managing a user's granted feature permissions (AT-167).

Split out of ``user_routes.py`` to keep that file under this project's
200-line-per-file convention.
"""

from flask_jwt_extended import get_current_user
from flask_restx import Resource

from app.core.shared.common_models import error_model
from app.core.shared.utils.auth import admin_required
from app.features.membership.auth.api.reauth_rate_limit import (
    reauth_limit,
    require_admin_reauth,
    require_submitted_password,
)
from app.features.membership.auth.api.routes import auth_ns
from app.features.membership.auth.api.user_api_models import (
    user_permissions_response,
    user_permissions_update_model,
)
from app.features.membership.auth.api.user_routes import (
    _current_organization_id,
    _target_user,
)
from app.features.membership.auth.domain.admin_lockout_guard import (
    lock_actor_and_target,
)
from app.features.membership.auth.domain.admin_reauth import (
    ACTION_GRANT_PERMISSIONS,
    log_admin_privileged_action,
)
from app.features.membership.auth.domain.user_permission_service import (
    UserPermissionService,
)


def _grant_actions(user_id: int, features: list[str]) -> list[str]:
    """Return the re-auth-protected action if ``features`` grants anything new."""
    return [ACTION_GRANT_PERMISSIONS] if UserPermissionService.adds_grants(user_id, features) else []


@auth_ns.route("/users/<int:user_id>/permissions")
@auth_ns.param("user_id", "The user identifier")
class UserPermissions(Resource):
    """Handle setting a user's granted feature permissions (admin only)."""

    @auth_ns.doc("set_user_permissions", security="jwt")
    @auth_ns.expect(user_permissions_update_model, validate=True)
    @auth_ns.response(200, "Permissions updated successfully", user_permissions_response)
    @auth_ns.response(400, "Validation error or current password missing (new grant)", error_model)
    @auth_ns.response(403, "Admin access required or current password wrong", error_model)
    @auth_ns.response(404, "User not found", error_model)
    @auth_ns.response(409, "User busy", error_model)
    @auth_ns.response(429, "Rate limit exceeded", error_model)
    @admin_required
    @reauth_limit()
    def put(self, user_id):
        """Set a user's granted feature permissions (admin only, org-scoped); a new grant needs re-auth (#991)."""
        data = auth_ns.payload or {}
        features = data.get("features", [])
        organization_id = _current_organization_id()
        caller = get_current_user()

        target = _target_user(user_id, organization_id)  # 404 for other orgs before any password check
        require_submitted_password(caller, actions=_grant_actions(user_id, features), target_id=user_id)
        lock_actor_and_target(target, caller.id)
        actions = _grant_actions(user_id, features)
        require_admin_reauth(caller, actions=actions, target_id=user_id)
        permissions = UserPermissionService.set_user_permissions(
            user_id,
            features,
            organization_id=organization_id,
            actor=caller,
        )
        log_admin_privileged_action(caller, user_id, actions)
        return {
            "message": "Permissions updated successfully",
            "permissions": permissions,
        }, 200
