"""Deny-by-default action allowlist for demo-org visitors (AT-152 hardening).

A demo session authenticates as a ``User`` with ``role == DEMO_ROLE``. Such a
principal may call only the ``(method, url rule)`` pairs in
``DEMO_ALLOWED_ACTIONS``. Every other request, including new routes added
later, gets 403 ``demo.action_not_allowed`` from the ``before_request`` hook
below. Matching uses ``request.url_rule.rule`` (the route template that Flask
actually dispatched to), not the raw path, so URL tricks cannot widen access.

Rules are not granted through ``UserPermission`` rows. ``feature_permission_required``
lets the demo role through once this hook has allowed the request (see
``feature_permission.py``). Admin and super-admin routes are not reachable
because they check the role or the token claims directly. The one exception is
the demo calendar clock, whose route lets the demo role through in a demo org only.

Explicitly excluded (see ``Docs/documentation/specs/platform/demo-org.md``
hardening notes): exports and file downloads (``/api/exports/*``, ticket list,
QR, logo), donor import, org and user administration, platform and ClamAV
routes, audit broker, dashboard (``admin_required``), and every refresh path.
"""

from collections.abc import Iterable

from flask import current_app, jsonify, make_response, request
from flask_jwt_extended import get_current_user, get_jwt, verify_jwt_in_request

from app.core.config.constants import (
    DEMO_ROLE,
    LOG_EVENT_DEMO_ACTION_DENIED,
    LOG_EVENT_DEMO_RATE_LIMITED,
)
from app.core.shared.utils.errors import build_error_body

# (url rule, allowed methods). Keep in sync with the routes; a test asserts
# that every rule here exists in app.url_map.
_DEMO_ALLOWED_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("/api/auth/profile", ("GET",)),
    ("/api/auth/logout", ("POST",)),
    ("/api/system/capabilities", ("GET",)),
    ("/api/items", ("GET", "POST")),
    ("/api/items/<int:item_id>", ("GET", "PUT", "DELETE")),
    ("/api/items/<int:item_id>/blocks", ("POST",)),
    ("/api/items/blocks/<int:assignment_id>", ("DELETE",)),
    ("/api/items/donator/<int:donator_id>", ("GET",)),
    ("/api/blocks", ("GET", "POST")),
    ("/api/blocks/<int:block_id>", ("GET", "PUT", "DELETE")),
    ("/api/donators/", ("GET", "POST")),
    ("/api/donators/<int:donator_id>", ("GET", "PUT", "DELETE")),
    ("/api/customers", ("GET", "POST")),
    ("/api/customers/<int:customer_id>", ("GET", "PUT", "DELETE")),
    ("/api/customers/<int:customer_id>/accept-contact-change", ("POST",)),
    ("/api/customers/<int:customer_id>/reject-contact-change", ("POST",)),
    ("/api/customers/<int:customer_id>/winning-numbers", ("POST",)),
    ("/api/customers/winning-numbers/bulk", ("POST",)),
    ("/api/customers/winning-numbers/search", ("GET",)),
    ("/api/customers/winning-numbers/year/<int:year>", ("GET",)),
    ("/api/customers/winning-numbers/<int:winning_number_id>", ("DELETE",)),
    ("/api/delivery-methods/<int:year>", ("GET",)),
    ("/api/delivery-methods/<int:year>/custom", ("POST",)),
    ("/api/delivery-methods/custom/<int:method_id>", ("DELETE",)),
    ("/api/draws/<int:year>", ("POST",)),
    ("/api/draws/<int:year>/all", ("GET",)),
    ("/api/draws/<int:year>/latest", ("GET",)),
    ("/api/draws/id/<int:draw_id>", ("GET",)),
    ("/api/draw-assignments/<int:assignment_id>", ("PATCH",)),
    ("/api/draw-assignments/<int:assignment_id>/accept-change", ("POST",)),
    ("/api/draw-assignments/<int:assignment_id>/reject-change", ("POST",)),
    ("/api/years/<int:year>/metadata", ("GET", "POST", "PUT")),
    ("/api/admin/customer-portal/calendar-clock", ("GET", "PUT")),
)


def _flatten(rules: Iterable[tuple[str, tuple[str, ...]]]) -> frozenset[tuple[str, str]]:
    """Expand ``(rule, methods)`` pairs into ``(method, rule)`` pairs."""
    return frozenset((method, rule) for rule, methods in rules for method in methods)


DEMO_ALLOWED_ACTIONS: frozenset[tuple[str, str]] = _flatten(_DEMO_ALLOWED_RULES)


def is_demo_action_allowed(method: str, rule: str | None) -> bool:
    """Return whether a demo visitor may call ``method`` on the route template ``rule``.

    Args:
        method: HTTP method of the request.
        rule: The matched route template (``request.url_rule.rule``), or None for an unmatched URL.

    Returns:
        bool: True only for an explicit allowlist entry.
    """
    return rule is not None and (method, rule) in DEMO_ALLOWED_ACTIONS


def enforce_demo_allowlist():
    """``before_request`` hook: 403 any request from a demo principal outside the allowlist.

    Verifies the JWT itself (optional, memoised by flask-jwt-extended), so it
    works regardless of hook order. Invalid or missing tokens pass through and
    are answered by the route's own decorator as before.

    Returns:
        A 403 JSON response for a demo principal on a disallowed action, else None.
    """
    if request.method == "OPTIONS":
        return None
    try:
        verify_jwt_in_request(optional=True)
        claims = get_jwt()
        # Only User tokens carry an organization_id; super-admin, customer and
        # anonymous requests never need the principal lookup here.
        if "organization_id" not in claims:
            return None
        principal = get_current_user()
    except Exception:  # noqa: BLE001 - a bad token or failed lookup is the route decorator's 401 to give
        return None
    if getattr(principal, "role", None) != DEMO_ROLE:
        return None
    rule = request.url_rule.rule if request.url_rule is not None else None
    if is_demo_action_allowed(request.method, rule):
        return None
    current_app.logger.warning(
        "Demo action denied",
        extra={
            "event": LOG_EVENT_DEMO_ACTION_DENIED,
            "client_ip": request.remote_addr,
            "org_id": str(principal.organization_id),
            "method": request.method,
            "route": rule,
            "outcome": "denied",
        },
    )
    error_code = "demo.action_not_allowed"
    body, status = build_error_body(
        {
            "error": "Forbidden",
            "message": "This action is not available in the demo",
            "error_code": error_code,
        },
        403,
    )
    return make_response(jsonify(body), status)


def _log_demo_rate_limited(response):
    """``after_request`` hook: log a 429 on the demo start endpoint with the client IP."""
    if response.status_code == 429 and request.endpoint == "demo_start_demo":
        current_app.logger.warning(
            "Demo start rate-limited",
            extra={
                "event": LOG_EVENT_DEMO_RATE_LIMITED,
                "client_ip": request.remote_addr,
                "outcome": "rate_limited",
            },
        )
    return response


def register_demo_access_hooks(app) -> None:
    """Attach the demo allowlist guard and the demo rate-limit logger to ``app``.

    Args:
        app: The Flask application instance.
    """
    app.before_request(enforce_demo_allowlist)
    app.after_request(_log_demo_rate_limited)
