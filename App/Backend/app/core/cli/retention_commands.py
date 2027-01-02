"""CLI command ``flask apply-retention`` (AT-208): anonymize expired customer/donor data."""

import uuid

import click
from flask.cli import with_appcontext

from app.features.membership.organization.domain.organization_model import Organization
from app.features.membership.organization.domain.retention_service import (
    RetentionService,
)


@click.command("apply-retention")
@click.option(
    "--execute",
    is_flag=True,
    help="Actually anonymize. Without it the command only counts (dry run).",
)
@click.option("--dry-run", is_flag=True, help="Count only (this is the default).")
@with_appcontext
def apply_retention_command(execute, dry_run):
    """Anonymize customers/donors whose per-organization retention has elapsed.

    Dry run by default: prints how many people per organization would be
    anonymized and changes nothing. ``--execute`` anonymizes per
    organization (three ordered commits, safe to re-run after a failure; see
    ``execute_retention``) and writes an audit log line (logger
    ``retention.audit``). Besides the customer/donor columns it regenerates
    claim secrets, removes donor logo files and releases portal accounts
    (link to the org removed; account and push subscriptions deleted only
    if no other organization refers to it). A dry run prints the same
    counts as "would be" numbers; the number of portal accounts is a lower
    bound (see ``RetentionResult``). Soft-deleted and demo
    organizations are skipped.

    The backend does the same about once a day (job ``apply_retention``), as a
    dry run unless ``RETENTION_EXECUTE=true`` is set. This command does not read
    that variable; only its own ``--execute`` flag counts here.
    """
    if execute and dry_run:
        raise click.UsageError("--execute and --dry-run are mutually exclusive.")
    names = {
        org.id: org.name
        for org in Organization.query.filter(Organization.deleted_at.is_(None))
    }
    failed: list[uuid.UUID] = []
    results = RetentionService.run_all(execute=execute, failed=failed)
    mode = "EXECUTED" if execute else "DRY RUN (nothing changed)"
    click.echo(f"Retention {mode}")
    for r in results:
        click.echo(
            f"  {names.get(r.organization_id, r.organization_id)}: "
            f"{r.customers} customer(s), {r.donators} donor(s), "
            f"{r.customers_blocked_open_prize} spared (open prize)"
            f", {r.portal_links_removed} portal link(s) removed, "
            f"{r.portal_accounts_deleted} portal account(s) deleted"
        )
        if r.portal_accounts_unchecked or r.logo_files_failed:
            click.echo(
                f"    WARNING: {r.portal_accounts_unchecked} portal account(s) not checkable, "
                f"{r.logo_files_failed} logo file(s) not deleted (see logs)",
                err=True,
            )
    if not execute:
        click.echo("Re-run with --execute to apply.")
    if failed:
        for org_id in failed:
            click.echo(f"  FAILED: {names.get(org_id, org_id)} (see logs)", err=True)
        raise click.ClickException(
            f"Retention incomplete: {len(failed)} organization(s) failed."
        )
