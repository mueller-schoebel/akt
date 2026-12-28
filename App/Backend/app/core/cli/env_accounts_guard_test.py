"""Tests for the test-environment interlock and credential loading (AT-262)."""

import io

import pytest
from click import ClickException
from sqlalchemy import text

from app import db
from app.core.cli.env_accounts_guard import (
    CREDENTIAL_KEYS,
    TEST_DB_MARKER,
    assert_test_database,
    load_credentials,
    read_credential_source,
    read_database_marker,
)

VALID = {
    "TEST_SUPER_ADMIN_USERNAME": "test-super",
    "TEST_SUPER_ADMIN_EMAIL": "super@test.example",
    "TEST_SUPER_ADMIN_PASSWORD": "Super-Secret-Pw-1!",
    "TEST_ORG_ADMIN_USERNAME": "test-admin",
    "TEST_ORG_ADMIN_EMAIL": "admin@test.example",
    "TEST_ORG_ADMIN_PASSWORD": "Org-Secret-Pw-1!",
}


def set_marker(value):
    """Set (or clear with None) the comment of the connected test database."""
    name = db.session.execute(text("SELECT current_database()")).scalar()
    literal = "NULL" if value is None else "'" + value.replace("'", "''") + "'"
    db.session.execute(text(f'COMMENT ON DATABASE "{name}" IS {literal}'))
    db.session.commit()
    return name


@pytest.fixture
def marked_db(app):
    """Yield the database name of the test DB; the comment is cleared afterwards."""
    with app.app_context():
        name = set_marker(None)
        try:
            yield name
        finally:
            set_marker(None)


class TestInterlock:
    """assert_test_database needs the DB marker and an explicit database-name confirmation."""

    def test_passes_with_marker_and_confirmation(self, marked_db):
        set_marker(TEST_DB_MARKER)
        assert_test_database(db.session, marked_db)

    def test_marker_overrides_flask_env_production(self, marked_db, monkeypatch):
        monkeypatch.setenv("FLASK_ENV", "production")
        set_marker(TEST_DB_MARKER)
        assert_test_database(db.session, marked_db)

    def test_refuses_without_marker(self, marked_db):
        with pytest.raises(ClickException, match="not marked as a test database"):
            assert_test_database(db.session, marked_db)

    @pytest.mark.parametrize(
        "value",
        [
            "",
            "anonymize-staging",
            "tombola-test-environment-2",
            "TOMBOLA-TEST-ENVIRONMENT",
        ],
    )
    def test_refuses_wrong_marker(self, marked_db, value):
        set_marker(value)
        with pytest.raises(ClickException, match="not marked as a test database"):
            assert_test_database(db.session, marked_db)

    @pytest.mark.parametrize("confirm", [None, "", "some_other_db"])
    def test_refuses_missing_or_wrong_confirmation(self, marked_db, confirm):
        set_marker(TEST_DB_MARKER)
        with pytest.raises(ClickException, match="--confirm-database"):
            assert_test_database(db.session, confirm)

    def test_marker_is_read_from_the_session_connection(self, marked_db):
        set_marker(TEST_DB_MARKER)
        assert read_database_marker(db.session) == (marked_db, TEST_DB_MARKER)


class TestLoadCredentials:
    """load_credentials validates presence and never leaks values."""

    def test_loads_all_keys(self):
        creds = load_credentials(VALID)
        assert creds.super_admin_username == "test-super"
        assert creds.org_admin_password == "Org-Secret-Pw-1!"

    def test_missing_keys_named_but_values_not_leaked(self):
        partial = {k: v for k, v in VALID.items() if k != "TEST_ORG_ADMIN_PASSWORD"}
        with pytest.raises(ClickException) as exc:
            load_credentials(partial)
        assert "TEST_ORG_ADMIN_PASSWORD" in exc.value.message
        assert "Super-Secret-Pw-1!" not in exc.value.message

    def test_blank_value_counts_as_missing(self):
        with pytest.raises(ClickException, match="TEST_SUPER_ADMIN_USERNAME"):
            load_credentials({**VALID, "TEST_SUPER_ADMIN_USERNAME": "  "})

    def test_org_admin_username_is_normalised(self):
        """Same rules as every other user-create path: NFKC, ASCII, lowercase (PR #1009 review)."""
        creds = load_credentials({**VALID, "TEST_ORG_ADMIN_USERNAME": "Test-Admin"})
        assert creds.org_admin_username == "test-admin"

    def test_invalid_org_admin_username_is_refused_without_its_value(self):
        with pytest.raises(ClickException) as exc:
            load_credentials({**VALID, "TEST_ORG_ADMIN_USERNAME": "bad name"})
        assert "TEST_ORG_ADMIN_USERNAME" in exc.value.message
        assert "bad name" not in exc.value.message

    def test_repr_hides_passwords(self):
        text = repr(load_credentials(VALID))
        assert "Secret-Pw" not in text

    def test_all_documented_keys_are_required(self):
        assert set(CREDENTIAL_KEYS) == set(VALID)


class TestReadCredentialSource:
    """Credentials come from environment, a file, or stdin - never argv."""

    def test_defaults_to_environ(self):
        assert read_credential_source(environ=VALID) == VALID

    def test_reads_dotenv_style_file(self, tmp_path):
        path = tmp_path / "creds.env"
        path.write_text("\n".join(f"{k}={v}" for k, v in VALID.items()))
        assert read_credential_source(credentials_file=str(path), environ={}) == VALID

    def test_reads_stdin_stream(self):
        stream = io.StringIO("\n".join(f"{k}={v}" for k, v in VALID.items()))
        assert read_credential_source(stdin=stream, environ={}) == VALID

    def test_missing_file_is_clean_error(self, tmp_path):
        with pytest.raises(ClickException, match="not found"):
            read_credential_source(credentials_file=str(tmp_path / "nope"), environ={})
