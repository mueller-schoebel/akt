"""Tests for ProductionConfig.validate_required_env (HAP-27 additions)."""

import pytest

from app.core.config.config import ProductionConfig

_REQUIRED_ENV = {
    "SECRET_KEY": "secret",
    "JWT_SECRET_KEY": "jwt-secret",
    "DATABASE_URL": "postgresql://user:pass@host/db",
    "VAPID_PUBLIC_KEY": "public-key",
    "VAPID_PRIVATE_KEY": "private-key",
    "CLAIM_SECRET_ENCRYPTION_KEY": "claim-secret-key",
}


class TestValidateRequiredEnv:
    """Test cases for ProductionConfig.validate_required_env."""

    def test_passes_when_every_required_var_and_cors_are_set(self, monkeypatch):
        """No error is raised when all required vars are present and CORS_ORIGINS is non-empty."""
        for key, value in _REQUIRED_ENV.items():
            monkeypatch.setenv(key, value)
        monkeypatch.setattr(ProductionConfig, "CORS_ORIGINS", ["https://example.com"])

        ProductionConfig.validate_required_env()

    def test_raises_when_vapid_public_key_is_missing(self, monkeypatch):
        """A missing VAPID_PUBLIC_KEY is reported by name."""
        for key, value in _REQUIRED_ENV.items():
            monkeypatch.setenv(key, value)
        monkeypatch.delenv("VAPID_PUBLIC_KEY", raising=False)
        monkeypatch.setattr(ProductionConfig, "CORS_ORIGINS", ["https://example.com"])

        with pytest.raises(ValueError, match="VAPID_PUBLIC_KEY"):
            ProductionConfig.validate_required_env()

    def test_raises_when_vapid_private_key_is_missing(self, monkeypatch):
        """A missing VAPID_PRIVATE_KEY is reported by name."""
        for key, value in _REQUIRED_ENV.items():
            monkeypatch.setenv(key, value)
        monkeypatch.delenv("VAPID_PRIVATE_KEY", raising=False)
        monkeypatch.setattr(ProductionConfig, "CORS_ORIGINS", ["https://example.com"])

        with pytest.raises(ValueError, match="VAPID_PRIVATE_KEY"):
            ProductionConfig.validate_required_env()

    def test_raises_when_claim_secret_encryption_key_is_missing(self, monkeypatch):
        """A missing CLAIM_SECRET_ENCRYPTION_KEY is reported by name."""
        for key, value in _REQUIRED_ENV.items():
            monkeypatch.setenv(key, value)
        monkeypatch.delenv("CLAIM_SECRET_ENCRYPTION_KEY", raising=False)
        monkeypatch.setattr(ProductionConfig, "CORS_ORIGINS", ["https://example.com"])

        with pytest.raises(ValueError, match="CLAIM_SECRET_ENCRYPTION_KEY"):
            ProductionConfig.validate_required_env()


class TestDevSecretDefaults:
    """The public dev fallbacks must never be reachable from the production config (#1141)."""

    SECRET_NAMES = ("SECRET_KEY", "JWT_SECRET_KEY", "CLAIM_SECRET_ENCRYPTION_KEY")

    @staticmethod
    def _load_config_module(monkeypatch, **env):
        """Execute a fresh copy of config.py with only the given secrets set and no .env."""
        import importlib.util
        import sys

        import dotenv

        from app.core.config import config

        for name in TestDevSecretDefaults.SECRET_NAMES:
            monkeypatch.delenv(name, raising=False)
        for name, value in env.items():
            monkeypatch.setenv(name, value)
        monkeypatch.setattr(dotenv, "load_dotenv", lambda *_args, **_kwargs: False)
        # Values are read at import time, so the defaults module has to be re-executed too.
        monkeypatch.delitem(sys.modules, "app.core.config.local_secret_defaults")
        spec = importlib.util.spec_from_file_location("config_without_env", config.__file__)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def test_production_has_no_fallback_secret(self, monkeypatch):
        """Without env vars the production config carries None, not a public default."""
        module = self._load_config_module(monkeypatch)

        for name in self.SECRET_NAMES:
            assert getattr(module.ProductionConfig, name) is None, name

    def test_development_and_testing_keep_working_without_env(self, monkeypatch):
        """Local development and the test suite still start without a .env."""
        module = self._load_config_module(monkeypatch)

        for config_class in (module.DevelopmentConfig, module.TestingConfig):
            for name in self.SECRET_NAMES:
                assert getattr(config_class, name), name

    def test_explicit_values_win_over_dev_fallbacks(self, monkeypatch):
        """JWT_SECRET_KEY follows an explicit SECRET_KEY in development, as before."""
        module = self._load_config_module(monkeypatch, SECRET_KEY="explicit")

        assert module.DevelopmentConfig.SECRET_KEY == "explicit"
        assert module.DevelopmentConfig.JWT_SECRET_KEY == "explicit"


class TestConnectionPoolHealth:
    """Idle pooled DB connections must be validated/recycled (AT-222)."""

    def test_default_bind_pings_and_recycles_connections(self):
        """The default engine pre-pings connections and recycles them periodically."""
        from app.core.config.config import Config

        assert Config.SQLALCHEMY_ENGINE_OPTIONS["pool_pre_ping"] is True
        assert Config.SQLALCHEMY_ENGINE_OPTIONS["pool_recycle"] > 0

    def test_org_bind_carries_the_same_options(self):
        """The "org" bind does not inherit ENGINE_OPTIONS, so it must carry them itself."""
        from app.core.config.config import Config

        org_bind = Config.SQLALCHEMY_BINDS["org"]

        assert org_bind["url"] == Config.SQLALCHEMY_DATABASE_URI
        assert org_bind["pool_pre_ping"] is True
        assert org_bind["pool_recycle"] == Config.SQLALCHEMY_ENGINE_OPTIONS["pool_recycle"]

    @pytest.mark.parametrize("config_name", ["Config", "DevelopmentConfig", "TestingConfig", "ProductionConfig"])
    def test_every_bind_hides_parameters(self, config_name):
        """Both binds carry the shared ``hide_parameters`` option."""
        from app.core.config import config

        config_class = getattr(config, config_name)

        assert config_class.SQLALCHEMY_ENGINE_OPTIONS["hide_parameters"] is True
        assert config_class.SQLALCHEMY_BINDS["org"]["hide_parameters"] is True


class TestAuthCookieConfig:
    """Refresh-token cookie hardening and token lifetimes (AT-285)."""

    def test_lifetimes_are_15_minutes_and_7_days(self):
        from datetime import timedelta

        from app.core.config.config import Config

        assert timedelta(minutes=15) == Config.JWT_ACCESS_TOKEN_EXPIRES
        assert timedelta(days=7) == Config.JWT_REFRESH_TOKEN_EXPIRES

    def test_csrf_protection_and_cookie_scope(self):
        from app.core.config.config import Config

        assert Config.JWT_COOKIE_CSRF_PROTECT is True
        assert Config.JWT_CSRF_IN_COOKIES is True
        assert Config.JWT_REFRESH_COOKIE_PATH == "/api/auth"
        assert Config.JWT_COOKIE_SAMESITE == "Strict"
        assert "cookies" in Config.JWT_TOKEN_LOCATION

    def test_production_cookie_is_secure(self):
        assert ProductionConfig.JWT_COOKIE_SECURE is True

    def test_development_cookie_is_not_secure_by_default(self):
        from app.core.config.config import DevelopmentConfig

        assert DevelopmentConfig.JWT_COOKIE_SECURE is False
