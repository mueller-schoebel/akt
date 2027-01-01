"""CLI commands for tombola draw exports."""

from datetime import UTC, datetime

import click
from flask.cli import with_appcontext

from app.core.cli.error_context import describe_error


@click.command("export-draws")
@click.option(
    "--year",
    type=int,
    required=False,
    help="Tombola year to export (default: current year)",
)
@click.option(
    "--output",
    required=False,
    help="Optional output directory (default: the instance exports directory)",
)
@with_appcontext
def export_draws_command(year, output):
    """Export latest draw results for a year into XLSX files."""
    if year is None:
        year = datetime.now(UTC).year
    try:
        from app.features.tombola.export.domain.services import (
            export_draws_to_excel,
            write_export_files,
        )

        for path in write_export_files(export_draws_to_excel(year=year), output):
            click.echo(click.style(f"✓ Exported draw to: {path}", fg="green"))
    except ValueError as e:
        error_msg = describe_error(e, year=year)
        click.echo(click.style(f"✗ {error_msg}", fg="red"), err=True)
        raise click.ClickException(error_msg) from e
