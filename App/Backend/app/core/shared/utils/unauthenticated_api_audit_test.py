"""Audit: which /api routes answer a request that carries no credentials (AT-152 hardening).

Every (method, route) the app serves under /api/ is called with no
Authorization header, no refresh cookie, and an empty JSON body. A 401 means
the route is protected. A 404 means the route is not served in this
configuration (the audit broker answers 404 without its test marker). Any
other answer means the route is reachable without a JWT. Each such route is
pinned below with the reason it is acceptable. Changing that set fails this
test until it is reviewed.
"""

import re
import uuid

import pytest

_HTTP_ONLY_METHODS_TO_SKIP = {"HEAD", "OPTIONS"}
_SAMPLE_VALUES = {"int": "1", "string": "sample", "uuid": str(uuid.UUID(int=1)), "path": "sample"}

_PUBLIC_BY_DESIGN = "public by design"

# (method, route template) -> why it may answer without a JWT.
EXPECTED_UNAUTHENTICATED: dict[tuple[str, str], str] = {
    ("GET", "/api/health"): "liveness probe, no data",
    ("GET", "/api/demo/status"): "boolean feature flag for the login screen, no data",
    ("POST", "/api/demo/start"): "demo entry point: 403 unless DEMO_ENABLED and the AppSetting are on; rate-limited; visitor role only",
    ("POST", "/api/auth/login"): f"credential exchange, rate-limited (5 per 15 min per client IP); {_PUBLIC_BY_DESIGN}",
    ("POST", "/api/auth/register"): "403 while self-registration is disabled; rate-limited",
    ("GET", "/api/public/customer-portal/status"): f"PWA status flag; {_PUBLIC_BY_DESIGN}",
    ("GET", "/api/public/customer-portal/vapid-public-key"): f"public half of the push key pair; {_PUBLIC_BY_DESIGN}",
    ("GET", "/api/public/customer-portal/calendar-clock/<string:org_slug>"): f"read-only calendar clock by slug; {_PUBLIC_BY_DESIGN}",
    ("GET", "/api/public/customer-portal/delivery-methods/<string:org_slug>/<int:year>"): f"read-only delivery methods; {_PUBLIC_BY_DESIGN}",
    ("GET", "/api/public/customer-portal/organization/<string:org_slug>"): f"read-only org name and PWA flag; {_PUBLIC_BY_DESIGN}",
    ("POST", "/api/public/customer-portal/account/login"): f"customer-account credential exchange; {_PUBLIC_BY_DESIGN}",
    ("POST", "/api/public/customer-portal/account/register"): f"customer self-registration (PWA); {_PUBLIC_BY_DESIGN}",
}


def _concrete(rule: str, org_slug: str) -> str:
    """Replace werkzeug converters in a route template with sample values (a real org slug for ``org_slug``)."""

    def _value(match: re.Match) -> str:
        if match.group(2) == "org_slug":
            return org_slug
        return _SAMPLE_VALUES.get(match.group(1) or "string", "1")

    return re.sub(r"<(?:(\w+):)?(\w+)>", _value, rule)


@pytest.fixture
def unauthenticated_answers(app, client, test_organization):
    """Call every /api action without credentials; map (method, rule) to the status it got.

    Uses the real test organization's slug, so the per-slug public routes are
    exercised with a valid org rather than answering 404 for an unknown one.
    """
    answers: dict[tuple[str, str], int] = {}
    for rule in app.url_map.iter_rules():
        if not rule.rule.startswith("/api/"):
            continue
        for method in sorted(rule.methods - _HTTP_ONLY_METHODS_TO_SKIP):
            response = client.open(_concrete(rule.rule, test_organization["slug"]), method=method, json={})
            answers[(method, rule.rule)] = response.status_code
    return answers


def test_only_pinned_routes_answer_without_a_jwt(unauthenticated_answers):
    """Every route that does not answer 401 or 404 must be pinned in EXPECTED_UNAUTHENTICATED."""
    reachable = {key: status for key, status in unauthenticated_answers.items() if status not in (401, 404)}

    unexpected = sorted(set(reachable) - set(EXPECTED_UNAUTHENTICATED))
    stale = sorted(set(EXPECTED_UNAUTHENTICATED) - set(reachable))

    assert unexpected == [], f"answer without JWT and not reviewed: {[(k, reachable[k]) for k in unexpected]}"
    assert stale == [], f"pinned but no longer reachable without JWT, remove the pin: {stale}"


def test_no_unauthenticated_route_is_a_server_error(unauthenticated_answers):
    """A 5xx without credentials would be an unhandled path, so it fails the audit outright."""
    server_errors = sorted(key for key, status in unauthenticated_answers.items() if status >= 500)

    assert server_errors == []


def test_validation_first_routes_still_require_a_jwt(client):
    """A structurally valid body gets 401 without a token: the JWT is checked before payload validation (auth_first_validation)."""
    response = client.post(
        "/api/items",
        json={
            "name": "Audit probe",
            "quantity": 1,
            "donator_id": 1,
            "raffle_start_day": 1,
            "raffle_end_day": 24,
            "unit_price": 1.0,
            "year": 2026,
        },
    )

    assert response.status_code == 401
    assert response.get_json()["error_code"] == "auth.token_missing"
