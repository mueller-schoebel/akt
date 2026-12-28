"""Tests for scripts/ensure_test_db.py: it must fail closed (#1010).

Without an explicit MAINTENANCE_DATABASE_URL the script used to fall back to
localhost:5432, which is the developer's dev database (advent-db). These tests
mock psycopg2.connect so no test ever opens a real connection.

Run: cd App/Backend && python -m pytest scripts/ensure_test_db_test.py
"""

import importlib.util
import pathlib
from unittest import mock

import pytest
from psycopg2 import errors

_spec = importlib.util.spec_from_file_location(
    "ensure_test_db",
    pathlib.Path(__file__).with_name("ensure_test_db.py"),
)
ensure_test_db = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ensure_test_db)

MAINTENANCE_URL = "postgresql://admin:secret@127.0.0.1:1/maint"


@pytest.fixture
def no_real_connect():
    """Patch psycopg2.connect so any call that reaches it fails the test loudly."""
    with mock.patch.object(ensure_test_db.psycopg2, "connect") as connect:
        connect.side_effect = AssertionError("psycopg2.connect must not be reached")
        yield connect


def test_main_aborts_when_maintenance_url_is_unset(monkeypatch, no_real_connect):
    """A missing MAINTENANCE_DATABASE_URL aborts before any connection, even if DATABASE_URL is set."""
    monkeypatch.delenv("MAINTENANCE_DATABASE_URL", raising=False)
    monkeypatch.setenv(
        "DATABASE_URL", "postgresql://tombola:placeholder@localhost:5432/tombola"
    )

    with pytest.raises(SystemExit, match="MAINTENANCE_DATABASE_URL"):
        ensure_test_db.main()

    no_real_connect.assert_not_called()


def test_main_aborts_when_maintenance_url_is_blank(monkeypatch, no_real_connect):
    """A whitespace-only MAINTENANCE_DATABASE_URL counts as unset."""
    monkeypatch.setenv("MAINTENANCE_DATABASE_URL", "   ")

    with pytest.raises(SystemExit, match="MAINTENANCE_DATABASE_URL"):
        ensure_test_db.main()

    no_real_connect.assert_not_called()


def test_main_connects_only_to_the_explicit_url(monkeypatch):
    """With an explicit URL the script connects there and creates tombola_test, never on 5432."""
    monkeypatch.setenv("MAINTENANCE_DATABASE_URL", MAINTENANCE_URL)
    with mock.patch.object(ensure_test_db.psycopg2, "connect") as connect:
        conn = connect.return_value

        ensure_test_db.main()

    connect.assert_called_once_with(MAINTENANCE_URL)
    cursor = conn.cursor.return_value.__enter__.return_value
    cursor.execute.assert_called_once_with("CREATE DATABASE tombola_test")
    conn.close.assert_called_once()


def test_main_treats_an_existing_database_as_success(monkeypatch, capsys):
    """Re-running against a server that already has tombola_test is not an error."""
    monkeypatch.setenv("MAINTENANCE_DATABASE_URL", MAINTENANCE_URL)
    with mock.patch.object(ensure_test_db.psycopg2, "connect") as connect:
        conn = connect.return_value
        cursor = conn.cursor.return_value.__enter__.return_value
        cursor.execute.side_effect = errors.DuplicateDatabase("exists")

        ensure_test_db.main()

    assert "already exists" in capsys.readouterr().out
    conn.close.assert_called_once()
