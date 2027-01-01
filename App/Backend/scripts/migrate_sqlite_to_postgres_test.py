"""Tests for the start output of scripts/migrate_sqlite_to_postgres.py.

The source file does not exist in these tests, so the script stops before it
opens any database connection.

Run: cd App/Backend && python -m pytest scripts/migrate_sqlite_to_postgres_test.py
"""

import importlib.util
import pathlib
from unittest import mock

import pytest
from flask import Flask

SCRIPT = pathlib.Path(__file__).with_name("migrate_sqlite_to_postgres.py")


def load_script(database_url: str):
    """Import the script with a minimal app that is configured with ``database_url``."""
    app = Flask(__name__)
    app.config["SQLALCHEMY_DATABASE_URI"] = database_url
    spec = importlib.util.spec_from_file_location("migrate_sqlite_to_postgres", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    with mock.patch("app.create_app", return_value=app):
        spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize(
    ("database_url", "target"),
    [
        ("postgresql://owner:example-pw@db.internal:5433/tombola", "db.internal:5433/tombola"),
        ("postgresql+psycopg://owner:example-pw@db/tombola", "db/tombola"),
        ("postgresql://db/tombola?user=owner&password=example-pw", "db/tombola"),
        ("postgresql:///tombola", "(default host)/tombola"),
    ],
)
def test_start_output_names_only_host_and_database(monkeypatch, capsys, tmp_path, database_url, target):
    """The target line consists of host, port and database, whatever else the URL contains."""
    monkeypatch.setenv("SQLITE_DATABASE_URL", f"sqlite:///{tmp_path}/missing.db")

    load_script(database_url).migrate()

    output = capsys.readouterr().out
    assert f"Target (PostgreSQL): {target}\n" in output
    assert "example-pw" not in output
    assert "Nothing to migrate" in output
