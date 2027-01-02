"""Configuration module for the Flask application."""

import os
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv

from app.core.config import auth_session_settings as settings_mixins
from app.core.config.constants import (
    DB_HIDE_PARAMETERS,
    DB_POOL_PRE_PING,
    DB_POOL_RECYCLE_SECONDS,
)
from app.core.config.db_lock_settings import DbLockSettings
from app.core.config.demo_settings import DemoSettings
from app.core.config.error_response_settings import ErrorResponseSettings
from app.core.config.local_secret_defaults import LocalSecretDefaults
from app.core.config.request_limit_settings import RequestLimitSettings
from app.core.config.retention_settings import RetentionSettings

# Load .env from Backend directory
backend_dir = Path(__file__).resolve().parent.parent.parent.parent
dotenv_path = backend_dir / ".env"
load_dotenv(dotenv_path=dotenv_path)


class Config(settings_mixins.AuthSessionSettings, settings_mixins.AuditBrokerSettings, DemoSettings, RequestLimitSettings, ErrorResponseSettings, DbLockSettings, RetentionSettings):
    """Base configuration."""

    # Secrets have no fallback here: production inherits this class (see LocalSecretDefaults).
    SECRET_KEY: str | None = os.getenv("SECRET_KEY")
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL", "sqlite:///adventskalender.db")
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Base URL of the customer-facing PWA, used to build claim-QR-code URLs
    # for the print-shop export (HAP-25) — e.g. f"{PUBLIC_APP_BASE_URL}/kunde/<org_slug>/claim/<secret>".
    # Defaults to the CustomerPWA's own Vite dev server port (App/CustomerPWA/vite.config.ts).
    PUBLIC_APP_BASE_URL = os.getenv("PUBLIC_APP_BASE_URL", "http://localhost:5174")

    # ClamAV daemon for donator-logo virus scanning (AT-159). In Docker,
    # this is the `clamav` compose service; for `make dev-backend` (host
    # process, no compose), run `docker compose up -d clamav` from App/ and
    # this default (localhost:3310) reaches it via the published port —
    # add one to docker-compose.yml's clamav service if that's not already
    # exposed on the host.
    CLAMAV_HOST = os.getenv("CLAMAV_HOST", "localhost")
    CLAMAV_PORT = int(os.getenv("CLAMAV_PORT", "3310"))
    # Docker Engine API reached through the `docker-proxy` compose service
    # (a docker-socket-proxy that only allows container start/restart/inspect),
    # used by the Super Admin "start ClamAV" action. Empty (the default for
    # `make dev-backend`) disables container control; status then degrades to a
    # plain clamd PING.
    DOCKER_PROXY_URL = os.getenv("DOCKER_PROXY_URL", "")
    CLAMAV_CONTAINER_NAME = os.getenv("CLAMAV_CONTAINER_NAME", "advent-clamav")

    # "org" bind: business models (Item, Customer, Donator, Draw*, Block,
    # YearMetadata) live here. This fallback points at the SAME
    # database as the default bind, purely so db.create_all()/db.drop_all()
    # and existing business-logic tests keep working unchanged. Real
    # per-organization routing never goes through this bind — it uses
    # app/core/shared/db/org_engine.py's dedicated per-org Engine/Session
    # factory instead (see Docs/documentation/specs/platform/multi-org/multi-org-db-model.md).
    #
    # NOTE: this is a plain class attribute, not a @property — Flask's
    # app.config.from_object() reads attributes off the config *class*
    # (not an instance), and accessing a @property through the class itself
    # returns the property descriptor object, not the evaluated value.
    # Subclasses that override SQLALCHEMY_DATABASE_URI (e.g. TestingConfig)
    # must redeclare SQLALCHEMY_BINDS themselves so it derives from their
    # own URI.
    #
    # Keep idle pooled connections healthy (see constants.DB_POOL_PRE_PING).
    # SQLALCHEMY_ENGINE_OPTIONS only applies to the default bind — a bind given
    # as a bare URL string does not inherit it, so "org" carries the options
    # itself ({"url": ..., **engine kwargs}).
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": DB_POOL_PRE_PING,
        "pool_recycle": DB_POOL_RECYCLE_SECONDS,
        "hide_parameters": DB_HIDE_PARAMETERS,
    }
    SQLALCHEMY_BINDS = {"org": {"url": SQLALCHEMY_DATABASE_URI, **SQLALCHEMY_ENGINE_OPTIONS}}

    # JWT Configuration
    JWT_SECRET_KEY: str | None = os.getenv("JWT_SECRET_KEY")
    # AT-285: short-lived in-memory access token; refresh token = HttpOnly
    # cookie, rotated on use. Customer-portal tokens: constants.CUSTOMER_*.
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(minutes=15)
    JWT_REFRESH_TOKEN_EXPIRES = timedelta(days=7)
    JWT_TOKEN_LOCATION = ["headers", "cookies"]
    JWT_HEADER_NAME = "Authorization"
    JWT_HEADER_TYPE = "Bearer"
    # Only the refresh token is a cookie -> CSRF double-submit applies there
    # (`csrf_refresh_token` cookie + `X-CSRF-TOKEN` header); header tokens are not CSRF-able.
    JWT_COOKIE_CSRF_PROTECT = True
    JWT_CSRF_IN_COOKIES = True
    JWT_REFRESH_COOKIE_PATH = "/api/auth"
    JWT_SESSION_COOKIE = False  # persistent: Max-Age = refresh lifetime
    JWT_REFRESH_CSRF_COOKIE_PATH = "/"  # JS must read it from any page path
    # Strict: API and SPA are same-site (same origin behind Caddy; localhost:5173 -> :5000 in dev).
    JWT_COOKIE_SAMESITE = os.getenv("AUTH_COOKIE_SAMESITE", "Strict")
    # `Secure` unless disabled for plain-http local dev (Development/Testing configs).
    JWT_COOKIE_SECURE = os.getenv("AUTH_COOKIE_SECURE", "true").lower() != "false"

    # CORS Configuration (strictly from environment/.env)
    _cors_origins_raw = os.getenv("CORS_ORIGINS", "")
    CORS_ORIGINS = [
        origin.strip().strip("'\"").rstrip("/")
        for origin in _cors_origins_raw.split(",")
        if origin.strip()
    ]

    # Flask run host configuration
    HOST = os.getenv("FLASK_HOST", "127.0.0.1")

    # Swagger Configuration
    SWAGGER_ENABLED = True

    # Registration Configuration
    REGISTRATION_ENABLED = True

    # Web Push (HAP-27): VAPID key pair identifying this server to push
    # services. Only the public key is ever sent to a client (to authorize
    # PushManager.subscribe()); the private key is unused until HAP-28 wires
    # up actual push sending, but must be generated and stored now — the
    # public key can't change without invalidating every existing
    # subscription. Generate a pair with
    # `python -c "from app.core.shared.utils.vapid import generate_vapid_keypair; print(generate_vapid_keypair())"`.
    VAPID_PUBLIC_KEY = os.getenv("VAPID_PUBLIC_KEY", "")
    VAPID_PRIVATE_KEY = os.getenv("VAPID_PRIVATE_KEY", "")
    VAPID_CLAIMS_EMAIL = os.getenv("VAPID_CLAIMS_EMAIL", "admin@example.com")

    # Push send time (HAP-43): both the "you won" and the "new door open"
    # notification go out once the organization's local clock reaches this
    # hour — never in the middle of the night right after the day changes.
    # Checked as "at or after", so a missed tick (restart, outage) catches up
    # later that day and a live demo's date slider still pushes promptly.
    NOTIFICATION_SEND_HOUR = int(os.getenv("NOTIFICATION_SEND_HOUR", "9"))
    NOTIFICATION_TIMEZONE = os.getenv("NOTIFICATION_TIMEZONE", "Europe/Berlin")

    # Encrypts WinningNumber.claim_secret at rest (HAP-22 follow-up): a DB
    # dump alone must not hand out every unclaimed ticket's secret. Must be
    # stored outside the database for that guarantee to mean anything.
    # Generate one with
    # `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`.
    CLAIM_SECRET_ENCRYPTION_KEY: str | None = os.getenv("CLAIM_SECRET_ENCRYPTION_KEY")

    # Logging Configuration
    # LOG_LEVEL: standard Python logging level name (DEBUG/INFO/WARNING/ERROR).
    # LOG_FORMAT: "json" (default, for log aggregation) or "console" (plain text for local dev).
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
    LOG_FORMAT = os.getenv("LOG_FORMAT", "json")
    CLIENT_IP_LOG_DIR = os.getenv("CLIENT_IP_LOG_DIR", "")  # see core/shared/utils/client_ip_log.py
    SECURITY_EVENT_LOG = os.getenv("SECURITY_EVENT_LOG", "").strip().lower() == "true"  # same module


