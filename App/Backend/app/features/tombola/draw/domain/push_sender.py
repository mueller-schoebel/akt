"""Sends Web Push notifications to every device of one account (HAP-28, HAP-43).

Two notification types exist: "you won" and "a new door is open". Each is
gated by its own per-account preference flag on `CustomerAccount`.
"""

import json
import logging
import uuid
from datetime import date

import requests
from flask import current_app
from pywebpush import WebPushException, webpush

from app import db
from app.features.membership.customer_account.domain.models import CustomerAccount
from app.features.membership.customer_account.domain.push_endpoint_policy import (
    allowed_push_hosts,
    is_host_allowed,
    push_endpoint_host,
)
from app.features.membership.customer_account.domain.push_subscription_model import (
    PushSubscription,
)
from app.features.tombola.draw.domain.push_send_guard import (
    HostCheck,
    NoRedirectSession,
    check_push_host,
)

logger = logging.getLogger(__name__)

_STALE_STATUS_CODES = {404, 410}

# pywebpush defaults to ttl=0 (the push service discards the message
# immediately if the device is offline, instead of queuing it) — a full day
# comfortably covers "won a door overnight, opens the app the next morning".
_NOTIFICATION_TTL_SECONDS = 86400


def send_win_notification(customer_account_id: uuid.UUID, org_slug: str) -> int:
    """Push a "you won today" notification to every device of one account.

    One notification is sent per browser subscription rather than per
    assignment — a customer who won multiple prizes on the same day gets
    a single, generic notification pointing at their prize list rather
    than a burst of near-identical ones.

    Args:
        customer_account_id: The account to notify.
        org_slug: The organization's public slug, used to build the
            notification's deep link into `MyPrizesScreen`.

    Returns:
        The number of subscriptions successfully notified (0-based; a
        stale/expired subscription found along the way is removed and
        doesn't count as a failure the caller needs to react to). Also
        0 when the account has opted out via `notify_on_win` (HAP-43) —
        subscriptions aren't even queried in that case.
    """
    # Intentionally German-only: there's no per-recipient locale stored
    # anywhere (CustomerAccount has no language preference), and the
    # CustomerPWA itself has no i18n locale switcher yet either — this
    # matches the PWA's current German-only UI rather than being an
    # oversight of the AGENTS.md §3 i18n convention.
    payload = {
        "title": "Du hast gewonnen! \U0001f389",
        "body": "Ein neues Türchen ist offen — schau nach, was du gewonnen hast.",
        "url": f"/kunde/{org_slug}/meine-preise",
    }
    return _send_to_account(customer_account_id, payload, "notify_on_win")


def send_door_open_notification(
    customer_account_id: uuid.UUID, org_slug: str, day: date
) -> int:
    """Push a "today's door is open" notification to every device of one account.

    Args:
        customer_account_id: The account to notify.
        org_slug: The organization's public slug, used to build the
            notification's deep link into `PublicCalendarScreen`.
        day: The calendar day whose door just opened — its day-of-month
            is the door number shown in the notification.

    Returns:
        The number of subscriptions successfully notified; 0 when the
        account has not opted in via `notify_on_door_open` (HAP-43).
    """
    # German-only for the same reason as send_win_notification's payload.
    payload = {
        "title": f"Türchen {day.day} ist offen! \U0001f384",
        "body": "Schau nach, welche Preise heute verlost wurden.",
        "url": f"/kunde/{org_slug}",
    }
    return _send_to_account(customer_account_id, payload, "notify_on_door_open")


def _send_to_account(
    customer_account_id: uuid.UUID, payload: dict[str, str], preference_attr: str
) -> int:
    account = db.session.get(CustomerAccount, customer_account_id)
    if account is not None and not getattr(account, preference_attr):
        return 0

    subscriptions = (
        db.session.query(PushSubscription)
        .filter_by(customer_account_id=customer_account_id)
        .all()
    )
    if not subscriptions:
        return 0

    serialized = json.dumps(payload)
    sent = 0
    for subscription in subscriptions:
        if _send_one(subscription, serialized):
            sent += 1
    return sent


def _endpoint_is_safe_to_post(endpoint: str) -> bool:
    """Send-time SSRF guard (#993, audit F-4).

    Re-checks the allowlist (rows stored before it existed may hold any
    host) and refuses a host resolving to a non-public address. The row
    is left in place, not deleted: an allowlist or DNS hiccup must not
    silently drop a customer's device. Policy violations and transient DNS
    failures are logged differently so alerts can tell them apart.
    """
    host = push_endpoint_host(endpoint)
    if host is None or not is_host_allowed(host, allowed_push_hosts()):
        logger.warning("Push endpoint refused by policy: host not on the allowlist")
        return False
    result = check_push_host(host)
    if result is HostCheck.NON_PUBLIC:
        logger.warning(
            "Push endpoint refused by policy: host resolves to a non-public address",
            extra={"push_host": host},
        )
    elif result is HostCheck.LOOKUP_FAILED:
        logger.info(
            "Push endpoint skipped: DNS lookup failed or timed out (transient)",
            extra={"push_host": host},
        )
    return result is HostCheck.PUBLIC


def _send_one(subscription: PushSubscription, payload: str) -> bool:
    if not _endpoint_is_safe_to_post(subscription.endpoint):
        return False
    try:
        webpush(
            subscription_info={
                "endpoint": subscription.endpoint,
                "keys": {"p256dh": subscription.p256dh, "auth": subscription.auth},
            },
            data=payload,
            vapid_private_key=current_app.config["VAPID_PRIVATE_KEY"],
            vapid_claims={
                "sub": f"mailto:{current_app.config['VAPID_CLAIMS_EMAIL']}"
            },
            ttl=_NOTIFICATION_TTL_SECONDS,
            timeout=10,
            # A 3xx is never followed (it would let an allowed host bounce
            # the POST elsewhere); pywebpush then reports it as a failure.
            requests_session=NoRedirectSession(),
        )
    except WebPushException as exc:
        status_code = exc.response.status_code if exc.response is not None else None
        if status_code in _STALE_STATUS_CODES:
            db.session.delete(subscription)
            db.session.commit()
        else:
            logger.warning(
                "Push notification failed",
                extra={"status_code": status_code, "webpush_message": exc.message},
            )
        return False
    except requests.exceptions.RequestException:
        # A transient network failure (DNS, TLS, timeout) reaching the push
        # service — not a statement about the subscription itself, so it's
        # logged and left in place rather than treated as stale.
        logger.warning("Push notification request failed", exc_info=True)
        return False
    else:
        return True
