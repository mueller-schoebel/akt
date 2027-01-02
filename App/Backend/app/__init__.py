"""
Main Flask application module with JWT authentication and API documentation via Flask-RESTX.
"""

import os

__version__ = os.getenv("APP_VERSION", "1.0.0")

from typing import Any

from flask import Flask
from flask_cors import CORS
from flask_jwt_extended import JWTManager
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_migrate import Migrate
from flask_restx import Api
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.orm import DeclarativeBase

from app.core.config.babel import init_babel
from app.core.config.jwt_aware_api import JWTAwareApi


class _DeclarativeBase(DeclarativeBase):
    """Declarative base class for all application models supporting SQLAlchemy 2.0 type hints."""

    query: Any


# Initialize extensions.
#
# `Base` is aliased to `db.Model` (not kept as a standalone sibling class) because
# Flask-SQLAlchemy's `BindMixin` — the mechanism that reads a model's
# `__bind_key__` and routes its table into `db.metadatas[<bind_key>]` instead of
# the default metadata — only runs for classes in `db.Model`'s MRO. If `Base`
# were left as its own `DeclarativeBase` subclass (as it was previously), models
# inheriting from it would never pick up `__bind_key__`, silently landing in the
# default bind regardless of what they declare.
db = SQLAlchemy(model_class=_DeclarativeBase)
Base: type[Any] = db.Model
Base.query = db.session.query_property()
migrate: Migrate = Migrate()
jwt: JWTManager = JWTManager()

# In-memory rate limiter (AT-152 Task 5): fine for this project's scale — a
# small side project, not a scale concern — and deliberately NOT applied
# globally. It's scoped to exactly one route via its own `@limiter.limit(...)`
# decorator (see `app/features/membership/organization/api/demo_routes.py`):
# `POST /api/demo/start`, the first unauthenticated, state-changing, publicly
# reachable endpoint in this codebase (see Docs/documentation/specs/platform/demo-org.md
# §8). No `default_limits` are set here, so no other route is affected.
limiter: Limiter = Limiter(key_func=get_remote_address)

# Initialize Flask-RESTX API
api: Api = JWTAwareApi(
    version=__version__,
    title="Adventskalender Tombola API",
    description="API für Adventskalender Tombola System mit JWT Authentication",
    doc=False,
    authorizations={
        "jwt": {
            "type": "apiKey",
            "in": "header",
            "name": "Authorization",
            "description": 'Enter: Bearer YOUR_TOKEN_HERE (including the word "Bearer" and a space)',
        }
    },
    security="jwt",
)


def create_app(config_name: str | None = None) -> Flask:
    """Application factory pattern."""
    # INSTANCE_PATH lets deployments point instance data (donator logos, exports)
    # at a persistent volume; unset falls back to Flask's default (<Backend>/instance).
    app = Flask(__name__, instance_path=os.getenv("INSTANCE_PATH") or None)

    # Load configuration
    if config_name is None:
        config_name = os.getenv("FLASK_ENV", "development")

    from app.core.config.app_factory_helpers import load_config

    load_config(app, config_name)

    # Structured logging first, so all subsequent startup logging (trusted
    # proxies, admin seeding, migrations) is already structured.
    from app.core.config.logging import (
        configure_logging,
        register_request_logging_hooks,
    )

    configure_logging(app, config_name)
    register_request_logging_hooks(app)

    from app.core.config.app_factory_helpers import apply_proxy_fix

    apply_proxy_fix(app, config_name)

    # Prometheus /metrics endpoint (request rate/latency + business counters)
    from app.core.config.metrics import init_metrics

    init_metrics(app)

    # Initialize extensions
    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)
    limiter.init_app(app)
    init_babel(app)

    from app.core.shared.db.org_context import register_org_context_hooks

    register_org_context_hooks(app)

    # Import all models to ensure they are registered with SQLAlchemy
    # This is necessary for Alembic migrations to detect schema changes
    from app.core.config.app_factory_helpers import (
        register_org_only_models,
        register_shared_models,
    )

    register_shared_models()
    register_org_only_models()

    # Configure CORS with proper settings for preflight requests
    CORS(
        app,
        origins=app.config["CORS_ORIGINS"],
        supports_credentials=True,
        allow_headers=[
            "Content-Type",
            "Authorization",
            "X-Requested-With",
            "Accept",
            "Origin",
            # Double-submit CSRF header for the refresh-cookie endpoints (AT-285)
            "X-CSRF-TOKEN",
        ],
        methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    )

    # Initialize Flask-RESTX API with app
    api._doc = "/apidocs" if app.config.get("SWAGGER_ENABLED", False) else False
    api.init_app(app)

    # Register custom API error handlers
    from app.core.shared.utils import register_api_error_handlers

    register_api_error_handlers(api)

    # Flask-level handlers for missing routes, wrong methods and oversized bodies
    # (F-5): requests outside RESTX resources skip register_api_error_handlers, so
    # these use the same build_error_body to keep the body shape identical (AT-179).
    from app.core.shared.utils.errors import build_error_body
    from app.core.shared.utils.request_body_limit import register_413_handler

    register_413_handler(app)

    @app.errorhandler(404)
    def handle_flask_404(e):
        return build_error_body(
            {
                "error": "Not Found",
                "message": getattr(e, "description", None)
                or "The requested URL was not found on the server.",
                "error_code": "http_404",
            },
            404,
        )

    @app.errorhandler(405)
    def handle_flask_405(e):
        return build_error_body(
            {
                "error": "Method Not Allowed",
                "message": "The method is not allowed for the requested URL.",
                "error_code": "http_405",
            },
            405,
        )

    # JWT token blacklist check (delegated to shared auth utils)
    from app.core.shared.utils.auth import (
        check_if_token_revoked,
        register_jwt_error_handlers,
    )

    @jwt.token_in_blocklist_loader
    def check_token_revoked(jwt_header, jwt_payload):
        return check_if_token_revoked(jwt_header, jwt_payload)

    from app.core.shared.utils.principal_lookup import load_token_principal
    jwt.user_lookup_loader(load_token_principal)  # AT-348: re-check the principal's DB state per request

    register_jwt_error_handlers(jwt, app)

    from app.core.config.app_factory_helpers import (
        register_namespaces,
        seed_admin_and_register_cli,
    )
    from app.core.config.app_factory_jobs import register_background_jobs
    from app.features.audit_broker.api.routes import register_audit_broker

    register_namespaces(api)
    register_audit_broker(app)  # AT-310: only if AUDIT_BROKER_ENABLED

    # Create default admin user if not exists (after running migrations:
    # flask db upgrade default@head) and register CLI commands — see
    # seed_admin_and_register_cli's docstring for why org-schema migrations
    # deliberately aren't run here too.
    seed_admin_and_register_cli(app, config_name)

    # In-process scheduled jobs (AT-151 org retention, AT-152 demo-org expiry) —
    # see register_background_jobs's docstring for why this is guarded.
    register_background_jobs(app, config_name)

    return app


# For direct execution
if __name__ == "__main__":
    app = create_app()
    # Use secure default host binding (127.0.0.1) instead of potentially insecure HOST config
    host = app.config.get("HOST", "127.0.0.1")
    app.run(host=host, port=5000)
