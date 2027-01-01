"""Tests for NotificationTriggerService."""

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy.exc import IntegrityError

from app import db
from app.core.shared.db.org_engine import get_org_session
from app.features.customer_portal.domain.demo_calendar_clock_service import (
    DemoCalendarClockService,
)
from app.features.membership.customer.domain.models import Customer, WinningNumber
from app.features.membership.customer_account.domain.models import (
    CustomerAccountOrgLink,
)
from app.features.membership.customer_account.domain.services import (
    CustomerAccountService,
)
from app.features.membership.donator.domain.models import Donator
from app.features.membership.organization.domain.organization_model import Organization
from app.features.tombola.draw.domain import notification_trigger_service
from app.features.tombola.draw.domain.draw_assignment_model import DrawAssignment
from app.features.tombola.draw.domain.draw_model import DrawResult
from app.features.tombola.draw.domain.draw_supersession import mark_superseded
from app.features.tombola.draw.domain.notification_log_model import NotificationLog
from app.features.tombola.draw.domain.notification_trigger_service import (
    NotificationTriggerService,
)
from app.features.tombola.item.domain.item_model import Item

TODAY = date(2026, 12, 3)
BERLIN = ZoneInfo("Europe/Berlin")
_MODULE = "app.features.tombola.draw.domain.notification_trigger_service"


class _RacingCommitSession:
    """Wraps a real Session; every commit after adding a NotificationLog raises IntegrityError.

    Simulates a concurrent worker's scheduler having already committed the
    same (org, day, type) claims in the gap between this run's fast-path
    existence check and its own commit — every other operation goes
    straight through to the real, underlying session.
    """

    def __init__(self, real_session):
        self._real = real_session
        self._pending_log_add = False

    def add(self, instance):
        if isinstance(instance, NotificationLog):
            self._pending_log_add = True
        else:
            self._real.add(instance)

    def commit(self):
        if self._pending_log_add:
            self._pending_log_add = False
            raise IntegrityError("insert", {}, Exception("duplicate key"))
        self._real.commit()

    def __getattr__(self, name):
        return getattr(self._real, name)


def _seed_winner(org_id, portal_account_id=None, draw_date=TODAY, number=7):
    session = get_org_session(org_id)
    donator = Donator(name="Bäckerei Müller")
    session.add(donator)
    session.flush()
    item = Item(name="Adventskranz", quantity=1, donator_id=donator.id, year=draw_date.year, unit_price=25)
    session.add(item)
    draw_result = DrawResult(year=draw_date.year)
    session.add(draw_result)
    session.flush()
    customer = Customer(first_name="Erika", last_name="Muster", portal_account_id=portal_account_id)
    session.add(customer)
    session.flush()
    wn = WinningNumber(customer_id=customer.id, number=number, year=draw_date.year)
    session.add(wn)
    session.flush()
    assignment = DrawAssignment(
        draw_result_id=draw_result.id,
        item_id=item.id,
        draw_date=draw_date,
        winning_number=number,
        status="offen",
    )
    session.add(assignment)
    session.commit()
    session.close()


def _register_linked_account(org_id, email, notify_on_win=True, notify_on_door_open=False):
    account = CustomerAccountService.register(email=email, password="SecurePass123!")
    account.notify_on_win = notify_on_win
    account.notify_on_door_open = notify_on_door_open
    db.session.add(CustomerAccountOrgLink(customer_account_id=account.id, organization_id=org_id))
    db.session.commit()
    return account


def _freeze_now(mocker, day: date = TODAY, hour: int = 10) -> None:
    mocker.patch(
        f"{_MODULE}._local_now",
        return_value=datetime.combine(day, time(hour, 0), tzinfo=BERLIN),
    )


@pytest.fixture
def send_mocks(mocker):
    """Patch both push senders; each reports one successful send per call."""
    return (
        mocker.patch(f"{_MODULE}.send_win_notification", return_value=1),
        mocker.patch(f"{_MODULE}.send_door_open_notification", return_value=1),
    )


def _run(org):
    return NotificationTriggerService.check_and_notify_org(org["id"], org["slug"])


def _logged_types(org_id, day=TODAY):
    session = get_org_session(org_id)
    types = {log.notification_type for log in session.query(NotificationLog).filter_by(notified_date=day)}
    session.close()
    return types