class DevelopmentConfig(LocalSecretDefaults, Config):
    """Development configuration."""

    DEBUG = True
    SWAGGER_ENABLED = True
    LOG_FORMAT = os.getenv("LOG_FORMAT", "console")
    # Local dev runs over plain http (Safari rejects Secure cookies there).
    JWT_COOKIE_SECURE = os.getenv("AUTH_COOKIE_SECURE", "false").lower() == "true"


class ProductionConfig(Config):
    """Production configuration."""

    DEBUG = False
    SWAGGER_ENABLED = False  # Swagger UI deaktiviert in Produktion
    REGISTRATION_ENABLED = False  # Registrierung in Produktion deaktiviert

    @classmethod
    def validate_required_env(cls):
        """Fail fast for required production-only environment variables."""
        missing = []

        if not os.getenv("SECRET_KEY"):
            missing.append("SECRET_KEY")
        if not os.getenv("JWT_SECRET_KEY"):
            missing.append("JWT_SECRET_KEY")
        if not os.getenv("DATABASE_URL"):
            missing.append("DATABASE_URL")
        if not cls.CORS_ORIGINS:
            missing.append("CORS_ORIGINS")
        if not os.getenv("VAPID_PUBLIC_KEY"):
            missing.append("VAPID_PUBLIC_KEY")
        if not os.getenv("VAPID_PRIVATE_KEY"):
            missing.append("VAPID_PRIVATE_KEY")
        if not os.getenv("CLAIM_SECRET_ENCRYPTION_KEY"):
            missing.append("CLAIM_SECRET_ENCRYPTION_KEY")

        if missing:
            raise ValueError(
                f"Missing required production environment variables: {', '.join(missing)}"
            )


class TestingConfig(LocalSecretDefaults, Config):
    """Testing configuration."""

    TESTING = True
    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL", "postgresql://tombola@localhost:5432/tombola_test"
    )
    SQLALCHEMY_BINDS = {"org": {"url": SQLALCHEMY_DATABASE_URI, **Config.SQLALCHEMY_ENGINE_OPTIONS}}
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(minutes=5)
    JWT_COOKIE_SECURE = False
    JWT_DECODE_LEEWAY = 5  # tests only (#96): the host clock may step backwards; production has none
    AUDIT_BROKER_ENABLED = True  # routes still answer 404 without the DB marker
    RETENTION_EXECUTE = False  # a local .env must not make the tests anonymize
    SWAGGER_ENABLED = False
