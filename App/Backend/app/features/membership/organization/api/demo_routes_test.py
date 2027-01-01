"""Tests for POST /api/demo/start (AT-152 Task 5).

Exercises the one deliberately unauthenticated, state-changing route in
this codebase end-to-end against a real Postgres database: singleton
demo-org creation/reuse, the server-side feature toggle, and the
Flask-Limiter rate limit actually engaging (a real 429), not just being
present as an unused decorator.
"""

from datetime import UTC, datetime, timedelta

import pytest
from flask_jwt_extended import decode_token
from limits import parse_many
from sqlalchemy import text

from app import db, limiter
from app.core.config.demo_settings import DemoSettings
from app.core.shared.db.org_engine import dispose_org_engine, get_org_engine
from app.core.shared.utils.trusted_proxy import parse_trusted_proxies
from app.features.membership.auth.domain.user_model import User
from app.features.membership.organization.domain.app_setting_model import (
    AppSetting,
)
from app.features.membership.organization.domain.organization_model import (
    Organization,
)


def _cleanup_demo_org(app):
    """Drop the demo org's schema/engine and delete its rows, if one exists.

    Mirrors the established ``_cleanup()`` pattern in
    ``test_organization_service.py``/``test_demo_org_service.py``: the
    autouse ``cleanup_database`` fixture in ``conftest.py`` only truncates
    default-bind tables (``organizations``, ``users``, ...) — it never
    drops the real Postgres ``org_<uuid>`` schema created via
    ``OrganizationService.create_organization``, so every test that (via
    the route) provisions one must clean it up explicitly.
    """
    with app.app_context():
        organization = Organization.query.filter_by(is_demo=True).first()
        if organization is None:
            return
        schema_name = organization.schema_name
        organization_id = organization.id
        engine = get_org_engine(organization_id)
        with engine.connect() as conn:
            conn.execute(text(f"DROP SCHEMA IF EXISTS {schema_name} CASCADE"))
            conn.commit()
        dispose_org_engine(organization_id)
        User.query.filter_by(organization_id=organization_id).delete()
        db.session.delete(organization)
        db.session.commit()


@pytest.fixture(autouse=True)
def _reset_rate_limiter():
    """Reset Flask-Limiter's in-memory counters around each test in this file.

    The ``app`` fixture (``app/conftest.py``) is session-scoped, so the
    Limiter's in-memory storage persists across every test in the whole
    pytest session, not just this file — without an explicit reset, the
    "rate limit actually engages" test below would leak its exhausted
    counter into whichever test hits this route next (and an accidental
    leftover count from anywhere else could make this file's own tests
    flaky depending on run order). Resetting before AND after each test
    keeps this file's rate-limit assertions self-contained.
    """
    limiter.storage.reset()
    yield
    limiter.storage.reset()


@pytest.fixture(autouse=True)
def _deployment_demo_flag_on(app, monkeypatch):
    """Turn the deployment flag ``DEMO_ENABLED`` on for this file (default is off).

    The app fixture is session-scoped, so the override goes through
    ``monkeypatch`` and is restored after each test. The default-off behaviour
    itself is covered by the ``*_when_deployment_flag_off`` tests below.
    """
    monkeypatch.setitem(app.config, "DEMO_ENABLED", True)


class TestDemoStatus:
    """Test cases for GET /api/demo/status."""

    def test_returns_true_by_default_unauthenticated(self, client):
        """Reads the toggle with no Authorization header at all — this is the point."""
        response = client.get("/api/demo/status")

        assert response.status_code == 200
        assert response.get_json()["enabled"] is True

    def test_reports_disabled_when_deployment_flag_off(self, client, app, monkeypatch):
        """DEMO_ENABLED=false (the default) makes the public status false, whatever the AppSetting says."""
        monkeypatch.setitem(app.config, "DEMO_ENABLED", False)

        response = client.get("/api/demo/status")

        assert response.status_code == 200
        assert response.get_json()["enabled"] is False

    def test_reflects_the_toggle_once_disabled(self, client, app):
        """After Super-Admin disables the feature, the public status reflects it."""
        with app.app_context():
            AppSetting.set_bool("demo_feature_enabled", False)

        response = client.get("/api/demo/status")

        assert response.status_code == 200
        assert response.get_json()["enabled"] is False

        with app.app_context():
            AppSetting.set_bool("demo_feature_enabled", True)


