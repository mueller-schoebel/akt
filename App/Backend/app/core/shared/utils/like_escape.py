"""Escape user search terms for SQL ``LIKE``/``ILIKE`` (F-14 of the 2026-12-05 security audit).

Without escaping, ``%`` and ``_`` in a search term act as wildcards: a search
for ``%`` matches every row and ``_`` matches any character.
"""

from typing import Any, cast

from sqlalchemy import ColumnElement

LIKE_ESCAPE = "\\"


def escape_like(term: str) -> str:
    """Escape ``%``, ``_`` and the escape char itself so they match literally.

    The escape char is replaced first; otherwise the escapes added for ``%``
    and ``_`` would be escaped again.

    Args:
        term: The raw search term.

    Returns:
        The term, safe to embed in a ``LIKE`` pattern used with ``escape=LIKE_ESCAPE``.
    """
    return (
        term.replace(LIKE_ESCAPE, LIKE_ESCAPE * 2)
        .replace("%", f"{LIKE_ESCAPE}%")
        .replace("_", f"{LIKE_ESCAPE}_")
    )


def ilike_contains(column: Any, term: str) -> ColumnElement[bool]:
    r"""Case-insensitive "column contains term" with the term matched literally.

    Args:
        column: The SQLAlchemy column (or column expression) to search.
        term: The raw search term from the request.

    Returns:
        The ``ILIKE '%<escaped term>%' ESCAPE '\'`` filter expression.
    """
    pattern = f"%{escape_like(term)}%"
    return cast("ColumnElement[bool]", column.ilike(pattern, escape=LIKE_ESCAPE))
