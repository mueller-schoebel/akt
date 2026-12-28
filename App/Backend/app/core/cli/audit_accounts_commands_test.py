"""CLI tests for ``flask audit-accounts`` (AT-310)."""

import pytest
from click.testing import CliRunner

from app import db
from app.core.cli.audit_accounts_commands import audit_accounts_group
from app.core.cli.env_accounts_guard import TEST_DB_MARKER
from app.features.audit_broker.domain import audit_window
from app.features.audit_broker.domain.audit_test_utils import (
    cleanup_audit_orgs,
    patch_marker,
)
from app.features.membership.organization.domain.organization_model import Organization
from app.features.membership.super_admin.domain.super_admin_model import SuperAdmin


@pytest.fixture
def marked(app, monkeypatch):
    """Marked test database; yields (runner, database name)."""
    name = patch_marker(monkeypatch, TEST_DB_MARKER)
    yield CliRunner(), name
    db.session.rollback()
    cleanup_audit_orgs()


def _run(runner, *args, input=None):
    return runner.invoke(audit_accounts_group, list(args), input=input, catch_exceptions=False)


@pytest.mark.parametrize(
    "command",
    ["provision", "enable", "disable", "revoke", "rotate", "rotate-broker-key", "status"],
)
def test_every_subcommand_refuses_without_marker(app, monkeypatch, command):
    name = patch_marker(monkeypatch, None)
    result = CliRunner().invoke(audit_accounts_group, [command, "--confirm-database", name])
    assert result.exit_code != 0
    assert "not marked as a test database" in result.output
    assert Organization.query.count() == 0


def test_refuses_without_database_confirmation(marked):
    runner, _name = marked
    result = runner.invoke(audit_accounts_group, ["provision"])
    assert result.exit_code != 0 and "--confirm-database" in result.output


def test_provision_creates_accounts_and_prints_no_secret(marked):
    runner, name = marked
    result = _run(runner, "provision", "--confirm-database", name, "--no-seed")
    assert result.exit_code == 0
    assert "2 created" in result.output
    assert SuperAdmin.query.count() == 1
    assert "$2b$" not in result.output


def test_enable_status_disable_cycle(marked):
    runner, name = marked
    assert _run(runner, "enable", "--confirm-database", name, "--minutes", "30").exit_code == 0
    assert audit_window.is_window_open()
    assert "open" in _run(runner, "status", "--confirm-database", name).output
    assert _run(runner, "disable", "--confirm-database", name).exit_code == 0
    assert not audit_window.is_window_open()


def test_enable_rejects_invalid_length(marked):
    runner, name = marked
    result = runner.invoke(audit_accounts_group, ["enable", "--confirm-database", name, "--minutes", "0"])
    assert result.exit_code != 0 and not audit_window.is_window_open()


def test_rotate_broker_key_prints_the_new_key_once(marked):
    runner, name = marked
    result = _run(runner, "rotate-broker-key", "--confirm-database", name)
    key = result.stdout.strip().splitlines()[-1]
    assert audit_window.verify_broker_key(key)
    assert key not in _run(runner, "status", "--confirm-database", name).output


def test_rotate_broker_key_from_stdin_prints_nothing_secret(marked):
    runner, name = marked
    key = "k" * 48
    result = _run(runner, "rotate-broker-key", "--confirm-database", name, "--key-stdin", input=key + "\n")
    assert result.exit_code == 0 and key not in result.output
    assert audit_window.verify_broker_key(key)


def test_rotate_and_revoke_revoke_the_token_family(marked):
    runner, name = marked
    _run(runner, "provision", "--confirm-database", name, "--no-seed")
    for command in ("rotate", "revoke"):
        family = audit_window.current_family_id()
        assert _run(runner, command, "--confirm-database", name).exit_code == 0
        assert audit_window.current_family_id() != family


def test_enable_allow_super_admin_flag(marked):
    runner, name = marked
    _run(runner, "enable", "--confirm-database", name)
    assert not audit_window.super_admin_allowed()
    _run(runner, "enable", "--confirm-database", name, "--allow-super-admin")
    assert audit_window.super_admin_allowed()
    assert "Super-admin persona: enabled" in _run(runner, "status", "--confirm-database", name).output


def test_rotate_broker_key_from_stdin_rejects_malformed_key(marked):
    runner, name = marked
    result = runner.invoke(
        audit_accounts_group, ["rotate-broker-key", "--confirm-database", name, "--key-stdin"], input="short\n"
    )
    assert result.exit_code != 0 and "short" not in result.output
