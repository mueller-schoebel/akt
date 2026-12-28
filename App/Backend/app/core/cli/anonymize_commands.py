"""CLI command ``flask anonymize-db`` (AT-260): anonymize a STAGING database copy."""

import json
import os
import uuid

import click
from flask import current_app
from flask.cli import with_appcontext
from sqlalchemy.engine import make_url

from app.core.anonymize.pseudonym_key import resolve_pseudonym_key
from app.core.anonymize.pseudonyms import Pseudonymizer
from app.core.anonymize.runner import run_anonymization
from app.core.anonymize.safety import assert_target_safe
from app.core.shared.exceptions import PermissionError as DomainPermissionError
from app.core.shared.exceptions import ValidationError
from app.core.shared.utils.claim_secret_crypto import (
    encrypt_claim_secret,
    hash_claim_secret,
)


def _new_claim_secret() -> dict[str, str]:
    """Fresh claim secret encrypted/hashed with THIS environment's keys (G6)."""
    secret = str(uuid.uuid4())
    return {
        "claim_secret_encrypted": encrypt_claim_secret(secret),
        "claim_secret_lookup_hash": hash_claim_secret(secret),
    }


@click.command("anonymize-db")
@click.option(
    "--target-url",
    envvar="ANONYMIZE_TARGET_URL",
    default=None,
    help="Staging database URL (or env ANONYMIZE_TARGET_URL). Required.",
)
@click.option(
    "--key-file",
    type=click.Path(exists=True, dir_okay=False),
    default=None,
    help="File holding the pseudonym key (else env ANONYMIZE_PSEUDONYM_KEY).",
)
@click.option(
    "--allow-configured-db",
    is_flag=True,
    help="Permit a database the app is configured for (never in production).",
)
@click.option("--yes", is_flag=True, help="Skip the confirmation prompt.")
@click.option(
    "--report",
    "report_path",
    type=click.Path(dir_okay=False, writable=True),
    default=None,
    help="Also write the metrics-only anonymity report (JSON) to this path.",
)
@with_appcontext
def anonymize_db_command(target_url, key_file, allow_configured_db, yes, report_path):
    """Replace all personal data in a STAGING database per the PII rule list.

    The target must be an explicit URL of a database carrying the staging
    marker (``COMMENT ON DATABASE ... IS 'anonymize-staging'``); see
    ``Docs/documentation/ops/security/anonymize-db.md``. The pseudonym key and
    the timestamp offsets are never printed or stored. The run fails if the
    anonymity proof (leak check, k-anonymity, linkage test) is violated; its
    metrics-only report goes to stdout and optionally to ``--report``.
    """
    try:
        assert_target_safe(
            target_url,
            config=current_app.config,
            environ=os.environ,
            allow_configured_db=allow_configured_db,
        )
        key = resolve_pseudonym_key(os.environ, key_file)
        shown = make_url(target_url).render_as_string(hide_password=True)
        if not yes and not click.confirm(
            click.style(f"Irreversibly anonymize {shown}?", fg="red", bold=True)
        ):
            click.echo("Operation cancelled.")
            return
        report = run_anonymization(target_url, Pseudonymizer(key), _new_claim_secret)
    except (ValidationError, DomainPermissionError) as error:
        raise click.ClickException(f"[{error.error_code}] {error}") from error
    rows = sum(sum(t.values()) for t in report.tables.values())
    click.echo(
        click.style(
            f"Anonymized {len(report.tables)} schema(s), {rows} row(s); "
            f"{report.removed_orgs} organization(s) removed.",
            fg="green",
        )
    )
    for name, value in report.as_dict()["proof"].items():
        click.echo(f"  {name}: {value}")
    if report_path:
        with open(report_path, "w", encoding="utf8") as handle:
            json.dump(report.as_dict(), handle, indent=2, sort_keys=True)
