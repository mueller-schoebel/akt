"""Flask CLI commands for maintenance tasks."""

from app.core.cli.anonymize_commands import anonymize_db_command
from app.core.cli.audit_accounts_commands import audit_accounts_group
from app.core.cli.env_accounts_commands import create_test_accounts_command
from app.core.cli.export_commands import export_draws_command
from app.core.cli.logo_commands import cleanup_org_logos_command
from app.core.cli.retention_commands import apply_retention_command
from app.core.cli.system_commands import (
    migrate_org_schemas_command,
    security_check_command,
    seed_db_command_deprecated,
)
from app.core.cli.token_commands import cleanup_tokens_command, token_stats_command
from app.core.cli.user_commands import (
    create_admin_command,
    delete_user_command,
    list_users_command,
)


def register_commands(app):
    """Register all CLI commands with the Flask app."""
    # Register token commands
    app.cli.add_command(cleanup_tokens_command)
    app.cli.add_command(token_stats_command)

    # Register system commands
    app.cli.add_command(security_check_command)
    app.cli.add_command(seed_db_command_deprecated)
    app.cli.add_command(migrate_org_schemas_command)
    app.cli.add_command(anonymize_db_command)
    app.cli.add_command(apply_retention_command)
    app.cli.add_command(cleanup_org_logos_command)

    # Register user commands
    app.cli.add_command(create_admin_command)
    app.cli.add_command(list_users_command)
    app.cli.add_command(delete_user_command)

    app.cli.add_command(create_test_accounts_command)
    app.cli.add_command(audit_accounts_group)

    # Register export commands
    app.cli.add_command(export_draws_command)
