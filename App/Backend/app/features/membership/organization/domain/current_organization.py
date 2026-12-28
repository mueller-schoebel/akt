"""Resolves the organization of the currently authenticated staff user."""

from typing import cast

from flask_jwt_extended import get_jwt

from app.core.shared.exceptions import NotFoundError, PermissionError
from app.features.membership.organization.domain.organization_model import Organization


def get_current_organization() -> Organization:
    """Return the organization named by the current JWT's `organization_id` claim.

    Must be called inside a request authenticated with an org-scoped staff
    token (e.g. behind `feature_permission_required`).

    Returns:
        The current `Organization`.

    Raises:
        NotFoundError: If the organization no longer exists
            (`error_code="organization.not_found"`).
    """
    organization = Organization.query.filter_by(id=get_jwt()["organization_id"]).first()
    if organization is None:
        raise NotFoundError("Organization not found", error_code="organization.not_found")
    return cast(Organization, organization)


def require_pwa_enabled() -> Organization:
    """Return the current organization, refusing one whose PWA is switched off.

    Guards every admin endpoint that creates or exports PWA claim material
    (ticket QR codes, print-shop exports, bulk ticket generation): a QR code
    for a disabled portal would lead customers to a dead end (AT-235). Only
    those actions are blocked; reading existing tickets stays possible.

    Returns:
        The current `Organization`, whose `pwa_enabled` flag is True.

    Raises:
        NotFoundError: If the organization no longer exists
            (`error_code="organization.not_found"`).
        PermissionError: If `pwa_enabled` is False
            (`error_code="organization.pwa_disabled"`).
    """
    organization = get_current_organization()
    if not organization.pwa_enabled:
        raise PermissionError(
            "PWA is disabled for this organization",
            error_code="organization.pwa_disabled",
        )
    return organization
