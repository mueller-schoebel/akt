"""Tests for send_win_notification / send_door_open_notification / push_sender."""

import json
import logging
from datetime import date

import pytest
import requests
from pywebpush import WebPushException

from app import db
from app.features.membership.customer_account.domain.push_subscription_model import (
    PushSubscription,
)
from app.features.membership.customer_account.domain.push_subscription_service import (
    PushSubscriptionService,
)
from app.features.membership.customer_account.domain.services import (
    CustomerAccountService,
)
from app.features.tombola.draw.domain.push_send_guard import HostCheck
from app.features.tombola.draw.domain.push_sender import (
    send_door_open_notification,
    send_win_notification,
)

_RESOLVER = "app.features.tombola.draw.domain.push_sender.check_push_host"


@pytest.fixture(autouse=True)
def _public_dns(mocker):
    """Keep the send-time DNS guard offline: every host resolves publicly by default."""
    return mocker.patch(_RESOLVER, return_value=HostCheck.PUBLIC)


class TestSendDoorOpenNotification:
    """Test cases for send_door_open_notification."""

    def test_is_not_sent_by_default(self, app, mocker):
        """Door-open pushes are opt-in: a fresh account gets nothing."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="buyer@example.com", password="SecurePass123!"
            )
            PushSubscriptionService.subscribe(
                account.id, "https://fcm.googleapis.com/fcm/send/device1", "key1", "auth1"
            )
            webpush_mock = mocker.patch("app.features.tombola.draw.domain.push_sender.webpush")

            sent = send_door_open_notification(account.id, "test-org", date(2026, 12, 5))

            assert sent == 0
            webpush_mock.assert_not_called()

    def test_sends_the_door_number_and_calendar_link_when_opted_in(self, app, mocker):
        """An opted-in account gets a payload naming today's door and linking the calendar."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="buyer@example.com", password="SecurePass123!"
            )
            PushSubscriptionService.subscribe(
                account.id, "https://fcm.googleapis.com/fcm/send/device1", "key1", "auth1"
            )
            account.notify_on_door_open = True
            account.notify_on_win = False  # the door push must not depend on the win flag
            db.session.commit()
            webpush_mock = mocker.patch("app.features.tombola.draw.domain.push_sender.webpush")

            sent = send_door_open_notification(account.id, "test-org", date(2026, 12, 5))

            assert sent == 1
            payload = json.loads(webpush_mock.call_args.kwargs["data"])
            assert "5" in payload["title"]
            assert payload["url"] == "/kunde/test-org"


