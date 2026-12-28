"""Unauthenticated requests must get 401/403 with an ``error_code``, never a 500 (#837).

Production once answered ``GET /api/admin/settings/demo-feature`` without a
token with HTTP 500: outside debug/testing Flask-RESTX turned the JWT
exception into a generic 500 (fixed by ``JWTAwareApi``, AT-332). These tests
pin ``PROPAGATE_EXCEPTIONS=False`` to mirror production (gunicorn, no debug);
the shared ``app`` fixture's ``TESTING=True`` would hide that code path.
"""

import re

import pytest
from flask_jwt_extended import create_access_token

# Super-admin-only routes from the original report plus other admin namespaces.
ADMIN_ROUTES = [
    ("GET", "/api/admin/settings/demo-feature"),
    ("PUT", "/api/admin/settings/demo-feature"),
    ("GET", "/api/admin/settings/xlsx-import"),
    ("GET", "/api/admin/settings/demo-org-lifetime"),
    ("GET", "/api/admin/organizations"),
    ("GET", "/api/admin/customer-accounts/00000000-0000-0000-0000-000000000001/export"),
    ("GET", "/api/admin/customer-portal/calendar-clock"),
]

SUPER_ADMIN_ROUTES = [
    "/api/admin/settings/demo-feature",
    "/api/admin/settings/xlsx-import",
    "/api/admin/organizations",
]

# Werkzeug converter -> a syntactically valid dummy value for the sweep.
_DUMMY_ARGS = {
    "IntegerConverter": "1",
    "UUIDConverter": "00000000-0000-0000-0000-000000000001",
}


@pytest.fixture
def prod_client(app):
    """Test client with exception propagation off, as under gunicorn without debug."""
    app.config["PROPAGATE_EXCEPTIONS"] = False
    try:
        yield app.test_client()
    finally:
        app.config["PROPAGATE_EXCEPTIONS"] = None


def _assert_clean_error(response, status, error_code):
    """Assert a JSON error body with the given status/code and no leaked internals."""
    raw = response.get_data(as_text=True)
    assert response.status_code == status, raw
    assert "Traceback" not in raw
    assert 'File "' not in raw
    body = response.get_json()
    assert body is not None, raw
    assert body["error_code"] == error_code
    assert body["status"] == status


@pytest.mark.parametrize(("method", "path"), ADMIN_ROUTES)
class TestAdminRoutesWithoutValidToken:
    """Admin routes answer 401 + ``auth.*`` code for missing or broken tokens."""

    def test_missing_token(self, prod_client, method, path):
        response = prod_client.open(path, method=method, json={} if method == "PUT" else None)
        _assert_clean_error(response, 401, "auth.token_missing")

    def test_garbage_token(self, prod_client, method, path):
        response = prod_client.open(
            path,
            method=method,
            json={} if method == "PUT" else None,
            headers={"Authorization": "Bearer garbage"},
        )
        _assert_clean_error(response, 401, "auth.token_invalid")


@pytest.mark.parametrize("path", SUPER_ADMIN_ROUTES)
def test_org_user_token_on_super_admin_route_is_forbidden(prod_client, app, test_user, path):
    """A valid org-user token is authenticated but not allowed: 403, not 500."""
    with app.app_context():
        token = create_access_token(
            identity=str(test_user["id"]),
            additional_claims={
                "username": test_user["username"],
                "role": test_user["role"],
                "organization_id": str(test_user["organization_id"]),
            },
        )
    response = prod_client.get(path, headers={"Authorization": f"Bearer {token}"})
    _assert_clean_error(response, 403, "auth.super_admin_required")


def _concrete_path(rule):
    """Replace each ``<converter:arg>`` in a URL rule with a dummy value."""
    path = rule.rule
    for arg in rule.arguments:
        value = _DUMMY_ARGS.get(type(rule._converters[arg]).__name__, "x")
        path = re.sub(rf"<[^>]*\b{arg}>", value, path)
    return path


def test_no_api_route_answers_500_without_token(app, prod_client):
    """Sweep every ``/api`` route unauthenticated: no 500, no traceback; admin routes 401/403."""
    failures = []
    for rule in app.url_map.iter_rules():
        if not rule.rule.startswith("/api"):
            continue
        path = _concrete_path(rule)
        for method in sorted((rule.methods or set()) - {"HEAD", "OPTIONS"}):
            response = prod_client.open(
                path, method=method, json={} if method in ("POST", "PUT", "PATCH") else None
            )
            raw = response.get_data(as_text=True)
            bad_status = response.status_code >= 500 or (
                path.startswith("/api/admin/") and response.status_code not in (401, 403)
            )
            if bad_status or "Traceback" in raw:
                failures.append(f"{method} {path} -> {response.status_code}")
    assert not failures, "\n".join(failures)
