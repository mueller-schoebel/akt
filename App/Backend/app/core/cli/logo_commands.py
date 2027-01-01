"""CLI command ``flask cleanup-org-logos``: remove logo folders without an organization."""

import uuid

import click
from flask.cli import with_appcontext

from app import db
from app.features.membership.donator.domain.logo_cleanup import (
    find_leftover_org_logos,
    remove_org_logos,
)
from app.features.membership.organization.domain.organization_model import Organization


def _organization_ids() -> set[uuid.UUID]:
    """Return the ids of all organizations, soft-deleted ones included."""
    return set(db.session.scalars(db.select(Organization.id)))


@click.command("cleanup-org-logos")
@click.option(
    "--execute",
    is_flag=True,
    help="Actually remove the folders. Without it the command only lists them (dry run).",
)
@with_appcontext
def cleanup_org_logos_command(execute: bool) -> None:
    """Remove donor logo folders whose organization no longer exists.

    Dry run by default. Folders of soft-deleted organizations stay, because
    those can be restored. With an empty organization table the command
    refuses to run, since that hints at the wrong database.
    """
    if not _organization_ids():
        raise click.ClickException("No organization found, check the database connection.")
    leftovers = find_leftover_org_logos(_organization_ids)
    click.echo(f"Logo cleanup {'EXECUTED' if execute else 'DRY RUN (nothing changed)'}")
    failed = 0
    for org_id in leftovers:
        if execute:
            try:
                remove_org_logos(org_id)
            except OSError as error:
                failed += 1
                click.echo(f"  FAILED: org_{org_id} ({error.strerror or error})", err=True)
                continue
        click.echo(f"  org_{org_id}")
    click.echo(f"{len(leftovers) - failed} folder(s) {'removed' if execute else 'to remove'}")
    if failed:
        raise click.ClickException(f"Cleanup incomplete: {failed} folder(s) failed.")
