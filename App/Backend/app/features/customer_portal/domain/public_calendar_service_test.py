"""Tests for PublicCalendarService."""

from datetime import UTC, date, datetime
from unittest.mock import patch

import pytest

from app.core.shared.db.org_engine import get_org_session
from app.core.shared.exceptions import NotFoundError
from app.features.customer_portal.domain.demo_calendar_clock_service import (
    DemoCalendarClockService,
)
from app.features.customer_portal.domain.public_calendar_service import (
    PublicCalendarService,
)
from app.features.membership.donator.domain.models import Donator
from app.features.tombola.draw.domain.draw_assignment_model import DrawAssignment
from app.features.tombola.draw.domain.draw_model import DrawResult
from app.features.tombola.draw.domain.draw_supersession import mark_superseded
from app.features.tombola.item.domain.item_model import Item
from app.features.tombola.year.domain.year_metadata_model import YearMetadata


def _make_item(session, year, name="Adventskranz", donator_name="Bäckerei Müller"):
    """Create and flush a donator + item pair, returning the item."""
    donator = Donator(name=donator_name)
    session.add(donator)
    session.flush()

    item = Item(
        name=name,
        quantity=1,
        donator_id=donator.id,
        year=year,
        unit_price=25,
    )
    session.add(item)
    session.flush()
    return item


def _seed_calendar_data(org_id, year):
    """Seed one donator, one item, one draw result/assignment for day 3."""
    session = get_org_session(org_id)

    year_metadata = YearMetadata(year=year, highest_ticket_number=999)
    session.add(year_metadata)
    session.flush()

    item = _make_item(session, year)

    draw_result = DrawResult(year=year)
    session.add(draw_result)
    session.flush()

    assignment = DrawAssignment(
        draw_result_id=draw_result.id,
        item_id=item.id,
        draw_date=date(year, 12, 3),
        winning_number=42,
    )
    session.add(assignment)
    session.commit()
    session.close()


