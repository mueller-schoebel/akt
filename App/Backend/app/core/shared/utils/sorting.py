"""Shared server-side sorting for paginated list endpoints (AT-148).

Column sorters on server-paginated tables can't be plain client-side
comparators — they'd only reorder the current page's rows. This module
lets each service apply an ORDER BY from a client-requested field name,
validated against a per-entity whitelist so the field can never be used
to inject arbitrary SQL.
"""

from sqlalchemy import Select, inspect
from sqlalchemy.orm import InstrumentedAttribute

from app.core.shared.exceptions import ValidationError

SortColumn = InstrumentedAttribute | tuple[InstrumentedAttribute, ...]
SortableFields = dict[str, SortColumn]


def validate_sort_params(
    sort_by: str | None, sort_order: str | None, sortable_fields: SortableFields
) -> None:
    """Raise ValidationError if sort_by/sort_order aren't valid for this entity.

    Args:
        sort_by: Requested sort field, or None.
        sort_order: Requested sort direction, or None.
        sortable_fields: The whitelist `sort_by` must be a key of.

    Raises:
        ValidationError: If `sort_by` isn't a whitelisted field, or
            `sort_order` isn't "asc"/"desc".
    """
    if sort_by is not None and sort_by not in sortable_fields:
        raise ValidationError(
            f"Invalid sort_by value '{sort_by}'. Allowed: {', '.join(sorted(sortable_fields))}",
            error_code="pagination.invalid_sort_by",
        )
    if sort_order is not None and sort_order not in ("asc", "desc"):
        raise ValidationError(
            "sort_order must be 'asc' or 'desc'",
            error_code="pagination.invalid_sort_order",
        )


def apply_sort(
    stmt: Select,
    sortable_fields: SortableFields,
    sort_by: str | None,
    sort_order: str | None,
    default: SortColumn,
) -> Select:
    """Apply ORDER BY to a select statement from a whitelisted field name.

    Args:
        stmt: The base select statement.
        sortable_fields: Maps client-facing sort field names to model column(s)
            — a single column, or a tuple for a primary+tiebreak sort (e.g.
            last_name then first_name for a combined "name" field).
        sort_by: Requested sort field. Falls back to `default` if None or
            not a key in `sortable_fields` (never trusted as a raw column).
        sort_order: "desc" for descending; anything else (including None)
            sorts ascending. Applies to every column when `default`/the
            resolved field is a tuple. NULLs always sort last.
        default: Column(s) to order by when sort_by is None/unrecognized.

    Returns:
        The select statement with ORDER BY applied, ending in the selected
        entity's primary key as a deterministic tiebreaker.
    """
    column = sortable_fields.get(sort_by) if sort_by else None
    columns = column if column is not None else default
    if not isinstance(columns, tuple):
        columns = (columns,)

    # Non-unique sort values (city, quantity, ...) leave the order between
    # tied rows up to the database, so rows can repeat or vanish between
    # pages. A trailing primary-key order makes the total order deterministic.
    entity = stmt.column_descriptions[0]["entity"]
    pk_columns = tuple(getattr(entity, c.key) for c in inspect(entity).primary_key)
    tiebreakers = tuple(pk for pk in pk_columns if pk not in columns)

    def direction(c: InstrumentedAttribute):
        return c.desc() if sort_order == "desc" else c.asc()

    # NULLs last in both directions; Postgres otherwise puts them first on DESC.
    return stmt.order_by(
        *(direction(c).nulls_last() for c in columns),
        *(direction(c) for c in tiebreakers),
    )
