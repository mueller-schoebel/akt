"""Password-login wrapper that logs failures and privileged successes for incident response.

Each failure (AT-152 hardening) logs the client IP (socket peer, or the
trusted-proxy forwarded address), the organization slug if given, and the
error code. The username is deliberately not logged: IP plus slug is enough
to spot brute force.

Each successful login of an org admin or a super admin logs
``auth.login_succeeded`` (#1069, SD-06/SD-07) with ids only: principal type,
principal id, role, organization id and client IP. Logins of other org users
are not logged, there is no alert for them (data minimisation). The route calls
``log_privileged_login`` only after the tokens were issued, so the event means
a login that really succeeded; a failed login's response and timing stay
exactly as before (#995).

Both events carry the User-Agent only as a coarse family (``ua_family``,
``ua_major``, ``ua_os``, #1076); the raw header is never logged. The failure
event goes through ``emit_safely`` like the success event (#1076), so a
logging error can never turn the 401 into a 500, and its ``client_ip`` is
validated the same way. ``org_slug`` comes from the request body and is
logged only if slug-shaped (``safe_slug``), otherwise as None.
"""

from flask import current_app

from app.core.config.constants import (
    LOG_EVENT_AUTH_LOGIN_FAILED,
    LOG_EVENT_AUTH_LOGIN_SUCCEEDED,
)
from app.core.shared.exceptions import AuthenticationError
from app.features.membership.auth.domain.admin_reauth import ADMIN_ROLE
from app.features.membership.auth.domain.auth_service import AuthService
from app.features.membership.auth.domain.security_log_fields import (
    PRINCIPAL_SUPER_ADMIN,
    PRINCIPAL_USER,
    client_ip,
    emit_safely,
    safe_slug,
)
from app.features.membership.auth.domain.user_agent_family import (
    request_user_agent_family,
)
from app.features.membership.auth.domain.user_model import User


def authenticate_and_log(username: str, password: str, org_slug: str | None):
    """Run ``AuthService.authenticate_user`` and log a failed attempt before re-raising.

    Args:
        username: The submitted username.
        password: The submitted password.
        org_slug: The organization slug from the request, if any.

    Returns:
        The authenticated User or SuperAdmin.

    Raises:
        AuthenticationError: Re-raised unchanged after logging.
    """
    try:
        principal = AuthService.authenticate_user(username, password, org_slug=org_slug)
    except AuthenticationError as exc:
        error_code = getattr(exc, "error_code", None)
        emit_safely(lambda: _write_failure(org_slug, error_code), LOG_EVENT_AUTH_LOGIN_FAILED)
        raise
    return principal


def _write_failure(org_slug: str | None, error_code: str | None) -> None:
    current_app.logger.warning(
        "Login failed",
        extra={
            "event": LOG_EVENT_AUTH_LOGIN_FAILED,
            "client_ip": client_ip(),
            "org_slug": safe_slug(org_slug),
            "outcome": "failed",
            "error_code": error_code,
            **request_user_agent_family(),
        },
    )


def log_privileged_login(principal) -> None:
    """Log ``auth.login_succeeded`` for an org admin or a super admin; other users are skipped.

    Call it only once the login response is ready (tokens issued). It never
    raises: a logging failure must not turn a successful login into an error.

    Args:
        principal: The authenticated User or SuperAdmin.
    """
    emit_safely(lambda: _write_privileged_login(principal), LOG_EVENT_AUTH_LOGIN_SUCCEEDED)


def _write_privileged_login(principal) -> None:
    if isinstance(principal, User):
        if principal.role != ADMIN_ROLE:
            return
        fields = {
            "principal_type": PRINCIPAL_USER,
            "role": principal.role,
            "organization_id": str(principal.organization_id),
        }
    else:
        fields = {"principal_type": PRINCIPAL_SUPER_ADMIN, "role": None, "organization_id": None}
    current_app.logger.info(
        "Privileged login succeeded",
        extra={
            "event": LOG_EVENT_AUTH_LOGIN_SUCCEEDED,
            "principal_id": str(principal.id),
            "client_ip": client_ip(),
            "outcome": "succeeded",
            **fields,
            **request_user_agent_family(),
        },
    )
