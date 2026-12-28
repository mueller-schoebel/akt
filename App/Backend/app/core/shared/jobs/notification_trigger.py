"""In-process scheduled job: daily "you won" / "new door open" pushes (HAP-28, HAP-43).

Runs inside APScheduler's BackgroundScheduler (registered in
app/__init__.py's create_app()), same mechanism as org_retention.py/
demo_org_expiry.py. Polls on a short interval since HAP-28 AC3 requires
this to react promptly during a live demo where an admin advances
CalendarClock's date slider (US-4.2). Nothing is sent before
NOTIFICATION_SEND_HOUR (org-local time); after that, a short poll interval
is just "how soon after the date changes do we notice," not a source of
duplicate notifications (NotificationLog makes each org/day/type
idempotent regardless of how often this fires).
"""

from flask import Flask

from app.features.tombola.draw.domain.notification_trigger_service import (
    NotificationTriggerService,
)


def run_check_and_send_notifications(app: Flask) -> None:
    """Send today's pushes, for every org, exactly once per calendar day per type.

    Args:
        app: The Flask application (needed for an app context — this runs
            outside any request).
    """
    with app.app_context():
        NotificationTriggerService.check_and_notify_all_orgs()
