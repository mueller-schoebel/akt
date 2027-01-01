"""Push-notifies customers once CalendarClock's "today" has a door and it's send time (HAP-28, HAP-43)."""

import logging
import uuid
from datetime import date, datetime
from zoneinfo import ZoneInfo

from flask import current_app
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import db
from app.core.shared.db.org_engine import get_org_session
from app.features.customer_portal.domain.demo_calendar_clock_service import (
    DemoCalendarClockService,
)
from app.features.membership.customer.domain.models import WinningNumber
from app.features.membership.customer_account.domain.models import (
    CustomerAccount,
    CustomerAccountOrgLink,
)
from app.features.membership.organization.domain.demo_feature import is_demo_org
from app.features.membership.organization.domain.organization_model import Organization
from app.features.tombola.draw.domain.draw_assignment_model import DrawAssignment
from app.features.tombola.draw.domain.draw_supersession import current_draw_ids
from app.features.tombola.draw.domain.notification_log_model import (
    NOTIFICATION_TYPE_DOOR_OPEN,
    NOTIFICATION_TYPE_WIN,
    NotificationLog,
)
from app.features.tombola.draw.domain.push_sender import (
    send_door_open_notification,
    send_win_notification,
)

logger = logging.getLogger(__name__)


def _local_now() -> datetime:
    """Return the current time in the configured notification timezone."""
    return datetime.now(ZoneInfo(current_app.config["NOTIFICATION_TIMEZONE"]))


class NotificationTriggerService:
    """Sends the daily "you won" and "new door open" pushes for each org."""

    @staticmethod
    def check_and_notify_org(org_id: uuid.UUID, org_slug: str) -> int:
        """Notify one org's customers for today, exactly once per day per type.

        Nothing is sent before `NOTIFICATION_SEND_HOUR` (org-local time,
        `NOTIFICATION_TIMEZONE`) — checked as "at or after", so a missed
        tick catches up later that day. "Today" is CalendarClock's resolved
        date (simulated override if set, otherwise the local date) — never a
        separate wall-clock check, so a demo's date slider (HAP-26) drives
        this the same way a real December day would. Days without an assignment
        in the year's current draw have no door and send nothing.

        Winners get the "you won" push. Every other account linked to the
        org that opted into `notify_on_door_open` gets the "new door open"
        push; a winner who also gets the win push is skipped for the door
        push, since the win push already announces the open door.

        An org whose customer PWA is switched off sends nothing, since both
        pushes link to its pages (#220).

        Args:
            org_id: The organization's UUID.
            org_slug: The organization's public slug.

        Returns:
            The number of push notifications successfully sent.
        """
        # AT-152 hardening: a demo org never sends real web pushes to anyone.
        if is_demo_org(org_id):
            return 0
        # Checked before _claim: switching the PWA on again the same day still sends.
        if not _is_pwa_enabled(org_id):
            return 0
        now = _local_now()
        if now.hour < current_app.config["NOTIFICATION_SEND_HOUR"]:
            return 0

        session = get_org_session(org_id)
        try:
            simulated = DemoCalendarClockService.get_simulated_date_from_session(session)
            today = simulated or now.date()

            # Fast path only — the race-safe guard against a second worker's
            # scheduler is the unique-constraint commit in _claim.
            already_sent = {
                t
                for (t,) in session.query(NotificationLog.notification_type).filter_by(
                    notified_date=today
                )
            }
            if {NOTIFICATION_TYPE_WIN, NOTIFICATION_TYPE_DOOR_OPEN} <= already_sent:
                return 0

            has_door = (
                session.query(DrawAssignment.id)
                .filter(DrawAssignment.draw_date == today, DrawAssignment.draw_result_id.in_(current_draw_ids()))
                .first()
                is not None
            )
            if not has_door:
                return 0

            winner_ids = NotificationTriggerService._winning_account_ids(session, today)

            # Claim each type BEFORE sending: releases the org transaction
            # before outbound HTTP, and a worker losing the commit skips it.
            send_win = NOTIFICATION_TYPE_WIN not in already_sent and _claim(
                session, today, NOTIFICATION_TYPE_WIN
            )
            send_door = NOTIFICATION_TYPE_DOOR_OPEN not in already_sent and _claim(
                session, today, NOTIFICATION_TYPE_DOOR_OPEN
            )
        finally:
            session.close()

        sent = 0
        if send_win:
            for account_id in winner_ids:
                sent += send_win_notification(account_id, org_slug)
        if send_door:
            for account_id in _door_open_recipient_ids(org_id, winner_ids):
                sent += send_door_open_notification(account_id, org_slug, today)
        return sent

    @staticmethod
    def _winning_account_ids(session: Session, today: date) -> set[uuid.UUID]:
        winning_numbers = {
            number
            for (number,) in session.query(DrawAssignment.winning_number).filter(
                DrawAssignment.draw_date == today,
                DrawAssignment.winning_number.isnot(None),
                DrawAssignment.draw_result_id.in_(current_draw_ids()),
            )
        }
        if not winning_numbers:
            return set()
        rows = session.query(WinningNumber).filter(
            WinningNumber.number.in_(winning_numbers), WinningNumber.year == today.year
        )
        return {
            wn.customer.portal_account_id
            for wn in rows
            if wn.customer and wn.customer.portal_account_id
        }

    @staticmethod
    def check_and_notify_all_orgs() -> int:
        """Run `check_and_notify_org` for every active organization.

        A failure in one org is logged and skipped rather than aborting
        the rest — one org's bad data must not block every other org.

        Returns:
            The total number of push notifications successfully sent
            across every org.
        """
        total_sent = 0
        organizations = Organization.query.filter(
            Organization.deleted_at.is_(None)
        ).all()
        for organization in organizations:
            try:
                total_sent += NotificationTriggerService.check_and_notify_org(
                    organization.id, organization.slug
                )
            except Exception:
                logger.exception(
                    "Notification trigger failed for one org",
                    extra={"organization_id": str(organization.id)},
                )
        return total_sent


def _is_pwa_enabled(org_id: uuid.UUID) -> bool:
    return bool(db.session.query(Organization.pwa_enabled).filter(Organization.id == org_id).scalar())


def _claim(session: Session, today: date, notification_type: str) -> bool:
    session.add(NotificationLog(notified_date=today, notification_type=notification_type))
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        return False
    return True


def _door_open_recipient_ids(
    org_id: uuid.UUID, winner_ids: set[uuid.UUID]
) -> list[uuid.UUID]:
    rows = (
        db.session.query(CustomerAccount.id, CustomerAccount.notify_on_win)
        .join(
            CustomerAccountOrgLink,
            CustomerAccountOrgLink.customer_account_id == CustomerAccount.id,
        )
        .filter(
            CustomerAccountOrgLink.organization_id == org_id,
            CustomerAccount.notify_on_door_open.is_(True),
        )
        .all()
    )
    return [
        account_id
        for account_id, notify_on_win in rows
        if not (account_id in winner_ids and notify_on_win)
    ]