class TestWinNotifications:
    """The "you won" push path of check_and_notify_org."""

    def test_notifies_the_linked_account_for_todays_winner(self, app, test_organization, mocker, send_mocks):
        """A winner linked to a CustomerAccount triggers exactly one win send."""
        with app.app_context():
            account = CustomerAccountService.register(email="buyer@example.com", password="SecurePass123!")
            _seed_winner(test_organization["id"], portal_account_id=account.id)
            _freeze_now(mocker)

            sent = _run(test_organization)

            assert sent == 1
            send_mocks[0].assert_called_once_with(account.id, test_organization["slug"])

    def test_skips_a_customer_with_no_linked_account(self, app, test_organization, mocker, send_mocks):
        """A winner with no portal_account_id (walk-in customer) is never notified."""
        with app.app_context():
            _seed_winner(test_organization["id"], portal_account_id=None)
            _freeze_now(mocker)

            assert _run(test_organization) == 0
            send_mocks[0].assert_not_called()

    def test_ignores_assignments_from_a_different_day(self, app, test_organization, mocker, send_mocks):
        """Only assignments whose draw_date matches today are considered."""
        with app.app_context():
            account = CustomerAccountService.register(email="buyer@example.com", password="SecurePass123!")
            _seed_winner(test_organization["id"], portal_account_id=account.id, draw_date=TODAY - timedelta(days=1))
            _freeze_now(mocker)

            assert _run(test_organization) == 0
            send_mocks[0].assert_not_called()

    def test_uses_the_simulated_calendar_clock_date_when_set(self, app, test_organization, mocker, send_mocks):
        """A demo org's CalendarClock override drives "today", not the real date."""
        with app.app_context():
            account = CustomerAccountService.register(email="buyer@example.com", password="SecurePass123!")
            simulated = date(2026, 12, 10)
            _seed_winner(test_organization["id"], portal_account_id=account.id, draw_date=simulated)
            session = get_org_session(test_organization["id"])
            DemoCalendarClockService.set_simulated_date(session, simulated)
            session.close()
            _freeze_now(mocker)  # real "today" is NOT the simulated day

            assert _run(test_organization) == 1
            send_mocks[0].assert_called_once_with(account.id, test_organization["slug"])


