"""``flask audit-accounts`` - audit accounts, audit window and broker key (AT-310).

Every subcommand runs only against a database marked ``tombola-test-environment``
and with ``--confirm-database <name>`` (same interlock as
``flask create-test-accounts``). Account passwords are random and never shown;
the broker key is printed exactly once, by ``rotate-broker-key``.
See Docs/documentation/ops/devops/audit-accounts.md.
"""

import sys

import click
from flask.cli import with_appcontext

from app import db
from app.core.cli.env_accounts_guard import assert_test_database
from app.core.shared.exceptions import ValidationError
from app.features.audit_broker.domain import audit_window
from app.features.audit_broker.domain.audit_personas import PERSONAS
from app.features.audit_broker.domain.audit_provisioning import (
    neutralise_foreign_users,
    provision_audit_accounts,
    rotate_audit_passwords,
)

confirm_option = click.option(
    "--confirm-database",
    default=None,
    help="Name of the target database, typed explicitly (must equal the connected database).",
)


def _guard(confirm_database: str | None) -> None:
    assert_test_database(db.session, confirm_database)


@click.group("audit-accounts")
def audit_accounts_group():
    """Manage the AI-audit accounts and token broker on the test environment."""


@audit_accounts_group.command("provision")
@confirm_option
@click.option("--no-seed", is_flag=True, help="Do not seed newly created audit orgs with demo data.")
@with_appcontext
def provision_command(confirm_database, no_seed):
    """Create/refresh the audit orgs and persona accounts (idempotent)."""
    _guard(confirm_database)
    result = provision_audit_accounts(seed=not no_seed)
    click.echo(
        f"Audit orgs: {len(result.orgs_created)} created, {len(result.orgs_existing)} existing; "
        f"{result.accounts} persona account(s) ready ({', '.join(PERSONAS)}); "
        f"{result.neutralised} foreign audit-org user(s) neutralised"
    )


@audit_accounts_group.command("enable")
@confirm_option
@click.option("--minutes", type=int, default=180, show_default=True, help="Length of the audit window.")
@click.option(
    "--allow-super-admin",
    is_flag=True,
    help="Also issue the platform-wide super-admin persona in this window (reads all orgs).",
)
@with_appcontext
def enable_command(confirm_database, minutes, allow_super_admin):
    """Open the audit window (revokes tokens of any earlier window)."""
    _guard(confirm_database)
    try:
        until = audit_window.open_window(minutes, allow_super_admin=allow_super_admin)
    except ValidationError as exc:
        raise click.ClickException(str(exc)) from exc
    extra = " (super-admin persona enabled)" if allow_super_admin else ""
    click.echo(f"Audit window open until {until.isoformat()}{extra}")


@audit_accounts_group.command("disable")
@confirm_option
@with_appcontext
def disable_command(confirm_database):
    """Close the audit window and revoke every audit token."""
    _guard(confirm_database)
    audit_window.close_window()
    neutralised = neutralise_foreign_users()
    click.echo(f"Audit window closed, audit tokens revoked, {neutralised} foreign audit-org user(s) neutralised")


@audit_accounts_group.command("revoke")
@confirm_option
@with_appcontext
def revoke_command(confirm_database):
    """Revoke every token the broker has issued (window stays as it is)."""
    _guard(confirm_database)
    audit_window.revoke_audit_tokens()
    click.echo("Audit tokens revoked")


@audit_accounts_group.command("rotate")
@confirm_option
@with_appcontext
def rotate_command(confirm_database):
    """New random passwords for all audit accounts, neutralise foreign audit-org users, revoke tokens."""
    _guard(confirm_database)
    count = rotate_audit_passwords()
    audit_window.revoke_audit_tokens()
    click.echo(f"Rotated {count} audit account password(s), audit tokens revoked")


@audit_accounts_group.command("rotate-broker-key")
@confirm_option
@click.option("--key-stdin", is_flag=True, help="Install the key read from stdin instead of generating one.")
@with_appcontext
def rotate_broker_key_command(confirm_database, key_stdin):
    """Replace the broker key; a generated key is printed once, a stdin key never."""
    _guard(confirm_database)
    audit_window.revoke_audit_tokens()
    if key_stdin:
        try:
            audit_window.install_broker_key(sys.stdin.readline().strip())
        except ValidationError as exc:
            raise click.ClickException(str(exc)) from exc
        click.echo("Broker key installed")
        return
    key = audit_window.generate_broker_key()
    click.echo("New broker key (shown only now; store it as AUDIT_BROKER_KEY):", err=True)
    click.echo(key)


@audit_accounts_group.command("status")
@confirm_option
@with_appcontext
def status_command(confirm_database):
    """Show window state and failed key attempts (no secrets)."""
    _guard(confirm_database)
    until = audit_window.window_until()
    state = "open" if audit_window.is_window_open() else "closed"
    click.echo(f"Audit window: {state}" + (f" (until {until.isoformat()})" if until else ""))
    click.echo(f"Super-admin persona: {'enabled' if audit_window.super_admin_allowed() else 'disabled'}")
    click.echo(f"Failed broker key attempts: {audit_window.failed_attempts()}")
