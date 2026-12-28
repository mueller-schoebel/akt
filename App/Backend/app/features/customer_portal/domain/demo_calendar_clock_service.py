"""Domain service for the per-org demo calendar-clock override."""

from datetime import date
from typing import cast

from sqlalchemy.orm import Session

from app.core.shared.db.org_context import get_public_org_session
from app.features.customer_portal.domain.demo_calendar_override_model import (
    DemoCalendarOverride,
)

# The override is a single logical row per org, always at this fixed id —
# avoids a read-then-insert race under concurrent writes (two PUTs could
# otherwise both see no row and both insert, leaving two rows and a
# nondeterministic `.first()` result on the next read).
_SINGLETON_ROW_ID = 1


class DemoCalendarClockService:
    """Reads/writes the single per-org "simulated today" override."""

    @staticmethod
    def get_simulated_date_from_session(session: Session) -> date | None:
        """Return the org's current simulated date given an already-open session.

        Used by callers (e.g. `PublicCalendarService`) that already have an
        org-scoped session open, to avoid a second, redundant org-slug
        resolution for the same request.

        Args:
            session: An already-resolved org-scoped session.

        Returns:
            The stored simulated date, or None (use the real date).
        """
        row = session.get(DemoCalendarOverride, _SINGLETON_ROW_ID)
        return row.simulated_date if row else None

    @staticmethod
    def get_simulated_date(org_slug: str) -> date | None:
        """Return the org's current simulated date, or None if unset.

        Args:
            org_slug: The organization's public slug.

        Returns:
            The stored simulated date, or None (use the real date).

        Raises:
            NotFoundError: If `org_slug` doesn't resolve to an organization
                (`error_code="organization.not_found"`).
        """
        session = get_public_org_session(org_slug)
        try:
            return DemoCalendarClockService.get_simulated_date_from_session(session)
        finally:
            session.close()

    @staticmethod
    def set_simulated_date(session: Session, simulated_date: date | None) -> date | None:
        """Set (or clear) the org's simulated date override.

        Args:
            session: An already-resolved org-scoped session (the caller
                owns its lifecycle — this method does not close it).
            simulated_date: The date to simulate, or None to reset to the
                real date.

        Returns:
            The stored value (echoes `simulated_date`).
        """
        row = session.get(DemoCalendarOverride, _SINGLETON_ROW_ID)
        if row is None:
            row = DemoCalendarOverride(id=_SINGLETON_ROW_ID)
            session.add(row)
        row.simulated_date = simulated_date
        session.commit()
        return cast("date | None", row.simulated_date)
