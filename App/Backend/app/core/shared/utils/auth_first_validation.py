"""Check the JWT before validating the request body (AT-152 hardening).

Flask-RESTX validates ``@expect(..., validate=True)`` payloads in
``Resource.dispatch_request`` *before* the method runs, so before any
``@jwt_required`` decorator. An anonymous caller with a malformed body got
400 with the schema, and a valid body got 401. This module makes
protected methods verify the JWT first.

A method counts as protected when its decorator chain contains a
``flask_jwt_extended`` wrapper. The app's own decorators (``login_required``,
``admin_required``, ``feature_permission_required``, ...) are built on
``jwt_required``, so they are covered too. Public methods are unchanged.

The early check uses the same arguments as the decorator it found
(``optional``, ``fresh``, ``refresh``, ``locations``, ...), read from the
wrapper's closure. So a ``jwt_required(optional=True)`` route stays open to
anonymous callers, and a refresh-token route checks a refresh token.
"""

from typing import Any

import flask_jwt_extended.view_decorators as _jwt_view_decorators
from flask_jwt_extended import verify_jwt_in_request
from flask_restx import Resource

_JWT_WRAPPER_FILE = _jwt_view_decorators.__file__
_original_validate_payload = Resource.validate_payload

# Arguments of jwt_required that the wrapper closes over, in verify_jwt_in_request's order.
_VERIFY_ARGS = ("optional", "fresh", "refresh", "locations", "verify_type", "skip_revocation_check")


def _jwt_wrapper(func) -> Any:
    """Return the first flask-jwt-extended wrapper in the decorator chain, or None."""
    current = func
    while current is not None:
        code = getattr(current, "__code__", None)
        if code is not None and code.co_filename == _JWT_WRAPPER_FILE:
            return current
        current = getattr(current, "__wrapped__", None)
    return None


def requires_jwt(func) -> bool:
    """Return True if any wrapper in the decorator chain comes from flask-jwt-extended.

    Args:
        func: The (possibly decorated) resource method.

    Returns:
        bool: Whether the method is protected by a JWT decorator.
    """
    return _jwt_wrapper(func) is not None


def jwt_verify_kwargs(func) -> dict[str, Any]:
    """Return the ``verify_jwt_in_request`` arguments the method's JWT decorator uses.

    Args:
        func: A resource method for which :func:`requires_jwt` is True.

    Returns:
        dict: The decorator's ``optional``/``fresh``/``refresh``/... values.
        Empty (library defaults, a required access token) if they cannot be read.
    """
    wrapper = _jwt_wrapper(func)
    closure = getattr(wrapper, "__closure__", None) or ()
    names = getattr(getattr(wrapper, "__code__", None), "co_freevars", ())
    values = {}
    for name, cell in zip(names, closure, strict=False):
        if name in _VERIFY_ARGS:
            values[name] = cell.cell_contents
    return values


def _expects_payload(func) -> bool:
    """Return True if the method declares an ``@expect`` model (so body validation can run)."""
    return "expect" in (getattr(func, "__apidoc__", None) or {})


def _validate_payload_auth_first(self, func):
    """Verify the JWT before body validation, only where body validation actually runs.

    Methods without ``@expect`` are left alone, and the check mirrors the
    decorator's own arguments (see :func:`jwt_verify_kwargs`).
    """
    if _expects_payload(func) and requires_jwt(func):
        verify_jwt_in_request(**jwt_verify_kwargs(func))
    return _original_validate_payload(self, func)


def install_auth_first_validation() -> None:
    """Install the auth-first ``validate_payload`` on flask-restx's Resource (idempotent)."""
    if Resource.validate_payload is not _validate_payload_auth_first:
        Resource.validate_payload = _validate_payload_auth_first
