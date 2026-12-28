"""Customer-account login wrapper that logs failed attempts (#1069, SD-02).

Mirrors the staff login (``auth/domain/login_logging.py``): each failure logs
``customer_auth.login_failed`` with the client IP (socket peer, or the
trusted-proxy forwarded address), the error code, the principal type and the
User-Agent family (``ua_family``, ``ua_major``, ``ua_os``, #1076; never the raw
header). The email is deliberately not logged, and no account lookup is added, so the
response and its timing stay identical for known and unknown emails (#1002).
"""

from flask import current_app

from app.core.config.constants import LOG_EVENT_CUSTOMER_AUTH_LOGIN_FAILED
from app.core.shared.exceptions import AuthenticationError
from app.features.membership.auth.domain.security_log_fields import (
    PRINCIPAL_CUSTOMER_ACCOUNT,
    client_ip,
    emit_safely,
)
from app.features.membership.auth.domain.user_agent_family import (
    request_user_agent_family,
)
from app.features.membership.customer_account.domain.models import CustomerAccount
from app.features.membership.customer_account.domain.services import (
    CustomerAccountService,
)


def authenticate_customer_and_log(email: str, password: str) -> CustomerAccount:
    """Run ``CustomerAccountService.authenticate`` and log a failed attempt before re-raising.

    Args:
        email: The submitted login email (never logged).
        password: The submitted password (never logged).

    Returns:
        The authenticated CustomerAccount.

    Raises:
        AuthenticationError: Re-raised unchanged after logging.
    """
    try:
        return CustomerAccountService.authenticate(email=email, password=password)
    except AuthenticationError as exc:
        error_code = getattr(exc, "error_code", None)
        emit_safely(lambda: _write_failure(error_code), LOG_EVENT_CUSTOMER_AUTH_LOGIN_FAILED)
        raise


def _write_failure(error_code: str | None) -> None:
    current_app.logger.warning(
        "Customer login failed",
        extra={
            "event": LOG_EVENT_CUSTOMER_AUTH_LOGIN_FAILED,
            "principal_type": PRINCIPAL_CUSTOMER_ACCOUNT,
            "client_ip": client_ip(),
            "outcome": "failed",
            "error_code": error_code,
            **request_user_agent_family(),
        },
    )
