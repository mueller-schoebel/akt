"""CLI system and helper commands."""

import os

import click
from flask.cli import with_appcontext
from sqlalchemy.exc import IntegrityError, OperationalError

from app.core.shared.utils.app_init_helpers import migrate_all_org_schemas


def require_confirmation(operation, target=None):
    """Require explicit confirmation for dangerous operations."""
    if target:
        message = f'This operation will {operation} for "{target}". Are you sure?'
    else:
        message = f"This operation will {operation}. Are you sure?"

    if not click.confirm(click.style(message, fg="red", bold=True)):
        click.echo("Operation cancelled.")
        return False
    return True


def check_environment():
    """Check if we're in a safe environment for dangerous operations."""
    env = os.getenv("FLASK_ENV", "development")
    if env == "production":
        click.echo(
            click.style(
                "WARNING: You are running this operation in PRODUCTION!",
                fg="red",
                bold=True,
            ),
            err=True,
        )
        if not click.confirm("Are you absolutely sure you want to do this?"):
            click.echo("Operation in production cancelled.")
            return False
    return True


@click.command("security-check")
@with_appcontext
def security_check_command():
    """Perform security checks on environment configuration."""
    click.echo(
        click.style(
            "🔒 Security Check for AdventskalenderTombola", fg="cyan", bold=True
        )
    )
    click.echo("")

    issues_found = 0

    env = os.getenv("FLASK_ENV", "development")
    if env == "production":
        click.echo(click.style("✓ Production Environment detected", fg="green"))
    else:
        click.echo(click.style(f"ℹ Development Environment: {env}", fg="blue"))

    admin_password = os.getenv("ADMIN_PASSWORD")
    if admin_password:
        click.echo(
            click.style("✓ ADMIN_PASSWORD environment variable set", fg="green")
        )
    else:
        click.echo(
            click.style("⚠ ADMIN_PASSWORD environment variable not set", fg="yellow")
        )
        issues_found += 1

    jwt_secret = os.getenv("JWT_SECRET_KEY")
    if jwt_secret and len(jwt_secret) >= 32:
        click.echo(click.style("✓ JWT_SECRET_KEY sufficiently long", fg="green"))
    else:
        click.echo(click.style("⚠ JWT_SECRET_KEY too short or not set", fg="red"))
        issues_found += 1

    try:
        from app.features.membership.auth.domain.user_model import User

        user_count = User.query.count()
        click.echo(
            click.style(
                f"✓ Database available, {user_count} users found", fg="green"
            )
        )
    except (IntegrityError, OperationalError):
        click.echo(click.style("⚠ Database issue", fg="red"))
        issues_found += 1

    click.echo("")
    if issues_found == 0:
        click.echo(
            click.style(
                "🎉 All security checks passed!", fg="green", bold=True
            )
        )
    else:
        click.echo(
            click.style(
                f"⚠ {issues_found} security issue(s) found",
                fg="yellow",
                bold=True,
            )
        )


@click.command("migrate-org-schemas")
@with_appcontext
def migrate_org_schemas_command():
    """Apply pending org-bind Alembic migrations to every existing organization's schema.

    A discrete CLI step (not code inside ``create_app()``) run right after
    ``flask db upgrade default@head`` on the same startup path — the
    Makefile ``run``/``dev-backend`` target, CI's "Initialize database"
    steps, and the deploy pipeline — mirroring that command's
    "auto-apply on startup" behavior for the org bind. It is deliberately
    NOT invoked from inside ``create_app()`` itself: doing so would run this
    schema-migrating DDL loop on every app construction — every WSGI worker
    process, ad-hoc CLI commands, ``flask shell``, and any test that builds
    the app directly with ``create_app()`` — none of which should trigger a
    full re-migration of every organization's schema.
    """
    click.echo(
        click.style(
            "Applying pending org-bind migrations to all organizations...",
            fg="cyan",
        )
    )
    migrate_all_org_schemas()
    click.echo(click.style("✓ Org-schema migrations complete", fg="green"))


@click.command("seed-db")
@with_appcontext
def seed_db_command_deprecated():
    """[DEPRECATED] Use 'flask seed' instead."""
    click.echo(
        click.style(
            "\n⚠️  DEPRECATED: This command is deprecated.", fg="yellow", bold=True
        )
    )
    click.echo(click.style('Please use "flask seed" instead.', fg="yellow"))
    click.echo("")
    click.echo("Usage:")
    click.echo("  flask seed              # Seed with default year (2025)")
    click.echo("  flask seed --year 2026  # Seed with custom year")
    click.echo("  flask seed --clear      # Clear database only")
    click.echo("  flask seed --force      # Skip confirmation prompts")
