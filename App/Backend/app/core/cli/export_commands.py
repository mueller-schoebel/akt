"""CLI commands for tombola draw exports."""

import click
from flask.cli import with_appcontext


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
    try:
        from app.features.tombola.export.domain.services import (
            export_draws_to_excel,
            write_export_files,
        )

        for path in write_export_files(export_draws_to_excel(year=year), output):
            click.echo(click.style(f"✓ Exported draw to: {path}", fg="green"))
    except ValueError as e:
        click.echo(click.style(f"✗ {str(e)}", fg="red"), err=True)
        raise click.ClickException(str(e)) from e
