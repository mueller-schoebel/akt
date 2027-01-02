"""Helpers extracted from ``create_app()`` to keep the factory itself short.

Both functions are called exactly once, from ``app/__init__.py``'s
``create_app()`` — split out purely to keep that factory under the
project's 200-line-per-file convention, not because either is reused
elsewhere.
"""

from flask import Flask
from flask_restx import Api


def apply_proxy_fix(app: Flask, config_name: str) -> None:
    """Honour ``X-Forwarded-For`` only from the proxies listed in ``TRUSTED_PROXIES``.

    The headers are read only when the socket peer is a configured trusted
    proxy (``app/core/shared/utils/trusted_proxy.py``). In production an
    unset ``TRUSTED_PROXIES`` stops the start (fail closed, F-10 in #1013).

    Args:
        app: The Flask application instance.
        config_name: ``"production"`` makes ``TRUSTED_PROXIES`` mandatory.

    Raises:
        ValueError: In production when ``TRUSTED_PROXIES`` is not set.
    """
    from app.core.shared.utils.trusted_proxy import build_proxy_middleware

    app.wsgi_app = build_proxy_middleware(  # type: ignore[method-assign]
        app.wsgi_app,
        app.config.get("TRUSTED_PROXIES"),
        production=config_name == "production",
        logger=app.logger,
    )


def load_config(app: Flask, config_name: str) -> None:
    """Load the right Config subclass onto the app for the given environment.

    Args:
        app: The Flask application instance to configure.
        config_name: ``"production"``, ``"testing"`` or ``"development"``.

    Raises:
        ValueError: For any other name.
    """
    if config_name == "production":
        from app.core.config.config import ProductionConfig

        ProductionConfig.validate_required_env()
        app.config.from_object(ProductionConfig)
    elif config_name == "testing":
        from app.core.config.config import TestingConfig

        app.config.from_object(TestingConfig)
    elif config_name == "development":
        from app.core.config.config import DevelopmentConfig

        app.config.from_object(DevelopmentConfig)
    else:
        raise ValueError(
            f"Unknown FLASK_ENV {config_name!r}: use 'production', 'testing' or 'development'"
        )


def register_shared_models() -> None:
    """Import shared-schema models so SQLAlchemy/Alembic register their tables.

    Import-only side effect: these models otherwise are never imported by
    anything that runs before migrations do, so Alembic's autogenerate
    wouldn't see their tables.
    """
    from app.features.membership.auth.domain.user_permission_model import (  # noqa: F401
        UserPermission,
    )
    from app.features.membership.organization.domain.app_setting_model import (  # noqa: F401
        AppSetting,
    )
    from app.features.membership.organization.domain.organization_model import (  # noqa: F401
        Organization,
    )
    from app.features.membership.organization.domain.usage_event_model import (  # noqa: F401
        UsageEvent,
    )
    from app.features.membership.super_admin.domain.super_admin_model import (  # noqa: F401
        SuperAdmin,
    )


def register_org_only_models() -> None:
    """Import org-bind models that have no route module of their own.

    Every other org-bind model (DrawAssignment, Customer, ...) gets
    registered with SQLAlchemy as a side effect of register_namespaces()
    importing its route -> service -> model chain. NotificationLog
    (HAP-28) has no API surface at all — it's only ever touched by the
    background notification-trigger job, which itself is only imported
    inside register_background_jobs() and is skipped entirely under the
    "testing" config — so without this explicit import, its table would
    never be added to db.metadatas["org"] in tests (or by Alembic
    autogenerate, which also never runs the job).
    """
    from app.features.tombola.draw.domain.notification_log_model import (  # noqa: F401
        NotificationLog,
    )


