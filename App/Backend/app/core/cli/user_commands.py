"""CLI commands for user management."""

import click
from flask.cli import with_appcontext
from sqlalchemy.exc import IntegrityError, OperationalError

from app.core.cli.error_context import describe_error
from app.core.cli.system_commands import check_environment, require_confirmation
from app.features.membership.auth.domain.user_queries import UserQueries
from app.features.membership.auth.domain.user_service import UserService
from app.features.membership.organization.domain.organization_model import Organization


@click.command("create-admin")
@click.option("--username", required=True, help="Admin username")
@click.option("--email", required=True, help="Admin email")
@click.option("--password", required=True, help="Admin password")
@click.option("--force", is_flag=True, help="Skip confirmation prompts")
@with_appcontext
def create_admin_command(username, email, password, force):
    """Create a new admin user."""
    if not force and not check_environment():
        return

    if not force and not require_confirmation(
        "create a new admin user", f"{username} ({email})"
    ):
        return

    try:
        default_org = Organization.get_or_create_default()
        UserService.create_user(
            username, email, password, organization_id=default_org.id, role="admin"
        )
        click.echo(
            click.style(f'✓ Admin user "{username}" created successfully', fg="green")
        )
    except (ValueError, IntegrityError, OperationalError) as err:
        error_msg = describe_error(err, username=username, email=email)
        if "no such table" in error_msg.lower():
            click.echo(
                click.style(
                    '✗ Error: Database not initialized. Run "flask db upgrade" first.',
                    fg="red",
                ),
                err=True,
            )
        else:
            click.echo(click.style(f"✗ Error: {error_msg}", fg="red"), err=True)
        raise click.ClickException(error_msg) from err


@click.command("list-users")
@click.option(
    "--show-emails", is_flag=True, help="Show email addresses (requires confirmation)"
)
@click.option("--force", is_flag=True, help="Skip confirmation prompts")
@with_appcontext
def list_users_command(show_emails, force):
    """List all users."""
    if (
        show_emails
        and not force
        and not require_confirmation("show email addresses")
    ):
        show_emails = False

    users, total = UserQueries.get_all_users(include_inactive=True)

    if not users:
        click.echo("No users found.")
        return

    click.echo(click.style(f"\n=== Users ({total} total) ===", fg="cyan", bold=True))
    for user in users:
        status = (
            click.style("✓", fg="green")
            if user.is_active
            else click.style("✗", fg="red")
        )
        role_icon = (
            click.style("👑", fg="yellow")
            if user.role == "admin"
            else click.style("👤", fg="blue")
        )

        if show_emails:
            click.echo(
                f"{status} {role_icon} {user.username} ({user.email}) - {user.role}"
            )
        else:
            click.echo(f"{status} {role_icon} {user.username} - {user.role}")
    click.echo(click.style("=====================\n", fg="cyan", bold=True))


@click.command("delete-user")
@click.option("--username", required=True, help="Username to delete")
@click.option("--force", is_flag=True, help="Skip confirmation prompts")
@with_appcontext
def delete_user_command(username, force):
    """Delete a user by username."""
    if not force and not check_environment():
        return

    user = UserQueries.get_user_by_username(username)
    if not user:
        click.echo(
            click.style(f'✗ Error: User "{username}" not found', fg="red"), err=True
        )
        raise click.ClickException(f'User "{username}" not found')

    if not force and not require_confirmation(
        "delete the user", f"{username} ({user.email}) - {user.role}"
    ):
        return

    try:
        UserService.delete_user(user.id)
        click.echo(click.style(f'✓ User "{username}" deleted successfully', fg="green"))
    except ValueError as err:
        error_msg = describe_error(err, username=username)
        click.echo(click.style(f"✗ Error: {error_msg}", fg="red"), err=True)
        raise click.ClickException(error_msg) from err
