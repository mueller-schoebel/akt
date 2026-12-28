"""User management API routes for admin operations using Flask-RESTX.

Every route here is scoped to the calling org-admin's OWN organization
(read from the JWT's ``organization_id`` claim, guaranteed present by
``admin_required``) — an admin from one organization must never be able
to list, view, edit, or delete another organization's users. This was a
real, previously-unscoped gap (found and fixed alongside AT-152): these
routes predate AT-150's per-org business-endpoint scoping and were never
brought in line with it, since ``User`` lives in the shared schema, not a
per-org one, so the ``get_current_org_session()`` pattern doesn't apply
here — the fix is a plain ``organization_id`` filter instead.
"""

from flask import request
from flask_jwt_extended import get_current_user, get_jwt
from flask_restx import Resource

from app.core.config.constants import USER_ROLES
from app.core.shared.common_models import error_model
from app.core.shared.exceptions import NotFoundError, ValidationError
from app.core.shared.utils.auth import admin_required
from app.core.shared.utils.sorting import validate_sort_params
from app.core.shared.utils.validation import validate_password_strength
from app.features.membership.auth.api.api_models import users_list_response
from app.features.membership.auth.api.reauth_rate_limit import (
    reauth_limit,
    require_admin_reauth,
)
from app.features.membership.auth.api.routes import auth_ns
from app.features.membership.auth.api.user_api_models import (
    user_create_model,
    user_model,
    user_update_model,
)
from app.features.membership.auth.domain.admin_lockout_guard import (
    lock_for_admin_delete,
    lock_for_admin_update,
)
from app.features.membership.auth.domain.admin_reauth import (
    ACTION_CREATE_ADMIN,
    ADMIN_ROLE,
    log_admin_privileged_action,
)
from app.features.membership.auth.domain.user_queries import UserQueries
from app.features.membership.auth.domain.user_role_guard import (
    reject_own_credentials_change,
    validate_is_active,
    validate_role,
)
from app.features.membership.auth.domain.user_service import (
    USER_SORTABLE_FIELDS,
    UserService,
)


def _current_organization_id() -> str:
    """Return the calling org-admin's organization_id from the JWT claims.

    Returns:
        The organization id string. Safe to call unconditionally in any
        route already wrapped in ``@admin_required``, which rejects any
        token lacking this claim before the route body ever runs.
    """
    return str(get_jwt()["organization_id"])


def _target_user(user_id: int, organization_id: str):
    """Load the target user from the caller's own organization or raise ``user.not_found``."""
    user = UserQueries.get_user_by_id(user_id, organization_id=organization_id)
    if not user:
        raise NotFoundError("User not found", error_code="user.not_found")
    return user


@auth_ns.route("/users")
class UsersList(Resource):
    """Handle user list requests."""

    @auth_ns.doc("get_users", security="jwt")
    @auth_ns.param("role", "Filter by role", type=str, enum=USER_ROLES)
    @auth_ns.param("is_active", "Filter by active state", type=bool)
    @auth_ns.param("sort_by", "Field to sort by", type=str, enum=list(USER_SORTABLE_FIELDS))
    @auth_ns.param("sort_order", "Sort direction", type=str, enum=["asc", "desc"])
    @auth_ns.response(200, "List of all users", users_list_response)
    @auth_ns.response(403, "Admin access required", error_model)
    @admin_required
    def get(self):
        """Get all users in the calling admin's own organization (admin only)."""
        page = request.args.get("page", type=int)
        per_page = request.args.get("per_page", type=int)
        search = request.args.get("search", type=str)
        role = request.args.get("role", type=str)
        is_active = request.args.get("is_active", type=str)
        sort_by = request.args.get("sort_by", type=str)
        sort_order = request.args.get("sort_order", type=str)

        if role is not None and role not in USER_ROLES:
            raise ValidationError(
                f"Invalid role '{role}'. Allowed: {', '.join(USER_ROLES)}",
                error_code="user.invalid_role_filter",
            )
        validate_sort_params(sort_by, sort_order, USER_SORTABLE_FIELDS)

        users, pagination_info = UserQueries.get_all_users(
            include_inactive=True,
            page=page,
            per_page=per_page,
            search=search,
            organization_id=_current_organization_id(),
            role=role,
            is_active=(is_active.lower() == "true") if is_active is not None else None,
            sort_by=sort_by,
            sort_order=sort_order,
        )

        response_data = {"users": [user.to_dict() for user in users]}
        if pagination_info:
            response_data["pagination"] = pagination_info

        return response_data, 200

    @auth_ns.doc("create_user", security="jwt")
    @auth_ns.expect(user_create_model, validate=True)
    @auth_ns.response(201, "User created successfully", user_model)
    @auth_ns.response(400, "Validation error or current password missing (admin role)", error_model)
    @auth_ns.response(403, "Admin access required or current password wrong", error_model)
    @auth_ns.response(429, "Rate limit exceeded", error_model)
    @admin_required
    @reauth_limit()
    def post(self):
        """Create a user in the caller's own organization (admin only); an admin needs re-auth (#868)."""
        data = auth_ns.payload or {}
        role = validate_role(data.get("role")) or "user"
        caller = get_current_user()
        actions = [ACTION_CREATE_ADMIN] if role == ADMIN_ROLE else []
        require_admin_reauth(caller, actions=actions, target_id=None)
        password = data.get("password", "")
        validate_password_strength(password)

        user = UserService.create_user(
            username=data.get("username", "").strip(),
            email=data.get("email", "").strip(),
            password=password,
            organization_id=_current_organization_id(),
            role=role,
        )
        log_admin_privileged_action(caller, user.id, actions)
        return {"message": "User created successfully", "user": user.to_dict()}, 201


