"""The shown part of the ticket list, for its ``export.created`` event."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ListView:
    """Which part of the ticket list was shown; the search text itself is never passed in.

    Attributes:
        page: The requested 1-based page.
        per_page: The requested page size.
        has_search: Whether a search text narrowed the list.
        has_status_filter: Whether a status other than ``all`` was chosen.
    """

    page: int
    per_page: int
    has_search: bool
    has_status_filter: bool
