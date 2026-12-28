"""Advent-calendar "how many doors are open" logic, shared across PWA features.

HAP-26 (demo-org date override) extends this via the optional
`simulated_date` parameter below rather than changing `get_open_door_count`'s
existing behavior for any caller that doesn't pass one — `PublicCalendarService`
is the one caller that opts in, resolving the org's override before calling in.
"""

from datetime import UTC, date, datetime


class CalendarClock:
    """Computes how many Advent-calendar doors are open for a given year."""

    @staticmethod
    def get_open_door_count(year: int, simulated_date: date | None = None) -> int:
        """Return how many doors (0-24) are open today for the given Advent year.

        Args:
            year: The Advent-calendar year (the December being checked).
            simulated_date: If given, used instead of the real current date
                (e.g. a demo org's override set by a visitor). `None` (the default)
                uses the real date.

        Returns:
            0 if the reference date is before December 1 of `year`; the
            reference date's day-of-month while it's in December of `year`;
            24 from December 25 of `year` onward (and for any year already
            past the reference date).

        Note:
            The real-date fallback anchors to UTC (`datetime.now(UTC)`) rather
            than the server process's local `date.today()` (HAP-31) —
            there's no per-organization timezone concept in this codebase yet,
            so UTC is the one reference point every deployment agrees on,
            instead of doors silently flipping at the server's local midnight.
        """
        today = simulated_date if simulated_date is not None else datetime.now(UTC).date()

        if today.year < year or (today.year == year and today.month < 12):
            return 0
        if today.year == year and today.month == 12:
            return min(today.day, 24)
        return 24
