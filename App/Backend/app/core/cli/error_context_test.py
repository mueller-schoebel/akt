"""The CLI prints the context that domain exception messages leave out."""

from datetime import UTC, datetime
from types import SimpleNamespace

import pytest
from click.testing import CliRunner
from sqlalchemy.exc import IntegrityError

from app.core.cli.commands import create_admin_command, delete_user_command
from app.core.cli.error_context import describe_error
from app.core.cli.export_commands import export_draws_command
from app.core.cli.token_commands import cleanup_tokens_command
from app.core.shared.exceptions import DatabaseError
from app.features.membership.auth.domain.user_service import UserService


def _delete_failed() -> DatabaseError:
    driver_error = Exception("driver text")
    driver_error.diag = SimpleNamespace(constraint_name="fk_example")
    error = DatabaseError("Failed to delete user", error_code="user.delete_failed")
    error.__cause__ = IntegrityError("DELETE", {"id": 1}, driver_error)
    return error


def test_plain_error_without_context_is_unchanged():
    """An error without code, constraint or context prints only its message."""
    assert describe_error(ValueError("Broken")) == "Broken"


def test_context_code_and_constraint_are_appended():
    """All known details follow the message in a fixed order."""
    assert describe_error(_delete_failed(), username="anna") == (
        "Failed to delete user (username: anna, error_code: user.delete_failed, constraint: fk_example)"
    )


def test_database_error_is_described_by_type_and_constraint():
    """An unwrapped database error is described like in the log, without the driver text."""
    assert describe_error(_delete_failed().__cause__, username="anna") == (
        "sqlalchemy.exc.IntegrityError constraint=fk_example sqlalchemy_code=gkpj (username: anna)"
    )


def test_cleanup_tokens_describes_a_database_error(app, monkeypatch):
    """A failed token cleanup ends with the description instead of a traceback."""

    def _fail():
        raise _delete_failed().__cause__

    monkeypatch.setattr("app.core.cli.token_commands.cleanup_expired_tokens", _fail)

    with app.app_context():
        result = CliRunner().invoke(cleanup_tokens_command, [])

    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit)
    assert "constraint=fk_example" in result.output
    assert "driver text" not in result.output


@pytest.mark.parametrize("args", [["--year", "2031"], []])
def test_export_draws_names_the_resolved_year(app, monkeypatch, args):
    """The year is printed, also when it defaults to the current one."""
    received = []

    def _fail(year):
        received.append(year)
        raise ValueError("No draw result found for this year. Cannot export.")

    monkeypatch.setattr("app.features.tombola.export.domain.services.export_draws_to_excel", _fail)

    with app.app_context():
        result = CliRunner().invoke(export_draws_command, args)

    expected = 2031 if args else datetime.now(UTC).year
    assert result.exit_code != 0
    assert received == [expected]
    assert f"year: {expected}" in result.output


def test_create_admin_names_the_user_and_code(app, test_user):
    """A rejected admin account names the submitted values and the error_code."""
    with app.app_context():
        result = CliRunner().invoke(
            create_admin_command,
            [
                "--username", test_user["username"],
                "--email", "new@example.com",
                "--password", "AdminPass123!",
                "--force",
            ],
        )

    assert result.exit_code != 0
    assert f"username: {test_user['username']}" in result.output
    assert "email: new@example.com" in result.output
    assert "error_code: user.username_exists" in result.output
    assert "AdminPass123!" not in result.output


def test_delete_user_names_the_user_code_and_constraint(app, test_user, monkeypatch):
    """A failed deletion shows which constraint blocked it."""

    def _fail(_user_id):
        raise _delete_failed()

    monkeypatch.setattr(UserService, "delete_user", staticmethod(_fail))

    with app.app_context():
        result = CliRunner().invoke(delete_user_command, ["--username", test_user["username"], "--force"])

    assert result.exit_code != 0
    assert f"username: {test_user['username']}" in result.output
    assert "error_code: user.delete_failed" in result.output
    assert "constraint: fk_example" in result.output
