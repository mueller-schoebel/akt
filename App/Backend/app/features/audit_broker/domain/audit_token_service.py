"""Resolve an audit persona to its account and mint a short-lived access token (AT-310).

Only the fixed audit accounts in :mod:`audit_personas` can be resolved, so a
broker key can never yield a token for a real user. The token is an access
token only (no refresh token), lives at most :data:`AUDIT_TOKEN_LIFETIME`,
carries ``audit: true`` and the current audit token family (``fid``), so
``revoke_audit_tokens`` ends all of them at once.
"""

from datetime import UTC, datetime, timedelta

from flask import current_app
from flask_jwt_extended import create_access_token

from app.core.shared.exceptions import NotFoundError, PermissionError, ValidationError
from app.features.audit_broker.domain.audit_personas import (
    AUDIT_ORG_SLUGS,
    KIND_CUSTOMER,
    KIND_SUPER_ADMIN,
    PERSONAS,
    AuditPersona,
)
from app.features.audit_broker.domain.audit_store import audit_org_ids
from app.features.audit_broker.domain.audit_window import AUDIT_TOKEN_LIFETIME
from app.features.membership.auth.domain.token_issuance import principal_claims
from app.features.membership.auth.domain.user_model import User
from app.features.membership.customer_account.domain.models import CustomerAccount
from app.features.membership.organization.domain.organization_model import Organization
from app.features.membership.super_admin.domain.super_admin_model import SuperAdmin


def resolve_persona(persona_name: object, org_slug: object) -> tuple[AuditPersona, object]:
    """Return the persona and its provisioned account.

    Args:
        persona_name: Key from :data:`PERSONAS` (must be a string).
        org_slug: Audit org for org-scoped personas (ignored otherwise); string or None.

    Returns:
        ``(persona, principal)`` where principal is a User, SuperAdmin or CustomerAccount.

    Raises:
        ValidationError: Unknown persona, or org-scoped persona without an audit org slug.
        NotFoundError: The account is not provisioned (or deactivated).
    """
    if not isinstance(persona_name, str) or not (org_slug is None or isinstance(org_slug, str)):
        raise ValidationError("persona and org_slug must be strings", error_code="audit.persona_invalid")
    persona = PERSONAS.get(persona_name)
    if persona is None:
        raise ValidationError("Unknown audit persona", error_code="audit.persona_invalid")
    if persona.kind == KIND_SUPER_ADMIN:
        principal = SuperAdmin.query.filter_by(username=persona.username).first()
    elif persona.kind == KIND_CUSTOMER:
        principal = CustomerAccount.query.filter_by(email=persona.email).first()
    else:
        if org_slug not in AUDIT_ORG_SLUGS:
            raise ValidationError(
                "org_slug must name an audit organization", error_code="audit.persona_invalid"
            )
        org = Organization.query.filter_by(slug=org_slug, deleted_at=None).first()
        principal = (
            User.query.filter_by(organization_id=org.id, username=persona.username).first()
            if org is not None and str(org.id) in audit_org_ids()
            else None
        )
        if principal is not None and not principal.is_active:
            principal = None
    if principal is None:
        raise NotFoundError("Audit account not provisioned", error_code="audit.account_not_provisioned")
    return persona, principal


def token_lifetime() -> timedelta:
    """Return the audit token lifetime: the app's access lifetime, capped at 15 minutes."""
    configured = current_app.config.get("JWT_ACCESS_TOKEN_EXPIRES", AUDIT_TOKEN_LIFETIME)
    if not isinstance(configured, timedelta):
        configured = timedelta(seconds=configured)
    return min(configured, AUDIT_TOKEN_LIFETIME)


def issue_audit_token(principal, family_id: str, window_left: timedelta) -> tuple[str, int]:
    """Mint an access token for ``principal`` in the audit token family.

    The token never outlives the audit window: its lifetime is the shorter of
    :func:`token_lifetime` and ``window_left``.

    Returns:
        ``(access_token, expires_in_seconds)``.

    Raises:
        PermissionError: ``audit.window_closed`` if less than a second of the window is left.
    """
    lifetime = min(token_lifetime(), window_left)
    if lifetime < timedelta(seconds=1):
        raise PermissionError("Audit window is closed", error_code="audit.window_closed")
    claims = principal_claims(principal)
    claims.update(
        {"fid": family_id, "auth_time": int(datetime.now(UTC).timestamp()), "audit": True}
    )
    token = create_access_token(
        identity=str(principal.id), additional_claims=claims, expires_delta=lifetime
    )
    return token, int(lifetime.total_seconds())