class TestSendWinNotification:
    """Test cases for send_win_notification."""

    def test_returns_zero_when_the_account_has_no_subscriptions(self, app):
        """An account with no subscriptions is a no-op, not an error."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="buyer@example.com", password="SecurePass123!"
            )

            sent = send_win_notification(account.id, "test-org")

            assert sent == 0

    def test_skips_sending_when_win_notifications_are_disabled(self, app, mocker):
        """An account with notify_on_win=False is never sent the win push."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="buyer@example.com", password="SecurePass123!"
            )
            PushSubscriptionService.subscribe(
                account.id, "https://fcm.googleapis.com/fcm/send/device1", "key1", "auth1"
            )
            account.notify_on_win = False
            db.session.commit()
            webpush_mock = mocker.patch("app.features.tombola.draw.domain.push_sender.webpush")

            sent = send_win_notification(account.id, "test-org")

            assert sent == 0
            webpush_mock.assert_not_called()

    def test_sends_one_notification_per_subscription(self, app, mocker):
        """Every subscribed device gets one call to webpush()."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="buyer@example.com", password="SecurePass123!"
            )
            PushSubscriptionService.subscribe(
                account.id, "https://fcm.googleapis.com/fcm/send/device1", "key1", "auth1"
            )
            PushSubscriptionService.subscribe(
                account.id, "https://fcm.googleapis.com/fcm/send/device2", "key2", "auth2"
            )
            webpush_mock = mocker.patch("app.features.tombola.draw.domain.push_sender.webpush")

            sent = send_win_notification(account.id, "test-org")

            assert sent == 2
            assert webpush_mock.call_count == 2
            endpoints = {call.kwargs["subscription_info"]["endpoint"] for call in webpush_mock.call_args_list}
            assert endpoints == {
                "https://fcm.googleapis.com/fcm/send/device1",
                "https://fcm.googleapis.com/fcm/send/device2",
            }

    def test_removes_a_stale_subscription_on_410(self, app, mocker):
        """A 410 Gone response deletes the subscription and doesn't count as sent."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="buyer@example.com", password="SecurePass123!"
            )
            PushSubscriptionService.subscribe(
                account.id, "https://fcm.googleapis.com/fcm/send/gone", "key", "auth"
            )
            response = mocker.Mock(status_code=410)
            mocker.patch(
                "app.features.tombola.draw.domain.push_sender.webpush",
                side_effect=WebPushException("gone", response=response),
            )

            sent = send_win_notification(account.id, "test-org")

            assert sent == 0
            remaining = (
                PushSubscription.query.filter_by(endpoint="https://fcm.googleapis.com/fcm/send/gone")
                .count()
            )
            assert remaining == 0

    def test_keeps_the_subscription_on_a_non_stale_failure(self, app, mocker):
        """A transient failure (e.g. 500) leaves the subscription in place."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="buyer@example.com", password="SecurePass123!"
            )
            PushSubscriptionService.subscribe(
                account.id, "https://fcm.googleapis.com/fcm/send/flaky", "key", "auth"
            )
            response = mocker.Mock(status_code=500)
            mocker.patch(
                "app.features.tombola.draw.domain.push_sender.webpush",
                side_effect=WebPushException("server error", response=response),
            )

            sent = send_win_notification(account.id, "test-org")

            assert sent == 0
            remaining = (
                PushSubscription.query.filter_by(endpoint="https://fcm.googleapis.com/fcm/send/flaky")
                .count()
            )
            assert remaining == 1

    def test_keeps_the_subscription_on_a_network_error(self, app, mocker):
        """A transport-level failure (timeout, DNS, TLS) is not treated as a stale subscription.

        pywebpush only wraps a non-2xx HTTP *response* in WebPushException
        — a connection failure raises requests' own exception type instead,
        which must not be mistaken for "this subscription is dead."
        """
        with app.app_context():
            account = CustomerAccountService.register(
                email="buyer@example.com", password="SecurePass123!"
            )
            PushSubscriptionService.subscribe(
                account.id, "https://fcm.googleapis.com/fcm/send/unreachable", "key", "auth"
            )
            mocker.patch(
                "app.features.tombola.draw.domain.push_sender.webpush",
                side_effect=requests.exceptions.ConnectionError("connection refused"),
            )

            sent = send_win_notification(account.id, "test-org")

            assert sent == 0
            remaining = (
                PushSubscription.query.filter_by(
                    endpoint="https://fcm.googleapis.com/fcm/send/unreachable"
                ).count()
            )
            assert remaining == 1

    def test_passes_a_bounded_timeout_to_webpush(self, app, mocker):
        """A hung push endpoint can't stall the notification job indefinitely."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="buyer@example.com", password="SecurePass123!"
            )
            PushSubscriptionService.subscribe(
                account.id, "https://fcm.googleapis.com/fcm/send/device", "key", "auth"
            )
            webpush_mock = mocker.patch("app.features.tombola.draw.domain.push_sender.webpush")

            send_win_notification(account.id, "test-org")

            assert webpush_mock.call_args.kwargs["timeout"] == 10

    def test_passes_a_nonzero_ttl_to_webpush(self, app, mocker):
        """Without an explicit ttl, pywebpush defaults to 0 and the push service
        drops the notification instead of queuing it for an offline device.
        """
        with app.app_context():
            account = CustomerAccountService.register(
                email="buyer@example.com", password="SecurePass123!"
            )
            PushSubscriptionService.subscribe(
                account.id, "https://fcm.googleapis.com/fcm/send/device", "key", "auth"
            )
            webpush_mock = mocker.patch("app.features.tombola.draw.domain.push_sender.webpush")

            send_win_notification(account.id, "test-org")

            assert webpush_mock.call_args.kwargs["ttl"] > 0

    def test_generated_vapid_private_key_is_accepted_by_pywebpush(self, app, mocker):
        """The base64url key generate_vapid_keypair() produces round-trips through pywebpush.

        Only requests.post is mocked here — everything above it (VAPID JWT
        signing, ECDH key agreement, payload encryption) runs for real, so
        a key-format mismatch between our generator and what pywebpush/
        py_vapid expects would surface as a real exception here, unlike
        the other tests in this file which mock webpush() itself and so
        never touch that code path at all.
        """
        from app.core.shared.utils.vapid import generate_vapid_keypair

        keys = dict(
            line.split("=", 1) for line in generate_vapid_keypair().splitlines()
        )
        app.config["VAPID_PUBLIC_KEY"] = keys["VAPID_PUBLIC_KEY"]
        app.config["VAPID_PRIVATE_KEY"] = keys["VAPID_PRIVATE_KEY"]

        with app.app_context():
            account = CustomerAccountService.register(
                email="buyer@example.com", password="SecurePass123!"
            )
            PushSubscriptionService.subscribe(
                account.id,
                "https://fcm.googleapis.com/fcm/send/device",
                # A real, 65-byte uncompressed P-256 point / 16-byte auth
                # secret, base64url-encoded — pywebpush validates the shape
                # of the *subscriber's* keys too, not just the VAPID pair.
                "BNcRdreALRFXTkOOUHK1EtK2wtaz5Ry4YfYCA_0QTpQtUbVlUls0VJXg7A8u-Ts1XbjhazAkj7I99e8QcYP7DkM",
                "tBHItJI5svbpez7KI4CCXg",
            )
            response_mock = mocker.Mock(status_code=201, text="")
            post_mock = mocker.patch(
                "requests.Session.request", return_value=response_mock
            )

            sent = send_win_notification(account.id, "test-org")

            assert sent == 1
            assert post_mock.call_count == 1
            auth_header = post_mock.call_args.kwargs["headers"]["authorization"]
            assert auth_header.startswith("vapid ")
            assert post_mock.call_args.kwargs["allow_redirects"] is False