class TestSendTimeAndIdempotency:
    """Send-hour gate, door-existence gate and per-type claims."""

    def test_sends_nothing_before_the_send_hour(self, app, test_organization, mocker, send_mocks):
        """Before NOTIFICATION_SEND_HOUR nothing is sent and no day is claimed."""
        with app.app_context():
            account = CustomerAccountService.register(email="buyer@example.com", password="SecurePass123!")
            _seed_winner(test_organization["id"], portal_account_id=account.id)
            _freeze_now(mocker, hour=app.config["NOTIFICATION_SEND_HOUR"] - 1)

            assert _run(test_organization) == 0
            send_mocks[0].assert_not_called()
            assert _logged_types(test_organization["id"]) == set()

    def test_sends_exactly_at_the_send_hour(self, app, test_organization, mocker, send_mocks):
        """The send hour itself is inclusive."""
        with app.app_context():
            account = CustomerAccountService.register(email="buyer@example.com", password="SecurePass123!")
            _seed_winner(test_organization["id"], portal_account_id=account.id)
            _freeze_now(mocker, hour=app.config["NOTIFICATION_SEND_HOUR"])

            assert _run(test_organization) == 1

    def test_sends_nothing_on_a_day_without_a_door(self, app, test_organization, mocker, send_mocks):
        """No draw assignment today means no door: nothing sent, nothing claimed."""
        with app.app_context():
            _register_linked_account(test_organization["id"], "fan@example.com", notify_on_door_open=True)
            _freeze_now(mocker)

            assert _run(test_organization) == 0
            send_mocks[1].assert_not_called()
            assert _logged_types(test_organization["id"]) == set()

    def test_is_idempotent_per_type_for_the_same_day(self, app, test_organization, mocker, send_mocks):
        """A second run for the same day sends nothing more; one log row per type."""
        with app.app_context():
            account = _register_linked_account(test_organization["id"], "buyer@example.com", notify_on_door_open=True)
            _seed_winner(test_organization["id"], portal_account_id=account.id)
            _register_linked_account(test_organization["id"], "fan@example.com", notify_on_door_open=True)
            _freeze_now(mocker)

            first = _run(test_organization)
            second = _run(test_organization)

            assert first == 2  # buyer: win push only, fan: door push
            assert second == 0
            assert _logged_types(test_organization["id"]) == {"win", "door_open"}

    def test_backs_off_when_another_worker_wins_the_claim_race(self, app, test_organization, mocker, send_mocks):
        """An IntegrityError on the claim commits (a concurrent worker won them) is not fatal."""
        with app.app_context():
            account = CustomerAccountService.register(email="buyer@example.com", password="SecurePass123!")
            _seed_winner(test_organization["id"], portal_account_id=account.id)
            _register_linked_account(test_organization["id"], "fan@example.com", notify_on_door_open=True)
            _freeze_now(mocker)
            proxy = _RacingCommitSession(get_org_session(test_organization["id"]))
            mocker.patch(f"{_MODULE}.get_org_session", return_value=proxy)

            assert _run(test_organization) == 0
            send_mocks[0].assert_not_called()
            send_mocks[1].assert_not_called()

    def test_uses_the_org_local_date_not_utc(self, app, test_organization, mocker, send_mocks):
        """00:30 in Berlin is still the previous day in UTC — the Berlin date wins."""
        with app.app_context():
            account = CustomerAccountService.register(email="buyer@example.com", password="SecurePass123!")
            _seed_winner(test_organization["id"], portal_account_id=account.id)
            mocker.patch.dict(app.config, {"NOTIFICATION_SEND_HOUR": 0})
            _freeze_now(mocker, hour=0)

            assert _run(test_organization) == 1

    def test_local_now_uses_the_configured_timezone(self, app):
        """_local_now is timezone-aware in NOTIFICATION_TIMEZONE."""
        with app.app_context():
            assert notification_trigger_service._local_now().tzinfo == ZoneInfo(app.config["NOTIFICATION_TIMEZONE"])


class TestDoorOpenNotifications:
    """The "new door open" push path of check_and_notify_org."""

    def test_notifies_only_opted_in_accounts_linked_to_the_org(self, app, test_organization, mocker, send_mocks):
        """Opted-in linked accounts get the push; opted-out or unlinked ones don't."""
        with app.app_context():
            _seed_winner(test_organization["id"], portal_account_id=None)
            fan = _register_linked_account(test_organization["id"], "fan@example.com", notify_on_door_open=True)
            _register_linked_account(test_organization["id"], "quiet@example.com", notify_on_door_open=False)
            unlinked = CustomerAccountService.register(email="other@example.com", password="SecurePass123!")
            unlinked.notify_on_door_open = True
            db.session.commit()
            _freeze_now(mocker)

            assert _run(test_organization) == 1
            send_mocks[1].assert_called_once_with(fan.id, test_organization["slug"], TODAY)

    def test_skips_a_winner_who_already_gets_the_win_push(self, app, test_organization, mocker, send_mocks):
        """A winner with notify_on_win gets only the win push, not both."""
        with app.app_context():
            winner = _register_linked_account(test_organization["id"], "buyer@example.com", notify_on_door_open=True)
            _seed_winner(test_organization["id"], portal_account_id=winner.id)
            _freeze_now(mocker)

            assert _run(test_organization) == 1
            send_mocks[0].assert_called_once_with(winner.id, test_organization["slug"])
            send_mocks[1].assert_not_called()

    def test_notifies_a_winner_who_opted_out_of_win_pushes(self, app, test_organization, mocker, send_mocks):
        """A winner with win pushes off but door pushes on still gets the door push."""
        with app.app_context():
            winner = _register_linked_account(
                test_organization["id"], "buyer@example.com", notify_on_win=False, notify_on_door_open=True
            )
            _seed_winner(test_organization["id"], portal_account_id=winner.id)
            _freeze_now(mocker)

            _run(test_organization)

            send_mocks[1].assert_called_once_with(winner.id, test_organization["slug"], TODAY)


