"""Log format for errors that involve the database.

Such an error is logged with its type, SQLSTATE, constraint, table, column and
stack, for the whole exception chain, in place of the message texts. All other
errors are logged unchanged.
"""

import logging
import traceback
from collections.abc import Iterator
from types import TracebackType
from typing import Any, override

from pythonjsonlogger.json import JsonFormatter
from sqlalchemy.exc import OperationalError, SQLAlchemyError

_CAUSE = "\nThe above exception was the direct cause of the following exception:\n\n"
_CONTEXT = "\nDuring handling of the above exception, another exception occurred:\n\n"


def _linked_errors(error: BaseException) -> Iterator[BaseException]:
    """Yield the error and everything it refers to, also links hidden by ``from None``."""
    pending: list[BaseException | None] = [error]
    seen: set[int] = set()
    while pending:
        current = pending.pop(0)
        if current is None or id(current) in seen:
            continue
        seen.add(id(current))
        yield current
        pending += [current.__cause__, current.__context__]


def _is_database_error(error: BaseException) -> bool:
    """Return whether the error comes from SQLAlchemy or a Postgres driver (``diag``)."""
    return isinstance(error, SQLAlchemyError) or hasattr(error, "diag")


def involves_database(error: BaseException) -> bool:
    """Return whether the error or any error linked to it comes from the database layer."""
    return any(_is_database_error(linked) for linked in _linked_errors(error))


def describe_error(error: BaseException) -> str:
    """Describe one error by its type and identifiers, without its message.

    Args:
        error: Any exception.

    Returns:
        For example ``"sqlalchemy.exc.IntegrityError sqlstate=23505
        constraint=uq_user_org_email table=user"``; unknown details are left out.
        A failed connection has no SQLSTATE, so its reason (host, port, cause) is kept.
    """
    driver_error = getattr(error, "orig", None) or error
    diag = getattr(driver_error, "diag", None)
    # psycopg 3 names it ``sqlstate``, psycopg2 ``pgcode``.
    sqlstate = getattr(driver_error, "sqlstate", None) or getattr(driver_error, "pgcode", None)
    details = {
        "error_code": getattr(error, "error_code", None),
        "sqlstate": sqlstate,
        "constraint": getattr(diag, "constraint_name", None),
        "table": getattr(diag, "table_name", None),
        "column": getattr(diag, "column_name", None),
        "sqlalchemy_code": error.code if isinstance(error, SQLAlchemyError) and not sqlstate else None,
    }
    # No statement: the connection itself failed.
    if isinstance(error, OperationalError) and error.statement is None and not sqlstate:
        details["reason"] = " ".join(str(error.orig).split())
    name = f"{type(error).__module__}.{type(error).__qualname__}"
    return " ".join([name, *(f"{key}={value}" for key, value in details.items() if value)])


def log_text(error: BaseException) -> str:
    """Return the text that describes an error in a log message.

    Args:
        error: The exception to log.

    Returns:
        ``str(error)``, or the descriptions of the error and its linked errors
        if the database is involved.
    """
    if not involves_database(error):
        return str(error)
    return " <- ".join(describe_error(linked) for linked in _linked_errors(error))


def _format_chain(error: BaseException, tb: TracebackType | None) -> str:
    """Format the chain like ``traceback`` does, with descriptions instead of messages."""
    blocks: list[str] = []
    seen: set[int] = set()
    current: BaseException | None = error
    while current is not None:
        seen.add(id(current))
        frames = "".join(traceback.format_tb(tb))
        header = "Traceback (most recent call last):\n" if frames else ""
        blocks.append(f"{header}{frames}{describe_error(current)}\n")
        previous = current.__cause__ or (None if current.__suppress_context__ else current.__context__)
        if previous is None or id(previous) in seen:
            break
        blocks.append(_CAUSE if current.__cause__ else _CONTEXT)
        current, tb = previous, previous.__traceback__
    return "".join(reversed(blocks)).rstrip("\n")


class _DatabaseErrorFormat(logging.Formatter):
    """Mixin that formats exceptions with a database error in their chain."""

    def format(self, record: logging.LogRecord) -> str:
        """Format the record without reusing exception text cached by another formatter."""
        if record.exc_info:
            record.exc_text = None
        return super().format(record)

    @override
    def formatException(self, ei: Any) -> Any:
        """Format ``exc_info``, with descriptions if the database is involved."""
        error = ei[1]
        if error is None or not involves_database(error):
            return super().formatException(ei)
        return _format_chain(error, ei[2])


class ConsoleLogFormatter(_DatabaseErrorFormat):
    """Plain-text formatter for ``LOG_FORMAT=console``."""


class JsonLogFormatter(_DatabaseErrorFormat, JsonFormatter):
    """JSON formatter for ``LOG_FORMAT=json``."""
