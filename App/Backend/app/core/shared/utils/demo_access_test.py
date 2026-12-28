"""Tests for the demo-visitor action allowlist (AT-152 hardening).

A demo principal (``role == "demo"``) may call only ``DEMO_ALLOWED_ACTIONS``.
Everything else, including admin, super-admin, org-management, export and
account routes, gets 403 ``demo.action_not_allowed`` before any handler runs.
"""

import re
import uuid
from datetime import timedelta

import pytest

from app import db
from app.core.config.constants import DEMO_ROLE
from app.core.shared.utils.demo_access import (
    DEMO_ALLOWED_ACTIONS,
    is_demo_action_allowed,
)
from app.features.membership.auth.domain.demo_token import mint_demo_access_token
from app.features.membership.auth.domain.user_model import User

_HTTP_ONLY_METHODS_TO_SKIP = {"HEAD", "OPTIONS"}
_SAMPLE_VALUES = {"int": "1", "string": "sample", "uuid": str(uuid.UUID(int=1)), "path": "sample"}
_NON_DEMO_PREFIXES = (
    "/api/admin",
    "/api/auth/users",
    "/api/audit",
    "/api/platform",
    "/api/exports",
    "/api/organizations",
    "/api/donators/import",
    "/api/donators/<int:donator_id>/logo",
)
# The only admin-prefixed actions open to the demo role; the route itself checks for the demo org.
_CALENDAR_CLOCK_RULE = "/api/admin/customer-portal/calendar-clock"
_ALLOWED_ADMIN_ACTIONS = {("GET", _CALENDAR_CLOCK_RULE), ("PUT", _CALENDAR_CLOCK_RULE)}


def _concrete(rule: str) -> str:
    """Replace werkzeug converters in a route template with sample values."""
    return re.sub(
        r"<(?:(\w+):)?(\w+)>",
        lambda m: _SAMPLE_VALUES.get(m.group(1) or "string", "1"),
        rule,
    )


def _api_actions(app):
    """Yield every (method, rule template) the app serves under /api/."""
    for rule in app.url_map.iter_rules():
        if not rule.rule.startswith("/api/"):
            continue
        for method in sorted(rule.methods - _HTTP_ONLY_METHODS_TO_SKIP):
            yield method, rule.rule


@pytest.fixture
def demo_headers(app, test_organization):
    """Authorization header for a demo-role visitor in the test organization."""
    with app.app_context():
        user = User(
            username="demo-visitor",
            email="demo-visitor@example.com",
            role=DEMO_ROLE,
            organization_id=test_organization["id"],
        )
        user.set_password("DemoPass123!")
        db.session.add(user)
        db.session.commit()
        token = mint_demo_access_token(user, timedelta(minutes=5))
    return {"Authorization": f"Bearer {token}"}


class TestDemoAllowlistDefinition:
    """The allowlist itself: real routes, and no admin, export or account surface."""

    def test_every_allowlisted_action_is_a_real_route(self, app):
        """A typo or a renamed route would silently drop an allowed action; catch it here."""
        served = {(m, r.rule) for r in app.url_map.iter_rules() for m in r.methods}
        missing = sorted(action for action in DEMO_ALLOWED_ACTIONS if action not in served)
        assert missing == []

    def test_allowlist_contains_no_admin_export_or_account_routes(self):
        """Explicit exclusions from the demo-org hardening spec; the calendar clock is the one exception."""
        offending = {action for action in DEMO_ALLOWED_ACTIONS if action[1].startswith(_NON_DEMO_PREFIXES)}
        assert offending == _ALLOWED_ADMIN_ACTIONS

    def test_ticket_list_and_qr_downloads_are_not_allowed(self):
        """Winning-number ticket list and QR use send_file (printable files), so they stay out."""
        assert not is_demo_action_allowed("GET", "/api/customers/winning-numbers")
        assert not is_demo_action_allowed("GET", "/api/customers/winning-numbers/<int:winning_number_id>/qr")

    def test_allowlist_has_no_user_or_profile_mutation(self):
        """Visitors may not change their own profile or password, nor list other users."""
        assert not is_demo_action_allowed("PUT", "/api/auth/profile")
        assert not is_demo_action_allowed("POST", "/api/auth/refresh")
        assert not is_demo_action_allowed("GET", "/api/auth/users")

    def test_unknown_route_is_not_allowed(self):
        """No rule means no allowance (deny by default)."""
        assert is_demo_action_allowed("GET", None) is False


