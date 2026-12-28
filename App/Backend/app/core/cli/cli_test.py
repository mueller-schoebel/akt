"""
Tests for CLI commands.

Tests cover:
- Admin user creation command
- Database initialization
- Command argument validation
- Error handling
"""

import pytest
from click.testing import CliRunner

from app import db
from app.core.cli.commands import (
    create_admin_command,
    delete_user_command,
    list_users_command,
)
from app.features.membership.auth.domain.user_model import User


class TestCLICommands:
    """Test cases for CLI commands."""

    @pytest.fixture
    def runner(self, app):
        """Create a CLI runner for testing."""
        return CliRunner()

    @pytest.fixture
    def app_context(self, app):
        """Provide app context for CLI tests."""
        with app.app_context():
            db.drop_all()
            db.create_all()
            yield app

    def test_create_admin_command_success(self, runner, app_context):
        """Test successful admin user creation via CLI."""
        result = runner.invoke(
            create_admin_command,
            [
                "--username",
                "admin",
                "--email",
                "admin@example.com",
                "--password",
                "AdminPass123!",
                "--force",  # Skip confirmations for testing
            ],
        )

        assert result.exit_code == 0
        assert 'Admin user "admin" created successfully' in result.output

        # Verify admin user was created
        admin = User.query.filter_by(username="admin").first()
        assert admin is not None
        assert admin.email == "admin@example.com"
        assert admin.role == "admin"
        assert admin.check_password("AdminPass123!")

    def test_create_admin_command_duplicate_username(
        self, runner, app_context, test_user
    ):
        """Test creating admin with existing username."""
        result = runner.invoke(
            create_admin_command,
            [
                "--username",
                test_user["username"],
                "--email",
                "newadmin@example.com",
                "--password",
                "AdminPass123!",
                "--force",  # Skip confirmations for testing
            ],
        )

        assert result.exit_code != 0
        assert "already exists" in result.output

    def test_create_admin_command_duplicate_email(self, runner, app_context, test_user):
        """Test creating admin with existing email."""
        result = runner.invoke(
            create_admin_command,
            [
                "--username",
                "newadmin",
                "--email",
                test_user["email"],
                "--password",
                "AdminPass123!",
                "--force",  # Skip confirmations for testing
            ],
        )

        assert result.exit_code != 0
        assert "already exists" in result.output

    def test_create_admin_command_weak_password(self, runner, app_context):
        """Test creating admin with weak password."""
        result = runner.invoke(
            create_admin_command,
            [
                "--username",
                "admin",
                "--email",
                "admin@example.com",
                "--password",
                "weak",
                "--force",  # Skip confirmations for testing
            ],
        )

        assert result.exit_code != 0
        assert "at least 8 characters" in result.output

    def test_create_admin_command_missing_arguments(self, runner, app_context):
        """Test creating admin with missing arguments."""
        result = runner.invoke(
            create_admin_command,
            [
                "--username",
                "admin",
                # Missing email and password
            ],
        )

        assert result.exit_code != 0

    def test_create_admin_command_invalid_email(self, runner, app_context):
        """Test creating admin with invalid email."""
        result = runner.invoke(
            create_admin_command,
            [
                "--username",
                "admin",
                "--email",
                "invalid-email",
                "--password",
                "AdminPass123!",
                "--force",  # Skip confirmations for testing
            ],
        )

        assert result.exit_code != 0
        assert "Invalid email" in result.output

    def test_create_admin_command_invalid_username(self, runner, app_context):
        """Test creating admin with invalid username."""
        result = runner.invoke(
            create_admin_command,
            [
                "--username",
                "ad",  # Too short
                "--email",
                "admin@example.com",
                "--password",
                "AdminPass123!",
            ],
        )

        assert result.exit_code != 0

    def test_create_admin_command_already_exists(self, runner, app_context):
        """Test creating admin that already exists."""
        # Create first admin
        runner.invoke(
            create_admin_command,
            [
                "--username",
                "admin",
                "--email",
                "admin@example.com",
                "--password",
                "AdminPass123!",
                "--force",  # Skip confirmations for testing
            ],
        )

        # Try to create again
        result = runner.invoke(
            create_admin_command,
            [
                "--username",
                "admin",
                "--email",
                "admin@example.com",
                "--password",
                "AdminPass123!",
                "--force",  # Skip confirmations for testing
            ],
        )

        assert result.exit_code != 0
        assert "already exists" in result.output

    def test_list_users_command(self, runner, app_context, test_user):
        """Test listing all users."""
        result = runner.invoke(list_users_command, ["--show-emails", "--force"])

        assert result.exit_code == 0
        assert test_user["username"] in result.output
        assert test_user["email"] in result.output

    def test_list_users_command_empty(self, runner, app_context):
        """Test listing users when none exist."""
        # Delete all users first
        users = User.query.all()
        for user in users:
            db.session.delete(user)
        db.session.commit()

        result = runner.invoke(list_users_command)

        assert result.exit_code == 0
        assert "No users found" in result.output

    def test_delete_user_command_success(self, runner, app_context, test_user):
        """Test successful user deletion via CLI."""
        result = runner.invoke(
            delete_user_command,
            [
                "--username",
                test_user["username"],
                "--force",  # Skip confirmations for testing
            ],
        )

        assert result.exit_code == 0
        assert f"User \"{test_user['username']}\" deleted successfully" in result.output

        # Verify user was deleted
        deleted_user = User.query.filter_by(username=test_user["username"]).first()
        assert deleted_user is None

    def test_delete_user_command_not_found(self, runner, app_context):
        """Test deleting non-existent user."""
        result = runner.invoke(delete_user_command, ["--username", "nonexistent"])

        assert result.exit_code != 0
        assert "not found" in result.output

    def test_delete_user_command_missing_username(self, runner, app_context):
        """Test deleting user without username argument."""
        result = runner.invoke(delete_user_command)

        assert result.exit_code != 0
