"""Helper functions for application factory initialization."""

import os
from typing import Any

from flask import Flask, current_app
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, OperationalError, ProgrammingError

from app import db
from app.core.config.constants import (
    LOG_EVENT_ADMIN_SEED_CREATED,
    LOG_EVENT_ADMIN_SEED_FAILED,
    LOG_EVENT_ADMIN_SEED_SKIPPED,
    LOG_EVENT_HEALTH_CHECK_FAILED,
)
from app.core.shared.db.org_migrations import apply_org_migrations


def register_standard_routes(app: Flask, config_name: str | None) -> None:
    """Register index and health routes on the Flask app."""

    @app.route("/")
    def index():
        """Root endpoint."""
        from app import __version__

        docs_url = "/apidocs" if app.config.get("SWAGGER_ENABLED", False) else None
        return {
            "message": "Adventskalender Tombola API",
            "version": __version__,
            "docs": docs_url,
        }

    @app.route("/health")
    def health():
        """Health check endpoint verifying database connectivity."""
        status: dict[str, Any] = {
            "status": "healthy",
            "environment": config_name,
            "checks": {"database": "connected"},
        }
        try:
            db.session.execute(text("SELECT 1"))
        except Exception as e:  # noqa: BLE001
            app.logger.exception(
                "Health check failed - Database error",
                extra={"event": LOG_EVENT_HEALTH_CHECK_FAILED},
            )
            status["status"] = "unhealthy"
            status["checks"]["database"] = f"error: {str(e)}"
            return status, 503

        return status, 200


def seed_default_admin(config_name: str | None) -> None:
    """Seed the default admin user if tables exist and not in production."""
    if config_name == "production":
        return

    from app.features.membership.auth.domain.user_model import User
    from app.features.membership.auth.domain.user_service import UserService
    from app.features.membership.organization.domain.organization_model import (
        Organization,
    )

    try:
        admin = User.query.filter_by(username="admin").first()
        if not admin:
            admin_password = os.getenv("ADMIN_PASSWORD")
            if not admin_password:
                current_app.logger.warning(
                    "WARNUNG: ADMIN_PASSWORD Umgebungsvariable nicht gesetzt. "
                    "Kein Default-Admin wird erstellt.",
                    extra={"event": LOG_EVENT_ADMIN_SEED_SKIPPED},
                )
            else:
                try:
                    default_org = Organization.get_or_create_default()
                    UserService.create_user(
                        username="admin",
                        email="default-admin@example.com",
                        password=admin_password,
                        role="admin",
                        organization_id=default_org.id,
                    )
                    current_app.logger.info(
                        "Default admin user created: admin",
                        extra={"event": LOG_EVENT_ADMIN_SEED_CREATED},
                    )
                except ValueError:
                    current_app.logger.exception(
                        "Could not create admin user",
                        extra={"event": LOG_EVENT_ADMIN_SEED_FAILED},
                    )
    except (IntegrityError, OperationalError, ProgrammingError):
        # Tables don't exist yet or other database error - skip admin creation.
        # Roll back so the session isn't left in Postgres's "aborted, commands
        # ignored until end of transaction block" state for whatever runs next
        # in this same app context (e.g. migrate_all_org_schemas()).
        db.session.rollback()


def migrate_all_org_schemas() -> None:
    """Apply pending org-bind migrations to every existing organization's schema.

    Safe to call before the default bind's own tables exist yet (e.g. a brand
    new environment's very first ``flask db upgrade``, which itself bootstraps
    the app via this same startup path): the ``organizations`` table not
    existing yet is treated as "no organizations to migrate" rather than an
    error, mirroring ``seed_default_admin``'s handling of the same scenario.
    """
    from app.features.membership.organization.domain.organization_model import (
        Organization,
    )

    try:
        organizations = Organization.query.all()
    except (IntegrityError, OperationalError, ProgrammingError):
        # The organizations table doesn't exist yet (e.g. default-bind
        # migrations haven't run yet) - nothing to migrate. Roll back so the
        # session isn't left in Postgres's "aborted, commands ignored until
        # end of transaction block" state for whatever runs next.
        db.session.rollback()
        return

    for organization in organizations:
        apply_org_migrations(organization.id)