class TestDemoPrincipalIsDenied:
    """A valid demo token gets 403 outside the allowlist."""

    @pytest.mark.parametrize(
        ("method", "path"),
        [
            # Admin (org-admin) routes
            ("GET", "/api/auth/users"),
            ("POST", "/api/auth/users"),
            ("PUT", "/api/auth/users/1/permissions"),
            ("PUT", "/api/organizations/me/currency"),
            ("GET", "/api/organizations/me/retention"),
            ("DELETE", "/api/admin/customer-portal/calendar-clock"),
            # Super-admin and platform routes
            ("GET", "/api/admin/organizations"),
            ("POST", "/api/admin/organizations"),
            ("GET", "/api/admin/settings/demo-feature"),
            ("PUT", "/api/admin/settings/demo-feature"),
            ("GET", "/api/platform/clamav"),
            ("POST", "/api/platform/clamav/restart"),
            # Exports, imports and account routes
            ("GET", "/api/exports/draws/2026"),
            ("GET", "/api/exports/print-shop/2026"),
            ("GET", "/api/donators/import/status"),
            ("POST", "/api/donators/import/commit"),
            ("PUT", "/api/auth/profile"),
            ("POST", "/api/auth/refresh"),
            ("POST", "/api/demo/start"),
            ("POST", "/api/audit/token"),
        ],
    )
    def test_denied_with_error_code(self, client, demo_headers, method, path):
        """Each sensitive route answers 403 demo.action_not_allowed."""
        response = client.open(path, method=method, headers=demo_headers, json={})

        assert response.status_code == 403, response.get_json()
        assert response.get_json()["error_code"] == "demo.action_not_allowed"

    def test_every_non_allowlisted_route_is_denied(self, app, client, demo_headers):
        """Sweep every /api route and method: anything outside the allowlist is 403."""
        leaked = []
        for method, rule in _api_actions(app):
            if (method, rule) in DEMO_ALLOWED_ACTIONS:
                continue
            response = client.open(_concrete(rule), method=method, headers=demo_headers, json={})
            if response.status_code != 403 or (response.get_json() or {}).get("error_code") != "demo.action_not_allowed":
                leaked.append((method, rule, response.status_code))
        assert leaked == []

    def test_refresh_issues_no_token_for_demo_session(self, client, demo_headers):
        """No refresh cookie or refresh token is ever issued to a demo session."""
        response = client.post("/api/auth/refresh", headers=demo_headers)

        assert response.status_code in (401, 403)
        assert not any("refresh_token" in cookie for cookie in response.headers.getlist("Set-Cookie"))


class TestDemoPrincipalIsAllowed:
    """Allowlisted actions pass the guard, and the normal admin path is unchanged."""

    @pytest.mark.parametrize(
        "path",
        ["/api/auth/profile", "/api/items", "/api/customers", "/api/donators/", "/api/blocks"],
    )
    def test_allowlisted_read_returns_200(self, client, demo_headers, path):
        """Core read paths work for the demo visitor."""
        response = client.get(path, headers=demo_headers)

        assert response.status_code == 200, response.get_json()

    def test_allowlisted_write_is_not_blocked_by_the_guard(self, client, demo_headers):
        """An allowlisted POST reaches the handler (here it fails validation, not authorisation)."""
        response = client.post("/api/items", headers=demo_headers, json={})

        assert response.status_code == 400
        assert response.get_json().get("error_code") != "demo.action_not_allowed"

    @pytest.mark.parametrize("method", ["GET", "PUT"])
    def test_calendar_clock_passes_the_guard_but_needs_the_demo_org(self, client, demo_headers, method):
        """The allowlist lets the call through; a demo role outside a demo org is refused by the route."""
        response = client.open(
            _CALENDAR_CLOCK_RULE, method=method, headers=demo_headers, json={"simulated_date": None}
        )

        assert response.status_code == 403
        assert response.get_json()["error_code"] == "calendar.demo_only"

    def test_admin_token_is_not_affected(self, client, admin_auth_headers):
        """Regression: a real org admin still reaches admin routes."""
        response = client.get("/api/auth/users", headers=admin_auth_headers)

        assert response.status_code == 200

    def test_invalid_token_still_gets_401_from_the_route(self, client):
        """The guard does not swallow authentication errors."""
        response = client.get("/api/auth/profile", headers={"Authorization": "Bearer not-a-jwt"})

        assert response.status_code == 401


class TestGuardRobustness:
    """The guard never turns a lookup failure into a 500 and skips non-user tokens."""

    def test_failing_principal_lookup_is_left_to_the_route(self, app, demo_headers, monkeypatch):
        """A raising lookup inside the guard returns None (no 500 from the hook); the route decides."""
        from app.core.shared.utils import demo_access, principal_lookup

        def _boom(claims):
            raise RuntimeError("lookup failed")

        monkeypatch.setattr(principal_lookup, "_lookup", _boom)

        with app.test_request_context("/api/exports/draws/2026", method="GET", headers=demo_headers):
            assert demo_access.enforce_demo_allowlist() is None

    def test_raising_get_current_user_is_caught(self, app, demo_headers, monkeypatch):
        """The principal read sits inside the guard's try, so it cannot escape as a 500."""
        from app.core.shared.utils import demo_access

        def _boom():
            raise RuntimeError("no principal")

        monkeypatch.setattr(demo_access, "get_current_user", _boom)

        with app.test_request_context("/api/exports/draws/2026", method="GET", headers=demo_headers):
            assert demo_access.enforce_demo_allowlist() is None

    def test_token_without_organization_skips_the_principal_lookup(self, client, monkeypatch):
        """Super-admin/customer tokens carry no organization_id: the guard does not load a principal."""
        from flask_jwt_extended import create_access_token

        from app.core.shared.utils import demo_access

        def _must_not_be_called():
            raise AssertionError("principal lookup ran for a token without organization_id")

        monkeypatch.setattr(demo_access, "get_current_user", _must_not_be_called)
        with client.application.app_context():
            token = create_access_token(identity="1", additional_claims={"principal_type": "customer_account"})

        response = client.get("/api/health", headers={"Authorization": f"Bearer {token}"})

        assert response.status_code == 200
