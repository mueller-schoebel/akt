"""Safety interlock for ``flask anonymize-db``.

Layers (all must pass, in this order):

1. An explicit PostgreSQL target URL is required; there is no default and the
   app's configured database is never used implicitly.
2. A target that is one of the app's configured databases
   (``SQLALCHEMY_DATABASE_URI``, the ``org`` bind, ``DATABASE_URL``,
   ``TEST_DATABASE_URL``, ``MAINTENANCE_DATABASE_URL``) is refused. With
   ``FLASK_ENV=production`` this is absolute; otherwise it needs the explicit
   ``allow_configured_db`` flag.
3. The target database itself must carry the staging marker as its database
   comment (``COMMENT ON DATABASE ... IS 'anonymize-staging'``), set by a human
   or the restore job on the scratch copy. A live database never has it.
"""

from collections.abc import Callable, Mapping
from typing import Any, NamedTuple

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError

from app.core.anonymize.config import STAGING_MARKER
from app.core.shared.exceptions import PermissionError as DomainPermissionError
from app.core.shared.exceptions import ValidationError

_LOCAL_HOSTS = {"", "localhost", "127.0.0.1", "::1"}
_CONFIG_ENV_VARS = ("DATABASE_URL", "TEST_DATABASE_URL", "MAINTENANCE_DATABASE_URL")


class DatabaseIdentity(NamedTuple):
    """Host, port and database name; credentials and driver are ignored."""

    host: str
    port: int
    database: str


def database_identity(url: str) -> DatabaseIdentity:
    """Normalize a database URL so equal databases compare equal."""
    parsed = make_url(url)
    host = parsed.host or ""
    return DatabaseIdentity(
        "localhost" if host in _LOCAL_HOSTS else host.lower(),
        parsed.port or 5432,
        parsed.database or "",
    )


def configured_databases(
    config: Mapping[str, Any], environ: Mapping[str, str]
) -> set[DatabaseIdentity]:
    """Collect every database the app is configured to use."""
    urls = [config.get("SQLALCHEMY_DATABASE_URI")]
    for bind in (config.get("SQLALCHEMY_BINDS") or {}).values():
        urls.append(bind.get("url") if isinstance(bind, Mapping) else bind)
    urls += [environ.get(name) for name in _CONFIG_ENV_VARS]
    found = set()
    for url in urls:
        if url:
            try:
                found.add(database_identity(str(url)))
            except ArgumentError:
                continue
    return found


def read_database_marker(url: str) -> str | None:
    """Return the comment of the connected database (the staging marker), if any."""
    engine = create_engine(url, hide_parameters=True)
    try:
        with engine.connect() as conn:
            return conn.execute(
                text(
                    "SELECT shobj_description(oid, 'pg_database') "
                    "FROM pg_database WHERE datname = current_database()"
                )
            ).scalar()
    finally:
        engine.dispose()


def assert_target_safe(
    target_url: str | None,
    *,
    config: Mapping[str, Any],
    environ: Mapping[str, str],
    allow_configured_db: bool = False,
    read_marker: Callable[[str], str | None] = read_database_marker,
) -> None:
    """Raise unless ``target_url`` is a marked staging database.

    Args:
        target_url: Explicit target URL given by the operator.
        config: The Flask app config (to find the app's own databases).
        environ: Process environment.
        allow_configured_db: Operator flag to permit a configured database
            (never in production, and still needs the DB marker).
        read_marker: Reads the database comment; injectable for tests.

    Raises:
        ValidationError: Target missing or not PostgreSQL.
        PermissionError: Target is a configured/production database or lacks
            the staging marker.
    """
    if not target_url:
        raise ValidationError(
            "An explicit --target-url (or ANONYMIZE_TARGET_URL) is required",
            error_code="anonymize.target_required",
        )
    try:
        identity = database_identity(target_url)
        is_postgres = make_url(target_url).get_backend_name() == "postgresql"
    except ArgumentError:
        is_postgres = False
    if not is_postgres:
        raise ValidationError(
            "Target must be a PostgreSQL URL",
            error_code="anonymize.target_not_postgres",
        )
    if identity in configured_databases(config, environ):
        if environ.get("FLASK_ENV") == "production":
            raise DomainPermissionError(
                "Refusing to anonymize the configured database in production",
                error_code="anonymize.target_is_production_db",
            )
        if not allow_configured_db:
            raise DomainPermissionError(
                "Target equals a database configured for this app; refusing",
                error_code="anonymize.target_is_configured_db",
            )
    marker = read_marker(target_url)
    if marker is None or not marker.startswith(STAGING_MARKER):
        raise DomainPermissionError(
            f"Target database lacks the staging marker {STAGING_MARKER!r}",
            error_code="anonymize.staging_marker_missing",
        )
