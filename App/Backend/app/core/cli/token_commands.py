"""CLI commands for blacklist token management."""

import click
from flask.cli import with_appcontext

from app.core.shared.utils.cleanup import cleanup_expired_tokens, get_blacklist_stats


@click.command("cleanup-tokens")
@with_appcontext
def cleanup_tokens_command():
    """Clean up expired tokens from the blacklist."""
    click.echo("Starting token cleanup...")
    count = cleanup_expired_tokens()
    click.echo(f"✓ Cleanup complete: {count} token(s) removed")


@click.command("token-stats")
@with_appcontext
def token_stats_command():
    """Display token blacklist statistics."""
    stats = get_blacklist_stats()

    click.echo("\n=== Token Blacklist Statistics ===")
    click.echo(f'Total tokens:    {stats["total"]}')
    click.echo(f'Active tokens:   {stats["active"]}')
    click.echo(f'Expired tokens:  {stats["expired"]}')
    click.echo("\nBy type:")
    click.echo(f'  Access tokens:  {stats["by_type"]["access"]}')
    click.echo(f'  Refresh tokens: {stats["by_type"]["refresh"]}')
    click.echo("================================\n")
