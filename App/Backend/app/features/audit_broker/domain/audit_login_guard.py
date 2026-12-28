"""Refuse password logins into audit accounts (AT-310 review finding 1).

Audit accounts are reachable only through short-lived broker tokens. Even if
someone sets a known password on one of them (or creates a user inside an
audit org), a password login there is refused, so no lasting session can be
obtained. Each refusal is logged as ``audit.password_login_refused``.

Two checks: :func:`refuse_audit_password_login` on the given identity (before
the lookup) and :func:`refuse_audit_principal_login` on the resolved account
(after the lookup), so renaming an audit account (username, e-mail or org
slug) does not make it loginable (AT-310 re-review finding 2).
"""

from flask import current_app

from app.core.config.constants import LOG_EVENT_AUDIT_PASSWORD_LOGIN_REFUSED
from app.core.shared.exceptions import AuthenticationError
from app.features.audit_broker.domain.audit_personas import is_audit_login_identity
from app.features.audit_broker.domain.audit_store import (
    CUSTOMER_ID,
    SUPER_ADMIN_ID,
    audit_org_ids,
    is_audit_principal_id,
)
from app.features.membership.auth.domain.user_model import User
from app.features.membership.customer_account.domain.models import CustomerAccount
from app.features.membership.super_admin.domain.super_admin_model import SuperAdmin


def refuse_audit_password_login(
    username: str | None, org_slug: str | None = None, *, customer: bool = False
) -> None:
    """Raise the normal "invalid credentials" error for a login into an audit account.

    Args:
        username: Username or e-mail given at login.
        org_slug: Organization slug of an org-scoped login (None for super admin/customer).
        customer: True for the customer-portal login.

    Raises:
        AuthenticationError: The same error code as a wrong password (no account probing).
    """
    if is_audit_login_identity(username, org_slug, customer=customer):
        _refuse(org_slug, customer=customer)


def is_audit_principal(principal: object) -> bool:
    """Return True if a resolved login principal is an audit account.

    A user counts if it belongs to an audit org (by id, not slug); the super
    admin and customer account count if their id is the one ``provision``
    recorded.
    """
    if isinstance(principal, User):
        return str(principal.organization_id) in audit_org_ids()
    if isinstance(principal, SuperAdmin):
        return is_audit_principal_id(SUPER_ADMIN_ID, principal.id)
    if isinstance(principal, CustomerAccount):
        return is_audit_principal_id(CUSTOMER_ID, principal.id)
    return False


def refuse_audit_principal_login(principal: object, org_slug: str | None = None) -> None:
    """Raise the normal "invalid credentials" error if the looked-up account is an audit account.

    Args:
        principal: The User, SuperAdmin or CustomerAccount the login resolved to.
        org_slug: Organization slug of an org-scoped login (for the log only).

    Raises:
        AuthenticationError: The same error code as a wrong password.
    """
    if is_audit_principal(principal):
        _refuse(org_slug, customer=isinstance(principal, CustomerAccount))


def _refuse(org_slug: str | None, *, customer: bool) -> None:
    current_app.logger.warning(
        "Password login into an audit account refused",
        extra={"event": LOG_EVENT_AUDIT_PASSWORD_LOGIN_REFUSED, "org_slug": org_slug},
    )
    if customer:
        raise AuthenticationError(
            "Invalid email or password", error_code="customer_account.invalid_credentials"
        )
    raise AuthenticationError("Invalid username or password", error_code="auth.invalid_credentials")
