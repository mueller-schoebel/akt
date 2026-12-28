"""Demo-org guard for admin-invoked user-management mutations.

Split out of ``user_service.py`` to keep that file under this project's
200-line-per-file convention; exposed on ``UserService`` via an alias so
call sites keep using ``UserService.reject_if_demo_org(...)``.
"""

from app import db
from app.core.shared.exceptions import PermissionError
from app.features.membership.organization.domain.organization_model import (
    Organization,
)


def reject_if_demo_org(organization_id) -> None:
    """Raise if organization_id belongs to the singleton demo org.

    Called by admin-invoked user-mutation entry points (create user, and —
    from ``user_routes.py`` — update/delete/reset-password too). The demo org
    is a shared, no-login sandbox (AT-152); allowing its own (also anonymously
    reachable) admin to create/edit/delete OTHER users there would let any
    visitor lock out or spam the one seeded account everyone shares.
    Deliberately NOT embedded inside ``update_user``/``update_password``/
    ``delete_user`` themselves; ``PUT /api/auth/profile`` calls this guard
    explicitly too (#954), because the demo admin is shared by every visitor
    and a self-service password change would sign them all out. Checked fresh
    against the database each call, never trusted from a JWT claim, since this
    gates a real mutation.

    Args:
        organization_id: The organization to check.

    Raises:
        PermissionError: If the organization is the demo org.
    """
    organization = db.session.get(Organization, organization_id)
    if organization is not None and organization.is_demo:
        raise PermissionError("User management is disabled for the shared demo organization", error_code="user.demo_org_restricted")
