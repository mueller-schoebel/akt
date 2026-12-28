"""Tests for CalendarClock.get_open_door_count."""

from datetime import UTC, date, datetime
from unittest.mock import patch

from app.core.shared.calendar_clock import CalendarClock


class TestGetOpenDoorCount:
    """Test cases for CalendarClock.get_open_door_count."""

    @patch("app.core.shared.calendar_clock.datetime")
    def test_before_december_all_doors_locked(self, mock_datetime):
        """No doors are open before December 1 of the given year."""
        mock_datetime.now.return_value = datetime(2026, 11, 30, tzinfo=UTC)

        assert CalendarClock.get_open_door_count(2026) == 0

    @patch("app.core.shared.calendar_clock.datetime")
    def test_mid_december_matches_day_of_month(self, mock_datetime):
        """During December, the open-door count equals today's day-of-month."""
        mock_datetime.now.return_value = datetime(2026, 12, 5, tzinfo=UTC)

        assert CalendarClock.get_open_door_count(2026) == 5

    @patch("app.core.shared.calendar_clock.datetime")
    def test_december_24_all_doors_open(self, mock_datetime):
        """Door 24 is open on December 24."""
        mock_datetime.now.return_value = datetime(2026, 12, 24, tzinfo=UTC)

        assert CalendarClock.get_open_door_count(2026) == 24

    @patch("app.core.shared.calendar_clock.datetime")
    def test_december_31_caps_at_24(self, mock_datetime):
        """The count never exceeds 24, even after Christmas."""
        mock_datetime.now.return_value = datetime(2026, 12, 31, tzinfo=UTC)

        assert CalendarClock.get_open_door_count(2026) == 24

    @patch("app.core.shared.calendar_clock.datetime")
    def test_year_already_passed_all_doors_open(self, mock_datetime):
        """A past Advent year is fully open (e.g. browsing calendar history)."""
        mock_datetime.now.return_value = datetime(2027, 3, 1, tzinfo=UTC)

        assert CalendarClock.get_open_door_count(2026) == 24

    @patch("app.core.shared.calendar_clock.datetime")
    def test_future_year_all_doors_locked(self, mock_datetime):
        """A future Advent year has no doors open yet."""
        mock_datetime.now.return_value = datetime(2025, 6, 1, tzinfo=UTC)

        assert CalendarClock.get_open_door_count(2026) == 0

    @patch("app.core.shared.calendar_clock.datetime")
    def test_simulated_date_overrides_real_date(self, mock_datetime):
        """An explicit simulated_date is used instead of the real UTC date."""
        mock_datetime.now.return_value = datetime(2025, 6, 1, tzinfo=UTC)

        result = CalendarClock.get_open_door_count(2026, simulated_date=date(2026, 12, 10))

        assert result == 10

    @patch("app.core.shared.calendar_clock.datetime")
    def test_simulated_date_in_a_different_year_than_requested(self, mock_datetime):
        """A simulated_date outside the requested year behaves like any other date outside it."""
        mock_datetime.now.return_value = datetime(2025, 6, 1, tzinfo=UTC)

        before = CalendarClock.get_open_door_count(2026, simulated_date=date(2025, 12, 10))
        after = CalendarClock.get_open_door_count(2026, simulated_date=date(2027, 1, 1))

        assert before == 0
        assert after == 24

    def test_simulated_date_none_falls_back_to_real_date(self):
        """Explicitly passing None behaves exactly like omitting the argument."""
        with patch("app.core.shared.calendar_clock.datetime") as mock_datetime:
            mock_datetime.now.return_value = datetime(2026, 12, 5, tzinfo=UTC)

            assert CalendarClock.get_open_door_count(2026, simulated_date=None) == 5

    def test_real_date_is_anchored_to_utc_not_server_local_time(self):
        """The real-date fallback reads the clock in UTC (HAP-31), not local time."""
        with patch("app.core.shared.calendar_clock.datetime") as mock_datetime:
            mock_datetime.now.return_value = datetime(2026, 12, 5, tzinfo=UTC)

            CalendarClock.get_open_door_count(2026)

            mock_datetime.now.assert_called_once_with(UTC)
