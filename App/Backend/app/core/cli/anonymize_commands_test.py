"""CLI tests for ``flask anonymize-db``: interlock and happy path via the real app."""

import json

import pytest
from sqlalchemy import text
from sqlalchemy.engine import make_url

from app.core.anonymize.leak_fixture import LEAK, seed_leak_data
from app.core.anonymize.staging_constants import ORG_ID, ORG_SCHEMA
from app.core.cli.anonymize_commands import anonymize_db_command

KEY = "cli-test-key-0123456789"


@pytest.fixture(autouse=True)
def _single_row_fixture_k(monkeypatch):
    """The leak fixture holds one customer; k-anonymity is proven in anonymity_test."""
    from app.core.anonymize import config as anon_config

    monkeypatch.setattr(anon_config, "K_ANONYMITY_MIN", 1)


@pytest.fixture
def runner(app):
    return app.test_cli_runner()


def invoke(runner, *args, env=None):
    return runner.invoke(
        anonymize_db_command, list(args), env=env or {}, catch_exceptions=False
    )


def test_target_is_required(runner):
    result = invoke(runner, "--yes")
    assert result.exit_code != 0 and "anonymize.target_required" in result.output


def test_app_test_database_is_refused(runner, app):
    url = app.config["SQLALCHEMY_DATABASE_URI"]
    result = invoke(runner, "--target-url", url, "--yes")
    assert (
        result.exit_code != 0 and "anonymize.target_is_configured_db" in result.output
    )


def test_unmarked_database_is_refused(runner, staging_db_url, staging_engine):
    with staging_engine.connect().execution_options(
        isolation_level="AUTOCOMMIT"
    ) as conn:
        conn.execute(
            text(f'COMMENT ON DATABASE "{staging_engine.url.database}" IS NULL')
        )
    result = invoke(runner, "--target-url", staging_db_url, "--yes")
    assert result.exit_code != 0 and "anonymize.staging_marker_missing" in result.output


def test_confirmation_can_be_declined(runner, staging_db_url):
    result = runner.invoke(
        anonymize_db_command, ["--target-url", staging_db_url], input="n\n"
    )
    assert "cancelled" in result.output


def test_anonymizes_staging_copy_without_leaking_key_or_password(
    runner, staging_db_url, staging_engine
):
    seed_leak_data(staging_engine, ORG_SCHEMA, str(ORG_ID))
    result = invoke(
        runner,
        "--target-url",
        staging_db_url,
        "--yes",
        env={"ANONYMIZE_PSEUDONYM_KEY": KEY},
    )
    assert result.exit_code == 0, result.output
    password = make_url(staging_db_url).password
    assert KEY not in result.output
    assert not password or password not in result.output
    with staging_engine.connect() as conn:
        assert LEAK not in str(
            conn.execute(text(f"SELECT * FROM {ORG_SCHEMA}.customer")).all()
        )


def test_report_option_writes_metrics_only(
    runner, staging_db_url, staging_engine, tmp_path
):
    seed_leak_data(staging_engine, ORG_SCHEMA, str(ORG_ID))
    path = tmp_path / "report.json"
    result = invoke(
        runner, "--target-url", staging_db_url, "--yes", "--report", str(path)
    )
    assert result.exit_code == 0, result.output
    assert "k_min" in result.output and "linkage_unique_matches" in result.output
    content = path.read_text()
    report = json.loads(content)
    assert report["proof"]["linkage_unique_matches"] == 0
    assert LEAK not in content and LEAK not in result.output
