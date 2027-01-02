"""Per-request org-session resolution: a before_request/teardown_request hook.

Reads the JWT's ``organization_id`` claim (present for User tokens, absent
for SuperAdmin tokens and unauthenticated requests) and makes an org-scoped
SQLAlchemy Session available via ``g.org_session`` for the duration of the
request. Business services call :func:`get_current_org_session` rather than
touching ``g`` directly, so a missing org context (e.g. a SuperAdmin token
hitting a business endpoint) fails with a clear, catchable error instead of
an ``AttributeError`` deep inside a service method.
"""

import uuid
from typing import cast

from flask import g, request
from sqlalchemy.orm import Session

from app.core.shared.db.org_engine import get_org_session
from app.core.shared.exceptions import NotFoundError, PermissionError


def register_org_context_hooks(app) -> None:
    """Register the before_request/teardown_request hooks on the Flask app.

    Args:
        app: The Flask application instance.
    """

    @app.before_request
    def _load_org_session():
        from flask_jwt_extended import get_jwt, verify_jwt_in_request

        g.org_session = None

        # CORS preflight requests are exempt from JWT verification inside
        # flask_jwt_extended itself (request.method in config.exempt_methods
        # short-circuits verify_jwt_in_request before it sets up any of the
        # g._jwt_extended_* attributes get_jwt() reads) — so calling
        # get_jwt() after it, unconditionally, raises a bare RuntimeError
        # for every OPTIONS preflight and returns a 500, which browsers
        # treat as a failed preflight and block the real request entirely.
        # Discovered via real-browser manual verification (AT-151); no
        # existing test sends an actual OPTIONS request, so this was never
        # caught by the suite despite affecting every cross-origin
        # POST/PUT/DELETE since AT-150 Plan B introduced this hook.
        if request.method == "OPTIONS":
            return

        try:
            verify_jwt_in_request(optional=True)
        except Exception:  # noqa: BLE001
            return

        claims = get_jwt()
        organization_id = claims.get("organization_id") if claims else None
        if organization_id:
            g.org_session = get_org_session(uuid.UUID(organization_id))

    @app.teardown_request
    def _close_org_session(exception=None):
        org_session = g.pop("org_session", None)
        if org_session is not None:
            org_session.close()

    # AT-152 hardening: deny-by-default action allowlist for demo visitors. Registered
    # after the org-context hook above, so it runs for every request once the JWT is known.
    from app.core.shared.utils.demo_access import register_demo_access_hooks

    register_demo_access_hooks(app)


def get_current_org_session() -> Session:
    """Get the current request's org-scoped session.

    Returns:
        Session: The org-scoped SQLAlchemy session for the current request.

    Raises:
        PermissionError: If the current request has no organization context
            (no JWT, a SuperAdmin JWT, or the hook hasn't run — e.g. outside
            a real request).
    """
    org_session = g.get("org_session")
    if org_session is None:
        raise PermissionError("This action requires an organization context", error_code="auth.organization_required")
    return cast(Session, org_session)


def resolve_org_ignoring_pwa_switch(org_slug: str):
    """Resolve an active organization by its public slug, whether or not its PWA is on.

    Only for what a customer may do even while the organization's PWA is
    switched off: deleting their own data. Everything else that a customer
    reaches by slug uses :func:`resolve_public_org`.

    This performs its own slug lookup rather than reusing
    ``AuthService._authenticate``'s: that method deliberately returns the
    same generic "invalid credentials" error for both a wrong password and
    an unknown org slug, to avoid leaking which org slugs exist via the
    login form. A public, read-only endpoint has no such concern (the slug
    is already public — it's the URL customers use to reach the calendar),
    so this raises a distinct, informative ``organization.not_found``.

    Args:
        org_slug: The organization's public slug.

    Returns:
        Organization: The matching active organization.

    Raises:
        NotFoundError: If no active organization matches `org_slug`
            (`organization.not_found`).
    """
    from app.features.membership.organization.domain.organization_model import (
        Organization,
    )

    organization = Organization.query.filter_by(
        slug=org_slug, deleted_at=None
    ).first()
    if organization is None:
        raise NotFoundError(
            "No organization found for this slug",
            error_code="organization.not_found",
        )
    return organization


def resolve_public_org(org_slug: str):
    """Resolve an active organization with its PWA switched on by its public slug, without a JWT.

    Callers that only need the org's data use :func:`get_public_org_session`;
    callers that need the org row itself (e.g. its display ``name``) use
    this directly.

    Args:
        org_slug: The organization's public slug.

    Returns:
        Organization: The matching active organization.

    Raises:
        NotFoundError: If no active organization matches `org_slug`.
        PermissionError: If the organization's `pwa_enabled` flag is False
            (`organization.pwa_disabled`).
    """
    organization = resolve_org_ignoring_pwa_switch(org_slug)
    if not organization.pwa_enabled:
        raise PermissionError(
            "PWA is disabled for this organization",
            error_code="organization.pwa_disabled",
        )
    return organization


def get_public_org_session(org_slug: str) -> Session:
    """Resolve an organization by its public slug and open an org-scoped session, without a JWT.

    Used by unauthenticated PWA endpoints (e.g. the public calendar) that
    reach a specific organization's data via a slug carried in the URL
    (``/kunde/<org_slug>/...``) instead of a JWT's ``organization_id`` claim.

    Args:
        org_slug: The organization's public slug.

    Returns:
        Session: An org-scoped SQLAlchemy Session for the resolved organization.

    Raises:
        NotFoundError: If no active organization matches `org_slug`
            (`error_code="organization.not_found"`), raised by
            :func:`resolve_public_org`.
    """
    return get_org_session(resolve_public_org(org_slug).id)