@auth_ns.route("/users/<int:user_id>")
@auth_ns.param("user_id", "The user identifier")
class UserDetail(Resource):
    """Handle operations on a specific user (admin only)."""

    @auth_ns.doc("get_user", security="jwt")
    @auth_ns.response(200, "User details", user_model)
    @auth_ns.response(404, "User not found", error_model)
    @auth_ns.response(403, "Admin access required", error_model)
    @admin_required
    def get(self, user_id):
        """Get user details (admin only, scoped to the caller's own organization)."""
        return {"user": _target_user(user_id, _current_organization_id()).to_dict()}, 200

    @auth_ns.doc("update_user", security="jwt")
    @auth_ns.expect(user_update_model, validate=True)
    @auth_ns.response(200, "User updated successfully", user_model)
    @auth_ns.response(400, "Validation error or current password missing", error_model)
    @auth_ns.response(403, "Admin access required or current password wrong", error_model)
    @auth_ns.response(404, "User not found", error_model)
    @auth_ns.response(409, "Email address already exists", error_model)
    @auth_ns.response(429, "Rate limit exceeded", error_model)
    @admin_required
    @reauth_limit()
    def put(self, user_id):
        """Update a user of the caller's own org (admin only); admin-privilege changes need re-auth (#868, #991)."""
        organization_id = _current_organization_id()
        UserService.reject_if_demo_org(organization_id)
        data = auth_ns.payload or {}
        caller = get_current_user()
        role = validate_role(data.get("role"))
        updated_fields = {}
        if "email" in data:
            updated_fields["email"] = data["email"].strip()
            reject_own_credentials_change(caller, user_id, updated_fields["email"])
        if role is not None:
            updated_fields["role"] = role
        if "is_active" in data:
            updated_fields["is_active"] = validate_is_active(data["is_active"])

        target = _target_user(user_id, organization_id)  # #991: guards; re-auth decided on the locked row
        actions = lock_for_admin_update(caller, target, new_role=role, new_email=updated_fields.get("email"), new_is_active=updated_fields.get("is_active"))
        require_admin_reauth(caller, actions=actions, target_id=user_id)
        user = UserService.update_user(user_id, organization_id=organization_id, actor_id=caller.id, **updated_fields)
        log_admin_privileged_action(caller, user_id, actions)
        return {"message": "User updated successfully", "user": user.to_dict()}, 200

    @auth_ns.doc("delete_user", security="jwt")
    @auth_ns.response(200, "User deleted successfully")
    @auth_ns.response(400, "Validation error, last admin or current password missing (admin)", error_model)
    @auth_ns.response(403, "Admin access required or current password wrong", error_model)
    @auth_ns.response(404, "User not found", error_model)
    @auth_ns.response(429, "Rate limit exceeded", error_model)
    @admin_required
    @reauth_limit()
    def delete(self, user_id):
        """Delete a user of the caller's own org (admin only); deleting an admin needs re-auth (#991)."""
        organization_id = _current_organization_id()
        UserService.reject_if_demo_org(organization_id)
        caller = get_current_user()
        if caller.id == user_id:
            raise ValidationError("Admins cannot delete their own account", error_code="user.delete_self_forbidden")

        actions = lock_for_admin_delete(caller, _target_user(user_id, organization_id))  # #991
        require_admin_reauth(caller, actions=actions, target_id=user_id)
        UserService.delete_user(user_id, organization_id=organization_id, actor_id=caller.id)
        log_admin_privileged_action(caller, user_id, actions)
        return {"message": "User deleted successfully"}, 200