class TestPublicCalendarServiceGetCalendar:
    """Test cases for PublicCalendarService.get_calendar."""

    @patch("app.features.customer_portal.domain.public_calendar_service.CalendarClock")
    def test_returns_24_doors_locked_after_open_count(
        self, mock_clock, app, test_organization
    ):
        """Doors beyond the open count are locked and carry no data fields."""
        with app.app_context():
            year = 2026
            _seed_calendar_data(test_organization["id"], year)
            mock_clock.get_open_door_count.return_value = 3

            doors = PublicCalendarService.get_calendar(
                test_organization["slug"], year
            )

            assert len(doors) == 24
            assert doors[2] == {
                "day": 3,
                "locked": False,
                "prizes": [
                    {
                        "sponsor_name": "Bäckerei Müller",
                        "item_name": "Adventskranz",
                        "winning_number": 42,
                    }
                ],
            }
            assert doors[3] == {"day": 4, "locked": True}
            assert set(doors[3].keys()) == {"day", "locked"}

    @patch("app.features.customer_portal.domain.public_calendar_service.CalendarClock")
    def test_open_door_with_no_assignment_has_empty_prizes(
        self, mock_clock, app, test_organization
    ):
        """An open day with nothing drawn yet reports an empty prizes list."""
        with app.app_context():
            year = 2026
            _seed_calendar_data(test_organization["id"], year)
            mock_clock.get_open_door_count.return_value = 3

            doors = PublicCalendarService.get_calendar(
                test_organization["slug"], year
            )

            assert doors[0] == {
                "day": 1,
                "locked": False,
                "prizes": [],
            }

    @patch("app.features.customer_portal.domain.public_calendar_service.CalendarClock")
    def test_multiple_assignments_on_same_day_all_returned(
        self, mock_clock, app, test_organization
    ):
        """A day with several assignments returns all of them, not just one."""
        with app.app_context():
            year = 2026
            session = get_org_session(test_organization["id"])
            session.add(YearMetadata(year=year, highest_ticket_number=999))
            session.flush()

            item_a = _make_item(session, year, name="Adventskranz", donator_name="Bäckerei Müller")
            item_b = _make_item(session, year, name="Gutschein", donator_name="Buchhandlung Schmidt")

            draw_result = DrawResult(year=year)
            session.add(draw_result)
            session.flush()

            session.add_all(
                [
                    DrawAssignment(
                        draw_result_id=draw_result.id,
                        item_id=item_a.id,
                        draw_date=date(year, 12, 5),
                        winning_number=10,
                    ),
                    DrawAssignment(
                        draw_result_id=draw_result.id,
                        item_id=item_b.id,
                        draw_date=date(year, 12, 5),
                        winning_number=11,
                    ),
                ]
            )
            session.commit()
            session.close()

            mock_clock.get_open_door_count.return_value = 24

            doors = PublicCalendarService.get_calendar(
                test_organization["slug"], year
            )

            day_5_prizes = doors[4]["prizes"]
            assert len(day_5_prizes) == 2
            winning_numbers = {p["winning_number"] for p in day_5_prizes}
            assert winning_numbers == {10, 11}

    @patch("app.features.customer_portal.domain.public_calendar_service.CalendarClock")
    def test_zero_winning_number_sentinel_omitted(
        self, mock_clock, app, test_organization
    ):
        """An assignment with the '0 = no winner' sentinel is omitted from prizes."""
        with app.app_context():
            year = 2026
            session = get_org_session(test_organization["id"])
            session.add(YearMetadata(year=year, highest_ticket_number=999))
            session.flush()

            item = _make_item(session, year)

            draw_result = DrawResult(year=year)
            session.add(draw_result)
            session.flush()

            session.add(
                DrawAssignment(
                    draw_result_id=draw_result.id,
                    item_id=item.id,
                    draw_date=date(year, 12, 6),
                    winning_number=0,
                )
            )
            session.commit()
            session.close()

            mock_clock.get_open_door_count.return_value = 24

            doors = PublicCalendarService.get_calendar(
                test_organization["slug"], year
            )

            assert doors[5] == {"day": 6, "locked": False, "prizes": []}

    @patch("app.features.customer_portal.domain.public_calendar_service.CalendarClock")
    def test_year_with_metadata_but_no_draw_result_has_empty_prizes(
        self, mock_clock, app, test_organization
    ):
        """A YearMetadata row without a DrawResult yet is not an error."""
        with app.app_context():
            year = 2026
            session = get_org_session(test_organization["id"])
            session.add(YearMetadata(year=year, highest_ticket_number=999))
            session.commit()
            session.close()

            mock_clock.get_open_door_count.return_value = 10

            doors = PublicCalendarService.get_calendar(
                test_organization["slug"], year
            )

            assert len(doors) == 24
            for day in range(1, 11):
                assert doors[day - 1] == {
                    "day": day,
                    "locked": False,
                    "prizes": [],
                }

    @patch("app.features.customer_portal.domain.public_calendar_service.CalendarClock")
    def test_redraw_only_uses_latest_draw_result(
        self, mock_clock, app, test_organization
    ):
        """When a year has two DrawResults, only the latest one's assignments count."""
        with app.app_context():
            year = 2026
            session = get_org_session(test_organization["id"])
            session.add(YearMetadata(year=year, highest_ticket_number=999))
            session.flush()

            item_old = _make_item(session, year, name="Alter Preis", donator_name="Alter Sponsor")
            item_new = _make_item(session, year, name="Neuer Preis", donator_name="Neuer Sponsor")

            old_draw = DrawResult(year=year)
            session.add(old_draw)
            session.flush()
            old_draw.draw_at = datetime(2026, 11, 1)

            new_draw = DrawResult(year=year)
            session.add(new_draw)
            session.flush()
            new_draw.draw_at = datetime(2026, 11, 2)

            session.add(
                DrawAssignment(
                    draw_result_id=old_draw.id,
                    item_id=item_old.id,
                    draw_date=date(year, 12, 7),
                    winning_number=99,
                )
            )
            session.add(
                DrawAssignment(
                    draw_result_id=new_draw.id,
                    item_id=item_new.id,
                    draw_date=date(year, 12, 7),
                    winning_number=100,
                )
            )
            session.commit()
            session.close()

            mock_clock.get_open_door_count.return_value = 24

            doors = PublicCalendarService.get_calendar(
                test_organization["slug"], year
            )

            day_7_prizes = doors[6]["prizes"]
            assert len(day_7_prizes) == 1
            assert day_7_prizes[0]["winning_number"] == 100
            assert day_7_prizes[0]["item_name"] == "Neuer Preis"

    def test_unknown_org_slug_raises_not_found(self, app):
        """An unknown org slug propagates organization.not_found."""
        with app.app_context(), pytest.raises(NotFoundError) as exc_info:
            PublicCalendarService.get_calendar("does-not-exist", 2026)

        assert exc_info.value.error_code == "organization.not_found"

    def test_unknown_year_raises_calendar_year_not_found(self, app, test_organization):
        """A year with no YearMetadata raises calendar.year_not_found."""
        with app.app_context(), pytest.raises(NotFoundError) as exc_info:
            PublicCalendarService.get_calendar(test_organization["slug"], 1999)

        assert exc_info.value.error_code == "calendar.year_not_found"

    @patch("app.features.customer_portal.domain.public_calendar_service.CalendarClock")
    def test_no_customer_or_pii_field_ever_appears(
        self, mock_clock, app, test_organization
    ):
        """No door dict ever contains a customer/PII-shaped key."""
        with app.app_context():
            year = 2026
            _seed_calendar_data(test_organization["id"], year)
            mock_clock.get_open_door_count.return_value = 24

            doors = PublicCalendarService.get_calendar(
                test_organization["slug"], year
            )

            pii_keys = {"customer_id", "customer_name", "customer_address", "address"}
            for door in doors:
                assert not (set(door.keys()) & pii_keys)
                for prize in door.get("prizes", []):
                    assert not (set(prize.keys()) & pii_keys)

    @patch("app.features.customer_portal.domain.public_calendar_service.CalendarClock")
    def test_defaults_to_current_year_when_year_omitted(
        self, mock_clock, app, test_organization
    ):
        """Omitting `year` resolves to the real current year (HAP-20)."""
        with app.app_context():
            current_year = datetime.now(UTC).year
            _seed_calendar_data(test_organization["id"], current_year)
            mock_clock.get_open_door_count.return_value = 3

            doors = PublicCalendarService.get_calendar(test_organization["slug"])

            assert len(doors) == 24
            assert doors[2]["prizes"] == [
                {
                    "sponsor_name": "Bäckerei Müller",
                    "item_name": "Adventskranz",
                    "winning_number": 42,
                }
            ]

    def test_respects_a_stored_demo_calendar_override(self, app, test_organization):
        """A demo org's simulated_date override determines which doors are open.

        Deliberately does NOT mock CalendarClock — this proves the real
        integration between PublicCalendarService, DemoCalendarClockService,
        and CalendarClock, not just that a mock was called correctly.
        """
        with app.app_context():
            year = 2026
            _seed_calendar_data(test_organization["id"], year)

            session = get_org_session(test_organization["id"])
            DemoCalendarClockService.set_simulated_date(session, date(year, 12, 10))
            session.close()

            doors = PublicCalendarService.get_calendar(
                test_organization["slug"], year
            )

            assert doors[9]["locked"] is False  # day 10
            assert doors[10]["locked"] is True  # day 11

    @patch("app.features.customer_portal.domain.public_calendar_service.CalendarClock")
    def test_superseded_draw_is_never_shown(self, mock_clock, app, test_organization):
        """The marker decides, not the timestamps of the draws."""
        with app.app_context():
            year = 2026
            session = get_org_session(test_organization["id"])
            session.add(YearMetadata(year=year, highest_ticket_number=999))
            session.flush()
            item = _make_item(session, year, name="Preis", donator_name="Sponsor")
            same_time = datetime(2026, 11, 1)
            for number in (99, 100):
                mark_superseded(session, year)
                draw = DrawResult(year=year, draw_at=same_time)
                session.add(draw)
                session.flush()
                session.add(
                    DrawAssignment(
                        draw_result_id=draw.id,
                        item_id=item.id,
                        draw_date=date(year, 12, 7),
                        winning_number=number,
                    )
                )
            session.commit()
            session.close()
            mock_clock.get_open_door_count.return_value = 24

            doors = PublicCalendarService.get_calendar(test_organization["slug"], year)

            assert [p["winning_number"] for p in doors[6]["prizes"]] == [100]
