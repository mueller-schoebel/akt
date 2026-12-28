"""Security log for refused winning-number claims (#1076, SD-02).

Guessing claim secrets happens on ``POST .../account/claim/<org_slug>``. Each
domain refusal of a claim logs ``customer_claim.failed`` with the fields of
``customer_auth.login_failed``: principal type, the validated client IP, the
User-Agent family, the error code and the organization slug from the URL. A
breach of the route's rate limit logs the same event with
``error_code=http_429`` (the code the 429 response itself carries), at most
once per client IP, limit and minute (``LogThrottle``).

Not covered: a body that fails the route's schema validation
(``expect(..., validate=True)``, e.g. a missing or non-string
``claim_secret``) is refused with 400 before the handler runs, so it logs no
event (it stays visible as ``api.request``).

Never logged: the claim secret, the winning number, the account's email, the
exception message and, by default (data minimisation), the account id.
``org_slug`` is attacker-controlled on this path, so it passes ``safe_slug``.
Logging never changes the response: the domain error is re-raised unchanged
and the rate-limit callback returns None, so Flask-Limiter answers with its
usual 429.
"""

from collections.abc import Iterator
from contextlib import contextmanager

from flask import current_app, request
from flask_limiter import RequestLimit

from app.core.config.constants import LOG_EVENT_CUSTOMER_CLAIM_FAILED
from app.core.shared.exceptions import (
    AlreadyExistsError,
    InvalidTypeError,
    NotFoundError,
    PermissionError,
    ValidationError,
)
from app.features.membership.auth.domain.security_log_fields import (
    PRINCIPAL_CUSTOMER_ACCOUNT,
    client_ip,
    emit_safely,
    safe_slug,
)
from app.features.membership.auth.domain.security_log_throttle import LogThrottle
from app.features.membership.auth.domain.user_agent_family import (
    request_user_agent_family,
)

RATE_LIMITED_ERROR_CODE = "http_429"
RATE_LIMIT_LOG_THROTTLE = LogThrottle(window_seconds=60.0, max_keys=4096)
_CLAIM_ERRORS = (ValidationError, NotFoundError, AlreadyExistsError, PermissionError, InvalidTypeError)


@contextmanager
def claim_failures_logged(org_slug: str) -> Iterator[None]:
    """Log ``customer_claim.failed`` for a domain error raised inside, then re-raise it.

    Args:
        org_slug: The organization slug from the URL (logged only if slug-shaped).

    Yields:
        None: The claim runs inside the ``with`` block.

    Raises:
        ValidationError, NotFoundError, AlreadyExistsError, PermissionError,
        InvalidTypeError: Re-raised unchanged after logging.
    """
    try:
        yield
    except _CLAIM_ERRORS as exc:
        error_code = getattr(exc, "error_code", None)
        emit_safely(lambda: _write(org_slug, error_code), LOG_EVENT_CUSTOMER_CLAIM_FAILED)
        raise


def log_claim_rate_limited(limit: RequestLimit) -> None:
    """Flask-Limiter ``on_breach`` callback: log the first breach per IP and minute, keep the 429.

    Args:
        limit: The breached limit; part of the throttle key.

    Returns:
        None: so Flask-Limiter answers with its usual 429 body.
    """
    emit_safely(lambda: _write_rate_limited(limit), LOG_EVENT_CUSTOMER_CLAIM_FAILED)


def _write_rate_limited(limit: RequestLimit) -> None:
    if not RATE_LIMIT_LOG_THROTTLE.allow((client_ip(), str(limit.limit))):
        return
    _write((request.view_args or {}).get("org_slug"), RATE_LIMITED_ERROR_CODE)


def _write(org_slug: str | None, error_code: str | None) -> None:
    current_app.logger.warning(
        "Customer claim failed",
        extra={
            "event": LOG_EVENT_CUSTOMER_CLAIM_FAILED,
            "principal_type": PRINCIPAL_CUSTOMER_ACCOUNT,
            "client_ip": client_ip(),
            "org_slug": safe_slug(org_slug),
            "outcome": "failed",
            "error_code": error_code,
            **request_user_agent_family(),
        },
    )