class TestStartDemo:
    """Test cases for POST /api/demo/start."""

    def test_creates_demo_org_on_first_call(self, client, app):
        """First call creates and returns real tokens for a real, seeded demo org."""
        try:
            response = client.post("/api/demo/start")

            assert (
                response.status_code == 200
            ), f"Unexpected status {response.status_code}, response: {response.get_json()}"
            data = response.get_json()
            assert "access_token" in data
            assert "refresh_token" not in data
            # Demo sessions get no refresh cookie either (no silent renewal).
            assert not response.headers.getlist("Set-Cookie")
            assert "user" in data
            assert "demo_expires_at" in data
            # demo_expires_at must be UTC-marked (+00:00 or Z), not a naive
            # timestamp — otherwise a JS `new Date(...)` on the frontend
            # misparses it as local time (a real bug found during AT-152's
            # whole-branch review).
            assert data["demo_expires_at"].endswith("+00:00") or data[
                "demo_expires_at"
            ].endswith("Z")

            with app.app_context():
                organization = Organization.query.filter_by(is_demo=True).first()
                assert organization is not None
                assert organization.is_demo is True
                assert organization.deleted_at is None

                users = User.query.filter_by(
                    organization_id=organization.id
                ).all()
                assert len(users) == 1
                assert str(users[0].organization_id) == data["user"]["organization_id"]

                # Real, seeded sample data — not just "doesn't throw".
                engine = get_org_engine(organization.id)
                with engine.connect() as conn:
                    donator_count = conn.execute(
                        text("SELECT COUNT(*) FROM donators")
                    ).scalar()
                    customer_count = conn.execute(
                        text("SELECT COUNT(*) FROM customer")
                    ).scalar()
                assert donator_count == 10
                assert customer_count == 30

            # The returned access_token must actually work against a real
            # authenticated endpoint, not just be a well-formed-looking string.
            profile_response = client.get(
                "/api/auth/profile",
                headers={"Authorization": f"Bearer {data['access_token']}"},
            )
            assert profile_response.status_code == 200
            profile_data = profile_response.get_json()
            assert (
                profile_data["user"]["organization_id"]
                == data["user"]["organization_id"]
            )
        finally:
            _cleanup_demo_org(app)

    def test_demo_expires_at_reflects_configured_lifetime(self, client, app):
        """demo_expires_at must use the demo_org_lifetime_minutes AppSetting, not a hardcoded 1h (BUG-2, 2026-09-25 test protocol, AT-215)."""
        try:
            with app.app_context():
                AppSetting.set_int("demo_org_lifetime_minutes", 45)

            response = client.post("/api/demo/start")
            assert response.status_code == 200
            data = response.get_json()

            with app.app_context():
                organization = Organization.query.filter_by(is_demo=True).first()
                assert organization is not None
                created_at = organization.created_at.replace(tzinfo=UTC)

            expires_at = datetime.fromisoformat(data["demo_expires_at"])
            assert expires_at - created_at == timedelta(minutes=45)
        finally:
            with app.app_context():
                AppSetting.set_int("demo_org_lifetime_minutes", 60)
            _cleanup_demo_org(app)

    def test_reuses_existing_demo_org_on_subsequent_calls(self, client, app):
        """Two calls return tokens scoped to the SAME organization_id, no re-seed."""
        try:
            first = client.post("/api/demo/start")
            second = client.post("/api/demo/start")

            assert first.status_code == 200
            assert second.status_code == 200
            first_data = first.get_json()
            second_data = second.get_json()

            assert (
                first_data["user"]["organization_id"]
                == second_data["user"]["organization_id"]
            )

            with app.app_context():
                demo_orgs = Organization.query.filter_by(is_demo=True).all()
                assert len(demo_orgs) == 1

                # Not re-seeded (counts unchanged, not doubled).
                engine = get_org_engine(demo_orgs[0].id)
                with engine.connect() as conn:
                    donator_count = conn.execute(
                        text("SELECT COUNT(*) FROM donators")
                    ).scalar()
                assert donator_count == 10
        finally:
            _cleanup_demo_org(app)

    def test_returns_error_when_feature_disabled(self, client, app):
        """Toggled off: rejected server-side, and NO org is created at all."""
        with app.app_context():
            AppSetting.set_bool("demo_feature_enabled", False)
            assert Organization.query.filter_by(is_demo=True).count() == 0

        response = client.post("/api/demo/start")

        assert response.status_code == 403
        assert response.get_json()["error_code"] == "demo.feature_disabled"

        with app.app_context():
            # Proves the toggle check genuinely happens before any org
            # lookup/creation, not after.
            assert Organization.query.filter_by(is_demo=True).count() == 0

    def test_rate_limit_kicks_in_after_repeated_calls(self, client, app):
        """More calls than the configured "10 per minute" limit get a 429."""
        try:
            statuses = [
                client.post("/api/demo/start").status_code for _ in range(15)
            ]

            assert statuses[:10] == [200] * 10
            assert all(status == 429 for status in statuses[10:])
        finally:
            _cleanup_demo_org(app)

    def test_returns_403_when_deployment_flag_off_even_if_setting_on(self, client, app, monkeypatch):
        """Default deployment (DEMO_ENABLED unset): 403, and no org is created, whatever the AppSetting says."""
        monkeypatch.setitem(app.config, "DEMO_ENABLED", False)
        with app.app_context():
            AppSetting.set_bool("demo_feature_enabled", True)
            assert Organization.query.filter_by(is_demo=True).count() == 0

        response = client.post("/api/demo/start")

        assert response.status_code == 403
        assert response.get_json()["error_code"] == "demo.feature_disabled"
        with app.app_context():
            assert Organization.query.filter_by(is_demo=True).count() == 0

    def test_demo_token_is_not_admin_and_gets_no_refresh_token(self, client, app):
        """The visitor principal has role ``demo`` (never ``admin``) and its access token expires within 15 minutes."""
        try:
            response = client.post("/api/demo/start")
            assert response.status_code == 200
            data = response.get_json()

            assert data["user"]["role"] == "demo"
            with app.app_context():
                organization = Organization.query.filter_by(is_demo=True).first()
                roles = {u.role for u in User.query.filter_by(organization_id=organization.id)}
            assert roles == {"demo"}

            with app.app_context():
                token = decode_token(data["access_token"])
            assert token["exp"] - token["iat"] <= 15 * 60
        finally:
            _cleanup_demo_org(app)

    def test_legacy_admin_row_is_demoted_and_its_tokens_revoked(self, client, app):
        """A demo org created before the hardening has an admin row; the next start demotes it and kills its tokens."""
        try:
            first = client.post("/api/demo/start")
            assert first.status_code == 200
            old_token = first.get_json()["access_token"]
            with app.app_context():
                organization = Organization.query.filter_by(is_demo=True).first()
                organization_id = organization.id
                user = User.query.filter_by(organization_id=organization_id).one()
                user.role = "admin"
                db.session.commit()

            second = client.post("/api/demo/start")

            assert second.status_code == 200
            assert second.get_json()["user"]["role"] == "demo"
            with app.app_context():
                assert User.query.filter_by(organization_id=organization_id).one().role == "demo"
            # The token issued while the row was still admin is now stale (token_version bumped).
            stale = client.get("/api/auth/profile", headers={"Authorization": f"Bearer {old_token}"})
            assert stale.status_code == 401
        finally:
            _cleanup_demo_org(app)

    def test_rate_limit_uses_forwarded_client_ip_only_for_trusted_proxy(self, client, app, monkeypatch):
        """Behind a trusted proxy, X-Forwarded-For separates buckets. From an untrusted peer it does not."""
        monkeypatch.setitem(app.config, "DEMO_START_RATE_GLOBAL", "1000 per hour")
        try:
            # Trusted: the proxy (test client peer 127.0.0.1) is listed, so each forwarded client gets its own 10/min.
            monkeypatch.setattr(app.wsgi_app, "networks", parse_trusted_proxies("127.0.0.1"))
            for i in range(10):
                assert client.post("/api/demo/start", headers={"X-Forwarded-For": f"203.0.113.{i}"}).status_code == 200
            assert client.post("/api/demo/start", headers={"X-Forwarded-For": "198.51.100.7"}).status_code == 200

            limiter.storage.reset()
            # Untrusted: the peer is not a proxy, so a rotating X-Forwarded-For is ignored and the 11th call is limited.
            monkeypatch.setattr(app.wsgi_app, "networks", parse_trusted_proxies(""))
            statuses = [
                client.post("/api/demo/start", headers={"X-Forwarded-For": f"203.0.113.{i}"}).status_code
                for i in range(11)
            ]
            assert statuses[:10] == [200] * 10
            assert statuses[10] == 429
        finally:
            _cleanup_demo_org(app)

    def test_start_is_logged_with_client_ip_org_and_outcome(self, client, app, caplog):
        """G: every successful start logs the client IP, the org id and the outcome, and no token."""
        caplog.set_level("INFO")
        try:
            response = client.post("/api/demo/start", headers={"X-Forwarded-For": "203.0.113.50"})
            assert response.status_code == 200
            token = response.get_json()["access_token"]

            started = [r for r in caplog.records if getattr(r, "event", None) == "demo.start"]
            assert len(started) == 1
            assert started[0].client_ip == "127.0.0.1"  # untrusted peer: the spoofed XFF is ignored
            assert started[0].outcome == "ok"
            assert started[0].org_id
            assert token not in caplog.text
        finally:
            _cleanup_demo_org(app)

    def test_rejected_start_is_logged_with_outcome_disabled(self, client, app, monkeypatch, caplog):
        caplog.set_level("INFO")
        monkeypatch.setitem(app.config, "DEMO_ENABLED", False)

        response = client.post("/api/demo/start")

        assert response.status_code == 403
        rejected = [r for r in caplog.records if getattr(r, "event", None) == "demo.start_rejected"]
        assert len(rejected) == 1
        assert rejected[0].outcome == "disabled"
        assert rejected[0].client_ip == "127.0.0.1"

    def test_global_cap_applies_across_client_ips(self, client, app, monkeypatch):
        """The shared hourly bucket limits all callers together, whatever their IP."""
        monkeypatch.setitem(app.config, "DEMO_START_RATE_GLOBAL", "3 per hour")
        monkeypatch.setitem(app.config, "DEMO_START_RATE_PER_IP", "100 per minute")
        monkeypatch.setattr(app.wsgi_app, "networks", parse_trusted_proxies("127.0.0.1"))
        try:
            statuses = [
                client.post("/api/demo/start", headers={"X-Forwarded-For": f"198.51.100.{i}"}).status_code
                for i in range(4)
            ]
            assert statuses == [200, 200, 200, 429]
        finally:
            _cleanup_demo_org(app)

    def test_client_budget_is_independent_of_the_shared_budget(self, client, app, monkeypatch):
        """Only successful starts count globally, so a client over its own budget leaves the rest to others."""
        monkeypatch.setitem(app.config, "DEMO_START_RATE_PER_IP", "1000 per minute;3 per hour")
        monkeypatch.setitem(app.config, "DEMO_START_RATE_GLOBAL", "5 per hour")
        monkeypatch.setattr(app.wsgi_app, "networks", parse_trusted_proxies("127.0.0.1"))
        try:
            first_client = [
                client.post("/api/demo/start", headers={"X-Forwarded-For": "198.51.100.1"}).status_code
                for _ in range(20)
            ]
            assert first_client == [200] * 3 + [429] * 17
            other = client.post("/api/demo/start", headers={"X-Forwarded-For": "198.51.100.2"})
            assert other.status_code == 200
        finally:
            _cleanup_demo_org(app)

    def test_rejected_starts_do_not_use_the_shared_budget(self, client, app, monkeypatch):
        """Starts refused while the feature is off do not count against the global limit."""
        monkeypatch.setitem(app.config, "DEMO_START_RATE_PER_IP", "1000 per minute")
        monkeypatch.setitem(app.config, "DEMO_START_RATE_GLOBAL", "2 per hour")
        try:
            monkeypatch.setitem(app.config, "DEMO_ENABLED", False)
            assert [client.post("/api/demo/start").status_code for _ in range(4)] == [403] * 4
            monkeypatch.setitem(app.config, "DEMO_ENABLED", True)
            assert client.post("/api/demo/start").status_code == 200
        finally:
            _cleanup_demo_org(app)

    def test_ipv6_clients_are_limited_per_network(self, client, app, monkeypatch):
        """Addresses of one IPv6 /64 share a client budget."""
        monkeypatch.setitem(app.config, "DEMO_START_RATE_PER_IP", "2 per hour")
        monkeypatch.setattr(app.wsgi_app, "networks", parse_trusted_proxies("127.0.0.1"))
        try:
            statuses = [
                client.post("/api/demo/start", headers={"X-Forwarded-For": f"2001:db8:1:2::{i}"}).status_code
                for i in range(1, 4)
            ]
            assert statuses == [200, 200, 429]
        finally:
            _cleanup_demo_org(app)

    def test_default_client_budget_is_a_small_share_of_the_shared_budget(self):
        """The default hourly limit per client is at most a tenth of the default global limit."""

        def hourly(value):
            return [limit.amount for limit in parse_many(value) if limit.get_expiry() == 3600]

        per_client = hourly(DemoSettings.DEMO_START_RATE_PER_IP)
        shared = hourly(DemoSettings.DEMO_START_RATE_GLOBAL)
        assert per_client and shared
        assert min(per_client) * 10 <= min(shared)