class TestSendTimeSsrfGuard:
    """Send-time defence in depth against SSRF (#993, audit F-4)."""

    @staticmethod
    def _account_with_row(app, endpoint):
        account = CustomerAccountService.register(
            email="ssrf-guard@example.com", password="SecurePass123!"
        )
        # Inserted directly, bypassing subscribe(): a row stored before the
        # allowlist existed, or one the subscribe-time check never saw.
        db.session.add(
            PushSubscription(
                customer_account_id=account.id, endpoint=endpoint, p256dh="k", auth="a"
            )
        )
        db.session.commit()
        return account

    @pytest.mark.parametrize(
        "endpoint",
        [
            "https://169.254.169.254/latest/meta-data/",
            "https://evil.example/x",
            "https://fcm.googleapis.com.evil.com/x",
            "http://fcm.googleapis.com/fcm/send/x",
        ],
    )
    def test_skips_a_stored_endpoint_outside_the_allowlist(self, app, mocker, endpoint):
        """A legacy row with a foreign host is never POSTed to, and kept."""
        with app.app_context():
            account = self._account_with_row(app, endpoint)
            webpush_mock = mocker.patch("app.features.tombola.draw.domain.push_sender.webpush")

            sent = send_win_notification(account.id, "test-org")

            assert sent == 0
            webpush_mock.assert_not_called()
            assert PushSubscription.query.filter_by(endpoint=endpoint).count() == 1

    @pytest.mark.parametrize(
        ("outcome", "log_text"),
        [
            (HostCheck.NON_PUBLIC, "refused by policy"),
            (HostCheck.LOOKUP_FAILED, "DNS lookup failed"),
        ],
    )
    def test_skips_an_allowed_host_that_fails_the_dns_check(
        self, app, mocker, caplog, _public_dns, outcome, log_text
    ):
        """A private/metadata answer or a failed lookup blocks the POST, logged distinctly."""
        _public_dns.return_value = outcome
        with app.app_context(), caplog.at_level(logging.INFO):
            account = self._account_with_row(app, "https://fcm.googleapis.com/fcm/send/x")
            webpush_mock = mocker.patch("app.features.tombola.draw.domain.push_sender.webpush")

            sent = send_win_notification(account.id, "test-org")

            assert sent == 0
            webpush_mock.assert_not_called()
            _public_dns.assert_called_once_with("fcm.googleapis.com")
            assert log_text in caplog.text

    def test_does_not_follow_a_redirect(self, app, mocker):
        """A 3xx from the push service is not followed and counts as not sent."""
        from app.core.shared.utils.vapid import generate_vapid_keypair

        keys = dict(line.split("=", 1) for line in generate_vapid_keypair().splitlines())
        mocker.patch.dict(app.config, {"VAPID_PRIVATE_KEY": keys["VAPID_PRIVATE_KEY"]})
        with app.app_context():
            account = CustomerAccountService.register(
                email="redirect@example.com", password="SecurePass123!"
            )
            PushSubscriptionService.subscribe(
                account.id,
                "https://fcm.googleapis.com/fcm/send/redirect",
                "BNcRdreALRFXTkOOUHK1EtK2wtaz5Ry4YfYCA_0QTpQtUbVlUls0VJXg7A8u-Ts1XbjhazAkj7I99e8QcYP7DkM",
                "tBHItJI5svbpez7KI4CCXg",
            )
            sent_urls = []

            def fake_send(adapter, request, **kwargs):
                sent_urls.append(request.url)
                redirect = requests.Response()
                redirect.status_code = 302
                redirect.headers["Location"] = "http://169.254.169.254/latest/meta-data/"
                redirect._content = b""
                redirect.request = request
                redirect.url = request.url
                return redirect

            mocker.patch("requests.adapters.HTTPAdapter.send", autospec=True, side_effect=fake_send)

            sent = send_win_notification(account.id, "test-org")

            assert sent == 0
            assert len(sent_urls) == 1
            assert sent_urls[0].startswith("https://fcm.googleapis.com/")
            assert PushSubscription.query.filter_by(
                endpoint="https://fcm.googleapis.com/fcm/send/redirect"
            ).count() == 1