def register_namespaces(api: Api) -> None:
    """Register every Flask-RESTX namespace with the API.

    Args:
        api: The application's Flask-RESTX ``Api`` instance.
    """
    from app.core.shared.main_routes import main_ns
    from app.core.shared.utils.auth_first_validation import (
        install_auth_first_validation,
    )
    from app.features.customer_portal.api.admin_routes import customer_portal_admin_ns
    from app.features.customer_portal.api.routes import customer_portal_ns
    from app.features.membership.auth.api.routes import auth_ns
    from app.features.membership.customer.api.routes import customer_ns
    from app.features.membership.customer_account.api.dsar_routes import (
        customer_account_admin_ns,
    )
    from app.features.membership.customer_account.api.push_routes import (
        push_subscription_ns,
    )
    from app.features.membership.customer_account.api.routes import (
        customer_account_ns,
    )
    from app.features.membership.donator.api.routes import donator_ns
    from app.features.membership.organization.api.dashboard_routes import dashboard_ns
    from app.features.membership.organization.api.demo_routes import demo_ns
    from app.features.membership.organization.api.metrics_routes import metrics_ns
    from app.features.membership.organization.api.org_feature_flag_routes import (
        org_feature_flag_ns,
    )
    from app.features.membership.organization.api.org_retention_routes import (
        org_retention_ns,
    )
    from app.features.membership.organization.api.retention_defaults_routes import (
        retention_defaults_ns,
    )
    from app.features.membership.organization.api.routes import organization_ns
    from app.features.membership.organization.api.self_service_routes import (
        organization_self_service_ns,
    )
    from app.features.membership.organization.api.settings_routes import settings_ns
    from app.features.system_health.api.routes import platform_clamav_ns, system_ns
    from app.features.tombola.donator_import.api.routes import donator_import_ns
    from app.features.tombola.draw.api.draw_assignment_routes import draw_assignment_ns
    from app.features.tombola.draw.api.draw_routes import draw_ns
    from app.features.tombola.export.api.routes import export_ns
    from app.features.tombola.item.api.block_routes import block_ns
    from app.features.tombola.item.api.item_routes import item_ns
    from app.features.tombola.year.api.delivery_method_routes import delivery_method_ns
    from app.features.tombola.year.api.year_metadata_routes import year_metadata_ns

    # AT-152 hardening: protected routes check the JWT before validating the body.
    install_auth_first_validation()

    api.add_namespace(main_ns, path="/api")
    api.add_namespace(auth_ns, path="/api/auth")
    api.add_namespace(customer_ns, path="/api/customers")
    api.add_namespace(customer_portal_ns, path="/api/public/customer-portal")
    api.add_namespace(customer_portal_admin_ns, path="/api/admin/customer-portal")
    api.add_namespace(
        customer_account_ns, path="/api/public/customer-portal/account"
    )
    api.add_namespace(
        push_subscription_ns, path="/api/public/customer-portal/account/push"
    )
    api.add_namespace(customer_account_admin_ns, path="/api/admin/customer-accounts")
    api.add_namespace(donator_ns, path="/api/donators")
    api.add_namespace(donator_import_ns, path="/api/donators/import")
    api.add_namespace(year_metadata_ns, path="/api")
    api.add_namespace(item_ns, path="/api/items")
    api.add_namespace(block_ns, path="/api/blocks")
    api.add_namespace(draw_ns, path="/api/draws")
    api.add_namespace(draw_assignment_ns, path="/api/draw-assignments")
    api.add_namespace(delivery_method_ns, path="/api/delivery-methods")
    api.add_namespace(export_ns, path="/api/exports")
    api.add_namespace(organization_ns, path="/api/admin/organizations")
    api.add_namespace(org_feature_flag_ns, path="/api/admin/organizations")
    api.add_namespace(organization_self_service_ns, path="/api/organizations/me")
    api.add_namespace(dashboard_ns, path="/api/dashboard")
    api.add_namespace(metrics_ns, path="/api/admin/metrics")
    api.add_namespace(settings_ns, path="/api/admin/settings")
    api.add_namespace(org_retention_ns, path="/api/admin/settings/org-retention-days")
    api.add_namespace(
        retention_defaults_ns, path="/api/admin/settings/retention-defaults"
    )
    api.add_namespace(demo_ns, path="/api/demo")
    api.add_namespace(system_ns, path="/api/system")
    api.add_namespace(platform_clamav_ns, path="/api/platform/clamav")


def seed_admin_and_register_cli(app: Flask, config_name: str | None) -> None:
    """Seed the default admin user and register CLI commands.

    Org-schema migrations are deliberately NOT run here. Unlike this
    in-factory admin seeding, ``migrate_all_org_schemas()`` runs real schema
    DDL for every existing organization — baking it into ``create_app()``
    would fire that DDL loop on every app construction (every WSGI worker
    process, ad-hoc CLI commands, ``flask shell``, and any test building the
    app directly), not just genuine startups. It is instead exposed as the
    explicit ``flask migrate-org-schemas`` CLI command (see
    ``app/core/cli/system_commands.py``) and invoked from the same startup
    scripts that already run ``flask db upgrade default@head`` (Makefile
    ``run``/``dev-backend`` target, CI, deploy pipeline) — mirroring how that
    command itself is a discrete step, not code inside this factory.

    Args:
        app: The Flask application instance.
        config_name: The active config name, passed through to
            ``seed_default_admin``/``register_standard_routes`` (only seeds
            in development/testing, never in production).
    """
    from app.core.cli.commands import register_commands
    from app.core.shared.utils.app_init_helpers import (
        register_standard_routes,
        seed_default_admin,
    )
    from scripts.seed import seed_command

    with app.app_context():
        seed_default_admin(config_name)

    register_standard_routes(app, config_name)
    register_commands(app)
    app.cli.add_command(seed_command)


