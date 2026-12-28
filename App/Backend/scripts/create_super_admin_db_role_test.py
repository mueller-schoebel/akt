"""Tests for scripts/create_super_admin_db_role.py: it must fail closed (#1000, #1141).

Without an explicit MAINTENANCE_DATABASE_URL the script used to fall back to
localhost:5432, which is the developer's dev database (advent-db); without
SUPER_ADMIN_DB_ROLE_PASSWORD it created the role with a public default. These tests
mock psycopg2.connect so no test ever opens a real connection.

Run: cd App/Backend && python -m pytest scripts/create_super_admin_db_role_test.py
"""

import importlib.util
import pathlib
from unittest import mock

import pytest

_spec = importlib.util.spec_from_file_location(
    "create_super_admin_db_role",
    pathlib.Path(__file__).with_name("create_super_admin_db_role.py"),
)
role_script = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(role_script)

MAINTENANCE_URL = "postgresql://admin:secret@127.0.0.1:1/maint"
ROLE_PASSWORD = "explicit-role-password"


@pytest.fixture
def no_real_connect():
    """Patch psycopg2.connect so any call that reaches it fails the test loudly."""
    with mock.patch.object(role_script.psycopg2, "connect") as connect:
        connect.side_effect = AssertionError("psycopg2.connect must not be reached")
        yield connect


def test_main_aborts_when_maintenance_url_is_unset(monkeypatch, no_real_connect):
    """A missing MAINTENANCE_DATABASE_URL aborts before any connection, even if DATABASE_URL is set."""
    monkeypatch.delenv("MAINTENANCE_DATABASE_URL", raising=False)
    monkeypatch.setenv(
        "DATABASE_URL", "postgresql://tombola:placeholder@localhost:5432/tombola"
    )

    with pytest.raises(SystemExit, match="MAINTENANCE_DATABASE_URL"):
        role_script.main()

    no_real_connect.assert_not_called()


def test_main_aborts_when_maintenance_url_is_blank(monkeypatch, no_real_connect):
    """A whitespace-only MAINTENANCE_DATABASE_URL counts as unset."""
    monkeypatch.setenv("MAINTENANCE_DATABASE_URL", "   ")

    with pytest.raises(SystemExit, match="MAINTENANCE_DATABASE_URL"):
        role_script.main()

    no_real_connect.assert_not_called()


@pytest.mark.parametrize("value", [None, "", "   "])
def test_main_aborts_when_role_password_is_missing(monkeypatch, no_real_connect, value):
    """An unset or blank SUPER_ADMIN_DB_ROLE_PASSWORD aborts before any connection (#1141)."""
    monkeypatch.setenv("MAINTENANCE_DATABASE_URL", MAINTENANCE_URL)
    if value is None:
        monkeypatch.delenv("SUPER_ADMIN_DB_ROLE_PASSWORD", raising=False)
    else:
        monkeypatch.setenv("SUPER_ADMIN_DB_ROLE_PASSWORD", value)

    with pytest.raises(SystemExit, match="SUPER_ADMIN_DB_ROLE_PASSWORD"):
        role_script.main()

    no_real_connect.assert_not_called()


def test_main_creates_the_role_with_the_configured_password(monkeypatch):
    """The CREATE ROLE statement receives exactly the configured password."""
    monkeypatch.setenv("MAINTENANCE_DATABASE_URL", MAINTENANCE_URL)
    monkeypatch.setenv("SUPER_ADMIN_DB_ROLE_PASSWORD", ROLE_PASSWORD)
    with mock.patch.object(role_script.psycopg2, "connect") as connect:
        cursor = connect.return_value.cursor.return_value.__enter__.return_value
        cursor.fetchone.return_value = None

        role_script.main()

    params = [call.args[1] for call in cursor.execute.call_args_list if "CREATE ROLE" in call.args[0]]
    assert params == [(ROLE_PASSWORD,)]


def test_main_connects_only_to_the_explicit_url(monkeypatch):
    """With an explicit URL the script connects there and to the granted DB on the same host, never 5432."""
    monkeypatch.setenv("MAINTENANCE_DATABASE_URL", MAINTENANCE_URL)
    monkeypatch.setenv("SUPER_ADMIN_DB_ROLE_PASSWORD", ROLE_PASSWORD)
    monkeypatch.setenv("SUPER_ADMIN_ROLE_DATABASES", "granted_db")
    with mock.patch.object(role_script.psycopg2, "connect") as connect:
        conn = connect.return_value
        conn.cursor.return_value.__enter__.return_value.fetchone.return_value = None

        role_script.main()

    urls = [call.args[0] for call in connect.call_args_list]
    assert urls == [MAINTENANCE_URL, "postgresql://admin:secret@127.0.0.1:1/granted_db"]
    assert not any(":5432" in url for url in urls)
