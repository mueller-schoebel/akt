"""CLI-level tests for ``flask create-test-accounts`` (AT-262)."""

import pytest
from click.testing import CliRunner
from sqlalchemy import text

from app import db
from app.core.cli.env_accounts_commands import create_test_accounts_command
from app.core.cli.env_accounts_guard import TEST_DB_MARKER
from app.core.cli.env_accounts_guard_test import set_marker
from app.features.membership.auth.domain.user_model import User
from app.features.membership.organization.domain.organization_model import Organization
from app.features.membership.super_admin.domain.super_admin_model import SuperAdmin

ENV = {
    "TEST_SUPER_ADMIN_USERNAME": "test-super",
    "TEST_SUPER_ADMIN_EMAIL": "super@test.example",
    "TEST_SUPER_ADMIN_PASSWORD": "Super-Secret-Pw-1!",
    "TEST_ORG_ADMIN_USERNAME": "test-admin",
    "TEST_ORG_ADMIN_EMAIL": "admin@test.example",
    "TEST_ORG_ADMIN_PASSWORD": "Org-Secret-Pw-1!",
}


@pytest.fixture
def runner(app):
    """CLI runner inside an app context with one organization and a marked test database."""
    with app.app_context():
        db.session.add(Organization(name="Alpha", slug="alpha"))
        db.session.commit()
        set_marker(TEST_DB_MARKER)
        yield CliRunner()
        db.session.rollback()
        set_marker(None)


def confirm_args(*extra):
    """CLI args confirming the connected database name."""
    name = db.session.execute(text("SELECT current_database()")).scalar()
    return ["--confirm-database", name, *extra]


def test_refuses_without_db_marker_and_writes_nothing(runner):
    set_marker(None)
    result = runner.invoke(create_test_accounts_command, confirm_args(), env=ENV)
    assert result.exit_code != 0
    assert "not marked as a test database" in result.output
    assert SuperAdmin.query.count() == 0 and User.query.count() == 0


def test_refuses_wrong_db_marker(runner):
    set_marker("anonymize-staging")
    result = runner.invoke(create_test_accounts_command, confirm_args(), env=ENV)
    assert result.exit_code != 0
    assert SuperAdmin.query.count() == 0


def test_refuses_without_database_confirmation(runner):
    result = runner.invoke(create_test_accounts_command, [], env=ENV)
    assert result.exit_code != 0
    assert "--confirm-database" in result.output
    assert SuperAdmin.query.count() == 0


def test_refuses_wrong_database_confirmation(runner):
    result = runner.invoke(
        create_test_accounts_command, ["--confirm-database", "nope"], env=ENV
    )
    assert result.exit_code != 0
    assert SuperAdmin.query.count() == 0


def test_marker_check_runs_before_credentials_are_read(runner):
    """No credentials at all: the marker error must win over 'Missing credential values'."""
    set_marker(None)
    result = runner.invoke(create_test_accounts_command, confirm_args(), env={})
    assert "not marked as a test database" in result.output
    assert "Missing credential" not in result.output


def test_allowed_with_marker_even_if_flask_env_production(runner):
    result = runner.invoke(
        create_test_accounts_command,
        confirm_args(),
        env={**ENV, "FLASK_ENV": "production"},
    )
    assert result.exit_code == 0, result.output
    assert SuperAdmin.query.filter_by(username="test-super").count() == 1


def test_creates_accounts_and_never_prints_secrets(runner):
    result = runner.invoke(create_test_accounts_command, confirm_args(), env=ENV)
    assert result.exit_code == 0, result.output
    assert SuperAdmin.query.filter_by(username="test-super").count() == 1
    assert User.query.filter_by(username="test-admin").count() == 1
    for secret in ("Super-Secret-Pw-1!", "Org-Secret-Pw-1!"):
        assert secret not in result.output


def test_reads_credentials_from_stdin(runner):
    stdin = "\n".join(f"{k}={v}" for k, v in ENV.items() if k.startswith("TEST_"))
    result = runner.invoke(
        create_test_accounts_command,
        confirm_args("--credentials-stdin"),
        input=stdin,
        env={},
    )
    assert result.exit_code == 0, result.output
    assert SuperAdmin.query.one().check_password("Super-Secret-Pw-1!")


def test_has_no_password_option():
    """Secrets must never be passable via argv (visible in ps)."""
    names = {p.name for p in create_test_accounts_command.params}
    assert not any("password" in n or "secret" in n for n in names)
