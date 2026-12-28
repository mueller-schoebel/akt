"""Interlock and credential loading for ``flask create-test-accounts`` (AT-262).

The command writes login credentials, so it must be impossible to run it
against production by accident and impossible to leak the secrets it
handles. This module owns both concerns: :func:`assert_test_database`
is the interlock (a database marker comment plus an explicit confirmation), :func:`read_credential_source` / :func:`load_credentials`
fetch secrets from the environment, a file or stdin (never from argv).
"""

import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, TextIO

from click import ClickException
from dotenv import dotenv_values
from sqlalchemy import text
from sqlalchemy.orm import Session, scoped_session

from app.core.shared.utils.user_validation import validate_username

_SessionLike = Session | scoped_session[Any]
TEST_DB_MARKER = "tombola-test-environment"

CREDENTIAL_KEYS = (
    "TEST_SUPER_ADMIN_USERNAME",
    "TEST_SUPER_ADMIN_EMAIL",
    "TEST_SUPER_ADMIN_PASSWORD",
    "TEST_ORG_ADMIN_USERNAME",
    "TEST_ORG_ADMIN_EMAIL",
    "TEST_ORG_ADMIN_PASSWORD",
)


@dataclass(frozen=True)
class TestAccountCredentials:
    """Credentials for the test super admin and the per-organization test admin.

    Passwords are excluded from ``repr`` so an accidental log or traceback
    can never contain them.
    """

    __test__ = False  # not a pytest test class despite the "Test" prefix

    super_admin_username: str
    super_admin_email: str
    super_admin_password: str = field(repr=False)
    org_admin_username: str
    org_admin_email: str
    org_admin_password: str = field(repr=False)


def read_database_marker(session: _SessionLike) -> tuple[str, str | None]:
    """Return the connected database's name and its comment (the marker), if any.

    Runs on the given session, i.e. on the very connection the command will
    later write through, so the marker describes the database that is
    actually modified.

    Args:
        session: SQLAlchemy session bound to the target database.

    Returns:
        ``(database_name, comment)``; the comment is ``None`` if unset.
    """
    row = session.execute(
        text(
            "SELECT current_database(), shobj_description(oid, 'pg_database') "
            "FROM pg_database WHERE datname = current_database()"
        )
    ).one()
    return row[0], row[1]


def assert_test_database(session: _SessionLike, confirm_database: str | None) -> None:
    """Refuse to continue unless the target database is explicitly marked as a test database.

    Two independent factors must both hold: the database comment equals
    :data:`TEST_DB_MARKER` exactly (set deliberately by an operator, never
    copied from production) and ``confirm_database`` equals the database
    name, typed explicitly by the caller. ``FLASK_ENV``/``APP_ENV`` are
    irrelevant here: the test deployment legitimately runs with
    ``FLASK_ENV=production``. Runs before any credential is read.

    Args:
        session: SQLAlchemy session bound to the database the command writes to.
        confirm_database: Value of ``--confirm-database``.

    Raises:
        ClickException: If the marker is missing or different, or the
            confirmation is absent or not equal to the database name.
    """
    name, marker = read_database_marker(session)
    if marker != TEST_DB_MARKER:
        raise ClickException(
            f"Refusing to run: database '{name}' is not marked as a test database "
            f"(its comment must be exactly '{TEST_DB_MARKER}'). "
            "This command overwrites login credentials."
        )
    if confirm_database != name:
        raise ClickException(
            f"Refusing to run: pass --confirm-database {name} to confirm the target database."
        )


def read_credential_source(
    credentials_file: str | None = None,
    stdin: TextIO | None = None,
    environ: Mapping[str, str] | None = None,
) -> Mapping[str, str | None]:
    """Return the raw ``KEY=VALUE`` credential mapping from file, stdin or the environment.

    Args:
        credentials_file: Path of a dotenv-style file; takes precedence.
        stdin: Open text stream with dotenv-style content; used if no file given.
        environ: Fallback mapping; defaults to ``os.environ``.

    Returns:
        The unvalidated key/value mapping.

    Raises:
        ClickException: If the given credentials file does not exist.
    """
    if credentials_file:
        if not os.path.isfile(credentials_file):
            raise ClickException(f"Credentials file not found: {credentials_file}")
        return dotenv_values(credentials_file)
    if stdin is not None:
        return dotenv_values(stream=stdin)
    return os.environ if environ is None else environ


def _org_admin_username(raw: str) -> str:
    """Normalise the test org admin's username like every user-create path (NFKC, ASCII, lowercase).

    Raises:
        ClickException: Naming the key and the rule, never the value.
    """
    try:
        return validate_username(raw)
    except ValueError as exc:
        raise ClickException(f"TEST_ORG_ADMIN_USERNAME is invalid: {exc}") from exc


def load_credentials(source: Mapping[str, str | None]) -> TestAccountCredentials:
    """Validate a raw mapping and build :class:`TestAccountCredentials`.

    Args:
        source: Mapping containing every key in :data:`CREDENTIAL_KEYS`.

    Returns:
        The validated credentials.

    Raises:
        ClickException: Naming (only) the missing or blank keys, never any value.
    """
    values = {key: (source.get(key) or "").strip() for key in CREDENTIAL_KEYS}
    missing = [key for key, value in values.items() if not value]
    if missing:
        raise ClickException("Missing credential values: " + ", ".join(missing))
    return TestAccountCredentials(
        super_admin_username=values["TEST_SUPER_ADMIN_USERNAME"],
        super_admin_email=values["TEST_SUPER_ADMIN_EMAIL"],
        super_admin_password=source["TEST_SUPER_ADMIN_PASSWORD"] or "",
        org_admin_username=_org_admin_username(values["TEST_ORG_ADMIN_USERNAME"]),
        org_admin_email=values["TEST_ORG_ADMIN_EMAIL"],
        org_admin_password=source["TEST_ORG_ADMIN_PASSWORD"] or "",
    )
