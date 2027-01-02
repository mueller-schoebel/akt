"""Tests for the app factory's reverse-proxy handling (create_app in app/__init__.py)."""

import json

import pytest

from app import create_app
from app.core.config.config import DevelopmentConfig, ProductionConfig
from app.core.shared.utils.trusted_proxy import TrustedProxyFix


@pytest.fixture
def production_env(monkeypatch):
    """Provide the env a production boot needs and skip its DB-touching startup steps."""
    for var, value in {
        "SECRET_KEY": "test-secret",
        "JWT_SECRET_KEY": "test-jwt-secret",
        "DATABASE_URL": "sqlite:///:memory:",
        "VAPID_PUBLIC_KEY": "test-vapid-public",
        "VAPID_PRIVATE_KEY": "test-vapid-private",
        "CLAIM_SECRET_ENCRYPTION_KEY": "test-claim-secret-encryption-key",
    }.items():
        monkeypatch.setenv(var, value)
    # CORS_ORIGINS is evaluated once at class-body/import time (see
    # config.py), so a plain setenv here is too late — must patch the
    # already-computed class attribute directly, like config_test.py does.
    monkeypatch.setattr(ProductionConfig, "CORS_ORIGINS", ["https://example.com"])
    # Skip the DB-touching startup steps — these tests only care about
    # the WSGI middleware stack create_app assembles, not a full boot.
    monkeypatch.setattr(
        "app.core.config.app_factory_helpers.seed_admin_and_register_cli",
        lambda app, config_name: None,
    )
    monkeypatch.setattr(
        "app.core.config.app_factory_jobs.register_background_jobs",
        lambda app, config_name: None,
    )
    return monkeypatch


class TestProxyFix:
    """Test cases for the trusted-proxy middleware per environment."""

    @pytest.mark.parametrize(
        ("trusted_proxies", "expected_networks"),
        [("", []), ("172.31.250.0/28", ["172.31.250.0/28"])],
        ids=["empty-trust-nobody", "subnet"],
    )
    def test_production_trusts_only_the_configured_networks(
        self, production_env, trusted_proxies, expected_networks
    ):
        """Production: a set value trusts only those networks, an explicitly empty one nobody."""
        production_env.setattr(ProductionConfig, "TRUSTED_PROXIES", trusted_proxies)

        app = create_app("production")

        assert isinstance(app.wsgi_app, TrustedProxyFix)
        assert [str(n) for n in app.wsgi_app.networks] == expected_networks

    def test_empty_trusted_proxies_reach_the_security_event_files(self, production_env, tmp_path):
        """The startup warning is logged after the structured logging is set up."""
        for name, value in {"TRUSTED_PROXIES": "", "CLIENT_IP_LOG_DIR": str(tmp_path), "SECURITY_EVENT_LOG": True}.items():
            production_env.setattr(ProductionConfig, name, value)

        create_app("production")

        [path] = tmp_path.glob("security-*.jsonl")
        line = json.loads(path.read_text().splitlines()[0])
        assert (line["event"], line["environment"]) == ("config.trusted_proxies_unset", "production")

    def test_production_without_trusted_proxies_refuses_to_start(self, production_env):
        """F-10 (#1013): unset in production fails closed instead of trusting any peer's X-Forwarded-For."""
        production_env.setattr(ProductionConfig, "TRUSTED_PROXIES", None)

        with pytest.raises(ValueError, match="TRUSTED_PROXIES"):
            create_app("production")

    def test_testing_trusts_no_proxy_by_default(self):
        """Tests/local dev have no trusted proxy unless TRUSTED_PROXIES says so."""
        app = create_app("testing")

        assert isinstance(app.wsgi_app, TrustedProxyFix)
        assert app.wsgi_app.networks == []


class TestEnvironmentName:
    """FLASK_ENV selects the config; only the documented names are accepted."""

    @pytest.mark.parametrize("name", ["prod", "Production", "production ", "staging", ""])
    def test_unknown_name_refuses_to_start(self, monkeypatch, name):
        """A typo must stop the start instead of loading the development config."""
        monkeypatch.setenv("FLASK_ENV", name)

        with pytest.raises(ValueError, match="FLASK_ENV"):
            create_app()

    def test_unknown_explicit_name_refuses_to_start(self):
        """app.py passes the name as an argument; that path is checked as well."""
        with pytest.raises(ValueError, match="FLASK_ENV"):
            create_app("integration")

    @pytest.mark.parametrize("name", [None, "development"], ids=["unset", "development"])
    def test_local_development_still_starts(self, production_env, name):
        """An unset FLASK_ENV keeps meaning development, so local setups need no change."""
        if name is None:
            production_env.delenv("FLASK_ENV", raising=False)
        else:
            production_env.setenv("FLASK_ENV", name)

        app = create_app()

        assert app.config["DEBUG"] is DevelopmentConfig.DEBUG
        assert app.config["TESTING"] is False
