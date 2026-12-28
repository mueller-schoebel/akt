"""Safety interlock: the anonymizer must never touch a live or unmarked database."""

import pytest
from sqlalchemy import create_engine, text

from app.core.anonymize.config import STAGING_MARKER
from app.core.anonymize.safety import (
    assert_target_safe,
    configured_databases,
    database_identity,
    read_database_marker,
)
from app.core.shared.exceptions import PermissionError as DomainPermissionError
from app.core.shared.exceptions import ValidationError

LIVE = "postgresql://u:p@localhost:5432/tombola_test"
STAGING = "postgresql://u:p@localhost:5432/staging_copy"
CONFIG = {"SQLALCHEMY_DATABASE_URI": LIVE, "SQLALCHEMY_BINDS": {"org": LIVE}}


def check(
    url=STAGING, *, config=CONFIG, environ=None, allow=False, marker=STAGING_MARKER
):
    assert_target_safe(
        url,
        config=config,
        environ=environ or {},
        allow_configured_db=allow,
        read_marker=lambda _url: marker,
    )


def test_identity_normalizes_local_hosts_and_default_port():
    assert database_identity("postgresql://a:b@127.0.0.1/x") == database_identity(
        "postgresql+psycopg2://c:d@localhost:5432/x"
    )


def test_configured_databases_collects_config_and_env():
    found = configured_databases(CONFIG, {"DATABASE_URL": "postgresql://h/prod"})
    assert database_identity(LIVE) in found
    assert database_identity("postgresql://h/prod") in found


@pytest.mark.parametrize("url", [None, "", "sqlite:///x.db", "not a url"])
def test_requires_explicit_postgres_target(url):
    with pytest.raises(ValidationError) as exc:
        check(url)
    assert exc.value.error_code in {
        "anonymize.target_required",
        "anonymize.target_not_postgres",
    }


def test_staging_with_marker_is_allowed():
    check()


def test_missing_marker_is_refused():
    with pytest.raises(DomainPermissionError) as exc:
        check(marker=None)
    assert exc.value.error_code == "anonymize.staging_marker_missing"


def test_configured_db_is_refused_even_with_marker():
    with pytest.raises(DomainPermissionError) as exc:
        check(LIVE)
    assert exc.value.error_code == "anonymize.target_is_configured_db"


def test_environment_variable_db_counts_as_configured():
    with pytest.raises(DomainPermissionError):
        check(STAGING, environ={"DATABASE_URL": STAGING})


def test_configured_db_needs_flag_and_marker():
    check(LIVE, allow=True)
    with pytest.raises(DomainPermissionError):
        check(LIVE, allow=True, marker=None)


def test_production_never_allows_configured_db():
    with pytest.raises(DomainPermissionError) as exc:
        check(LIVE, allow=True, environ={"FLASK_ENV": "production"})
    assert exc.value.error_code == "anonymize.target_is_production_db"


def test_marker_is_read_from_database_comment(staging_db_url):
    assert read_database_marker(staging_db_url) == STAGING_MARKER
    engine = create_engine(staging_db_url, isolation_level="AUTOCOMMIT")
    with engine.connect() as conn:
        name = conn.execute(text("SELECT current_database()")).scalar()
        conn.execute(text(f'COMMENT ON DATABASE "{name}" IS NULL'))
    engine.dispose()
    assert read_database_marker(staging_db_url) is None
    with pytest.raises(DomainPermissionError):
        assert_target_safe(staging_db_url, config={}, environ={})
