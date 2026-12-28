"""Tests for the HAP-28 notification-trigger job."""

from app.core.shared.jobs.notification_trigger import run_check_and_send_notifications


class TestRunCheckAndSendNotifications:
    """Test cases for run_check_and_send_notifications."""

    def test_delegates_to_the_service_inside_an_app_context(self, app, mocker):
        """The job calls NotificationTriggerService.check_and_notify_all_orgs once."""
        check_mock = mocker.patch(
            "app.core.shared.jobs.notification_trigger.NotificationTriggerService."
            "check_and_notify_all_orgs",
            return_value=3,
        )

        run_check_and_send_notifications(app)

        check_mock.assert_called_once_with()
