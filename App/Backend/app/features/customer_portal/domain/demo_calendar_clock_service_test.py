"""Tests for DemoCalendarClockService."""

import threading
from datetime import date

from app.core.shared.db.org_engine import get_org_session
from app.core.shared.exceptions import NotFoundError
from app.features.customer_portal.domain.demo_calendar_clock_service import (
    DemoCalendarClockService,
)


class TestGetSimulatedDate:
    """Test cases for DemoCalendarClockService.get_simulated_date."""

    def test_returns_none_with_no_row_yet(self, app, test_organization):
        """A fresh org with no override row returns None (real date)."""
        with app.app_context():
            result = DemoCalendarClockService.get_simulated_date(
                test_organization["slug"]
            )

            assert result is None

    def test_returns_the_stored_date(self, app, test_organization):
        """A previously-set override is returned."""
        with app.app_context():
            setup_session = get_org_session(test_organization["id"])
            DemoCalendarClockService.set_simulated_date(
                setup_session, date(2026, 12, 15)
            )
            setup_session.close()

            result = DemoCalendarClockService.get_simulated_date(
                test_organization["slug"]
            )

            assert result == date(2026, 12, 15)

    def test_unknown_org_slug_raises_not_found(self, app):
        """An unknown org slug propagates organization.not_found."""
        with app.app_context():
            try:
                DemoCalendarClockService.get_simulated_date("does-not-exist")
            except NotFoundError as exc:
                assert exc.error_code == "organization.not_found"
            else:
                raise AssertionError("expected NotFoundError")


class TestGetSimulatedDateFromSession:
    """Test cases for DemoCalendarClockService.get_simulated_date_from_session."""

    def test_returns_none_with_no_row_yet(self, app, test_organization):
        """A fresh org with no override row returns None."""
        with app.app_context():
            session = get_org_session(test_organization["id"])

            result = DemoCalendarClockService.get_simulated_date_from_session(session)

            assert result is None
            session.close()

    def test_returns_the_stored_date(self, app, test_organization):
        """A previously-set override is returned, given the same session."""
        with app.app_context():
            session = get_org_session(test_organization["id"])
            DemoCalendarClockService.set_simulated_date(session, date(2026, 12, 15))

            result = DemoCalendarClockService.get_simulated_date_from_session(session)

            assert result == date(2026, 12, 15)
            session.close()


class TestSetSimulatedDate:
    """Test cases for DemoCalendarClockService.set_simulated_date."""

    def test_creates_the_row_on_first_write(self, app, test_organization):
        """Setting a date when no row exists creates one."""
        with app.app_context():
            session = get_org_session(test_organization["id"])

            result = DemoCalendarClockService.set_simulated_date(
                session, date(2026, 12, 10)
            )

            assert result == date(2026, 12, 10)
            session.close()

    def test_updates_the_existing_row_on_second_write(self, app, test_organization):
        """A second write updates the same row rather than creating another."""
        with app.app_context():
            session = get_org_session(test_organization["id"])
            DemoCalendarClockService.set_simulated_date(session, date(2026, 12, 10))

            DemoCalendarClockService.set_simulated_date(session, date(2026, 12, 20))

            from app.features.customer_portal.domain.demo_calendar_override_model import (
                DemoCalendarOverride,
            )

            rows = session.query(DemoCalendarOverride).all()
            assert len(rows) == 1
            assert rows[0].simulated_date == date(2026, 12, 20)
            session.close()

    def test_concurrent_first_write_updates_instead_of_failing(self, app, test_organization):
        """A first write that meets another uncommitted first write waits and then updates that row."""
        from app.features.customer_portal.domain.demo_calendar_override_model import (
            DemoCalendarOverride,
        )

        with app.app_context():
            first = get_org_session(test_organization["id"])
            second = get_org_session(test_organization["id"])
            errors: list[Exception] = []

            def _write() -> None:
                try:
                    DemoCalendarClockService.set_simulated_date(second, date(2026, 12, 20))
                except Exception as exc:  # noqa: BLE001 - reported by the assertion below
                    errors.append(exc)

            first.add(DemoCalendarOverride(id=1, simulated_date=date(2026, 12, 10)))
            first.flush()
            writer = threading.Thread(target=_write)
            writer.start()
            writer.join(timeout=0.5)
            assert writer.is_alive()  # blocked on the uncommitted row
            first.commit()
            writer.join(timeout=10)

            assert not writer.is_alive()
            assert errors == []
            rows = first.query(DemoCalendarOverride).all()
            assert [row.simulated_date for row in rows] == [date(2026, 12, 20)]
            first.close()
            second.close()

    def test_write_refreshes_a_row_already_loaded_in_the_session(self, app, test_organization):
        """Reading, writing and reading again in one session never returns the old date."""
        with app.app_context():
            session = get_org_session(test_organization["id"])
            DemoCalendarClockService.set_simulated_date(session, date(2026, 12, 10))
            DemoCalendarClockService.get_simulated_date_from_session(session)

            DemoCalendarClockService.set_simulated_date(session, date(2026, 12, 20))

            assert DemoCalendarClockService.get_simulated_date_from_session(session) == date(2026, 12, 20)
            session.close()

    def test_resets_to_none(self, app, test_organization):
        """Setting None clears a previously-stored override."""
        with app.app_context():
            session = get_org_session(test_organization["id"])
            DemoCalendarClockService.set_simulated_date(session, date(2026, 12, 10))

            result = DemoCalendarClockService.set_simulated_date(session, None)

            assert result is None
            session.close()

    def test_per_org_isolation(self, app, test_organization):
        """Two different orgs' overrides don't leak into each other."""
        with app.app_context():
            from app import db as shared_db
            from app.core.shared.db.org_migrations import apply_org_migrations
            from app.features.membership.organization.domain.organization_model import (
                Organization,
            )

            other_org = Organization(name="Other Org", slug="other-org", pwa_enabled=True)
            shared_db.session.add(other_org)
            shared_db.session.commit()
            apply_org_migrations(other_org.id)

            session_a = get_org_session(test_organization["id"])
            session_b = get_org_session(other_org.id)

            DemoCalendarClockService.set_simulated_date(session_a, date(2026, 12, 5))

            assert (
                DemoCalendarClockService.get_simulated_date(test_organization["slug"])
                == date(2026, 12, 5)
            )
            assert (
                DemoCalendarClockService.get_simulated_date(other_org.slug) is None
            )

            session_a.close()
            session_b.close()
