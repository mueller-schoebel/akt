"""``flask create-test-accounts`` - reproducible admin accounts for the test environment (AT-262)."""

import sys

import click
from flask.cli import with_appcontext

from app import db
from app.core.cli.env_accounts_guard import (
    assert_test_database,
    load_credentials,
    read_credential_source,
)
from app.core.cli.env_accounts_service import provision_test_accounts


@click.command("create-test-accounts")
@click.option(
    "--confirm-database",
    default=None,
    help="Name of the target database, typed explicitly (must equal the connected database).",
)
@click.option(
    "--org",
    "org_slug",
    default=None,
    help="Only this organization (slug); default: all.",
)
@click.option(
    "--credentials-file",
    type=click.Path(dir_okay=False),
    default=None,
    help="Dotenv-style file with the TEST_* credential keys (instead of the environment).",
)
@click.option(
    "--credentials-stdin",
    is_flag=True,
    help="Read the TEST_* credential keys from stdin.",
)
@click.option(
    "--replace-existing",
    is_flag=True,
    help="Deactivate + scrub all OTHER users of the targeted orgs and delete all other super admins.",
)
@with_appcontext
def create_test_accounts_command(
    confirm_database, org_slug, credentials_file, credentials_stdin, replace_existing
):
    """Create or update the test super admin and one org admin per organization.

    Only runs when the target database's comment is the test marker and
    --confirm-database equals its name (FLASK_ENV is irrelevant). Passwords
    are never accepted as arguments and never printed; see
    Docs/documentation/ops/devops/test-environment-accounts.md.
    """
    assert_test_database(db.session, confirm_database)
    source = read_credential_source(
        credentials_file=credentials_file,
        stdin=sys.stdin if credentials_stdin else None,
    )
    creds = load_credentials(source)
    result = provision_test_accounts(
        creds, org_slug=org_slug, replace_existing=replace_existing
    )

    state = "created" if result.super_admin_created else "updated"
    click.echo(click.style(f"Super admin {state}", fg="green"))
    click.echo(
        f"Org admins: {len(result.orgs_created)} created, {len(result.orgs_updated)} updated"
    )
    if replace_existing:
        click.echo(
            f"Neutralised {result.deactivated_users} other user(s), "
            f"removed {result.removed_super_admins} other super admin(s)"
        )
    elif result.foreign_accounts:
        click.echo(
            click.style(
                f"{result.foreign_accounts} other account(s) left untouched "
                "(use --replace-existing to neutralise them)",
                fg="yellow",
            )
        )