def _supersede(org_id, year=2026):
    """Mark the year's draws seeded so far as superseded."""
    session = get_org_session(org_id)
    mark_superseded(session, year)
    session.commit()
    session.close()


class TestSupersededDraws:
    """Only the year's current draw triggers pushes."""

    def test_only_winners_of_the_current_draw_are_notified(
        self, app, test_organization, mocker, send_mocks
    ):
        """The current draw's winner gets the win push, others the door push."""
        with app.app_context():
            old = _register_linked_account(
                test_organization["id"], "old@example.com", notify_on_door_open=True
            )
            new = _register_linked_account(test_organization["id"], "new@example.com")
            _seed_winner(test_organization["id"], portal_account_id=old.id, number=7)
            _supersede(test_organization["id"])
            _seed_winner(test_organization["id"], portal_account_id=new.id, number=8)
            _freeze_now(mocker)

            _run(test_organization)

            send_mocks[0].assert_called_once_with(new.id, test_organization["slug"])
            assert [c.args[0] for c in send_mocks[1].call_args_list] == [old.id]

    def test_a_day_only_in_a_superseded_draw_has_no_door(
        self, app, test_organization, mocker, send_mocks
    ):
        """Nothing is sent or logged for such a day."""
        with app.app_context():
            account = _register_linked_account(
                test_organization["id"], "door@example.com", notify_on_door_open=True
            )
            _seed_winner(test_organization["id"], portal_account_id=account.id)
            _supersede(test_organization["id"])
            _freeze_now(mocker)

            assert _run(test_organization) == 0
            send_mocks[0].assert_not_called()
            send_mocks[1].assert_not_called()
            assert not _logged_types(test_organization["id"])


class TestCheckAndNotifyAllOrgs:
    """Test cases for NotificationTriggerService.check_and_notify_all_orgs."""

    def test_isolates_a_failure_in_one_org_from_the_rest(self, app, test_organization, mocker):
        """One org raising doesn't stop the others from being checked."""
        with app.app_context():
            check_mock = mocker.patch(
                f"{_MODULE}.NotificationTriggerService.check_and_notify_org",
                side_effect=RuntimeError("boom"),
            )

            total = NotificationTriggerService.check_and_notify_all_orgs()

            assert total == 0
            check_mock.assert_called()


class TestDemoOrgSendsNoPushes:
    """AT-152 hardening: a demo org never sends web pushes, even with a winner who opted in."""

    def test_demo_org_sends_nothing_even_with_a_linked_winner(self, app, test_organization, mocker, send_mocks):
        with app.app_context():
            account = CustomerAccountService.register(email="demo-buyer@example.com", password="SecurePass123!")
            _seed_winner(test_organization["id"], portal_account_id=account.id)
            _freeze_now(mocker)
            organization = db.session.get(Organization, test_organization["id"])
            organization.is_demo = True
            db.session.commit()

            sent = _run(test_organization)

            assert sent == 0
            send_mocks[0].assert_not_called()
            send_mocks[1].assert_not_called()
            assert _logged_types(test_organization["id"]) == set()


class TestPwaDisabledOrgSendsNoPushes:
    """The pushes link to the customer PWA, so an org with it switched off sends none (#220)."""

    def test_nothing_is_sent_until_the_pwa_is_switched_on_again(
        self, app, test_organization, mocker, send_mocks
    ):
        """Off: no win or door push and no log row, so switching on the same day still sends."""
        org_id = test_organization["id"]
        with app.app_context():
            winner = _register_linked_account(org_id, "off-winner@example.com")
            _register_linked_account(org_id, "off-door@example.com", notify_on_door_open=True)
            _seed_winner(org_id, portal_account_id=winner.id)
            _freeze_now(mocker)
            _set_pwa_enabled(org_id, False)

            assert NotificationTriggerService.check_and_notify_all_orgs() == 0
            send_mocks[0].assert_not_called()
            send_mocks[1].assert_not_called()
            assert _logged_types(org_id) == set()

            _set_pwa_enabled(org_id, True)

            assert NotificationTriggerService.check_and_notify_all_orgs() == 2


def _set_pwa_enabled(org_id, enabled):
    db.session.get(Organization, org_id).pwa_enabled = enabled
    db.session.commit()
