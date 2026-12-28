"""Tests for PushSubscriptionService."""

import pytest
from sqlalchemy.exc import IntegrityError

from app import db
from app.core.shared.exceptions import (
    AlreadyExistsError,
    NotFoundError,
    ValidationError,
)
from app.features.membership.customer_account.domain.push_subscription_model import (
    PushSubscription,
)
from app.features.membership.customer_account.domain.push_subscription_service import (
    PushSubscriptionService,
)
from app.features.membership.customer_account.domain.services import (
    CustomerAccountService,
)


class TestSubscribe:
    """Test cases for PushSubscriptionService.subscribe."""

    def test_creates_a_new_subscription(self, app):
        """A new endpoint creates a new PushSubscription row."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="buyer@example.com", password="SecurePass123!"
            )

            subscription = PushSubscriptionService.subscribe(
                customer_account_id=account.id,
                endpoint="https://fcm.googleapis.com/fcm/send/abc",
                p256dh="pub-key",
                auth="auth-secret",
                user_agent="TestAgent/1.0",
            )

            assert subscription.customer_account_id == account.id
            assert subscription.endpoint == "https://fcm.googleapis.com/fcm/send/abc"
            assert subscription.p256dh == "pub-key"
            assert subscription.auth == "auth-secret"
            assert subscription.consent_timestamp is not None

    def test_does_not_move_consent_timestamp_on_refresh(self, app):
        """Re-subscribing (e.g. key rotation) keeps the original consent_timestamp (DSGVO-13-02)."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="consenttest@example.com", password="SecurePass123!"
            )
            original = PushSubscriptionService.subscribe(
                account.id, "https://fcm.googleapis.com/fcm/send/consent", "old-key", "old-auth"
            )
            original_consent = original.consent_timestamp

            refreshed = PushSubscriptionService.subscribe(
                account.id, "https://fcm.googleapis.com/fcm/send/consent", "new-key", "new-auth"
            )

            assert refreshed.consent_timestamp == original_consent

    def test_refreshes_an_existing_subscription_for_the_same_endpoint(self, app):
        """Re-subscribing with the same endpoint updates the existing row, not a duplicate."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="buyer@example.com", password="SecurePass123!"
            )
            PushSubscriptionService.subscribe(
                account.id, "https://fcm.googleapis.com/fcm/send/abc", "old-key", "old-auth"
            )

            updated = PushSubscriptionService.subscribe(
                account.id, "https://fcm.googleapis.com/fcm/send/abc", "new-key", "new-auth"
            )

            assert updated.p256dh == "new-key"
            count = (
                PushSubscription.query.filter_by(endpoint="https://fcm.googleapis.com/fcm/send/abc")
                .count()
            )
            assert count == 1

    def test_rejects_an_endpoint_owned_by_another_account(self, app):
        """Another account's endpoint is never moved to the caller (#993, F-11)."""
        with app.app_context():
            account1 = CustomerAccountService.register(
                email="first@example.com", password="SecurePass123!"
            )
            account2 = CustomerAccountService.register(
                email="second@example.com", password="SecurePass123!"
            )
            PushSubscriptionService.subscribe(
                account1.id, "https://fcm.googleapis.com/fcm/send/shared", "key", "auth"
            )

            with pytest.raises(AlreadyExistsError) as exc_info:
                PushSubscriptionService.subscribe(
                    account2.id, "https://fcm.googleapis.com/fcm/send/shared", "evil-key", "evil-auth"
                )

            assert exc_info.value.error_code == "push_subscription.owned_by_other_account"
            db.session.rollback()
            row = PushSubscription.query.filter_by(
                endpoint="https://fcm.googleapis.com/fcm/send/shared"
            ).one()
            assert row.customer_account_id == account1.id
            assert (row.p256dh, row.auth) == ("key", "auth")

    @pytest.mark.parametrize(
        "endpoint",
        [
            "https://169.254.169.254/",
            "https://evil.example/x",
            "https://fcm.googleapis.com.evil.com/x",
            "https://127.0.0.1/x",
        ],
    )
    def test_rejects_an_endpoint_outside_the_push_service_allowlist(self, app, endpoint):
        """Only real Web Push service hosts are stored (#993, F-4)."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="ssrf@example.com", password="SecurePass123!"
            )

            with pytest.raises(ValidationError) as exc_info:
                PushSubscriptionService.subscribe(account.id, endpoint, "key", "auth")

            assert exc_info.value.error_code == "push.endpoint_not_allowed"
            assert PushSubscription.query.filter_by(endpoint=endpoint).count() == 0

    def test_rejects_a_non_https_endpoint(self, app):
        """A non-https:// endpoint is rejected."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="buyer@example.com", password="SecurePass123!"
            )

            with pytest.raises(ValidationError) as exc_info:
                PushSubscriptionService.subscribe(
                    account.id, "http://push.example.com/abc", "key", "auth"
                )

            assert exc_info.value.error_code == "push_subscription.invalid"

    def test_rejects_an_overlong_key(self, app):
        """A p256dh/auth value exceeding its column length is rejected."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="buyer@example.com", password="SecurePass123!"
            )

            with pytest.raises(ValidationError) as exc_info:
                PushSubscriptionService.subscribe(
                    account.id, "https://fcm.googleapis.com/fcm/send/abc", "x" * 256, "auth"
                )

            assert exc_info.value.error_code == "push_subscription.invalid"


class TestSubscribeRace:
    """A concurrent first-time subscribe for the same endpoint (one explicit second pass)."""

    ENDPOINT = "https://fcm.googleapis.com/fcm/send/race"

    @staticmethod
    def _lose_race_to(mocker, winner_account_id):
        """Make the first commit fail as if another request inserted the row first."""
        real_commit = db.session.commit
        calls = {"n": 0}

        def commit():
            calls["n"] += 1
            if calls["n"] == 1:
                db.session.rollback()
                db.session.add(
                    PushSubscription(
                        customer_account_id=winner_account_id,
                        endpoint=TestSubscribeRace.ENDPOINT,
                        p256dh="winner-key",
                        auth="winner-auth",
                    )
                )
                real_commit()
                raise IntegrityError("INSERT", {}, Exception("duplicate endpoint"))
            return real_commit()

        mocker.patch.object(db.session, "commit", side_effect=commit)
        return calls

    def test_same_account_finishes_as_a_refresh(self, app, mocker):
        """Losing to our own concurrent request updates the winner's row."""
        with app.app_context():
            account = CustomerAccountService.register(email="race1@example.com", password="SecurePass123!")
            calls = self._lose_race_to(mocker, account.id)

            result = PushSubscriptionService.subscribe(account.id, self.ENDPOINT, "mine", "mine-auth")

            assert result.customer_account_id == account.id
            assert result.p256dh == "mine"
            assert calls["n"] == 2
            assert PushSubscription.query.filter_by(endpoint=self.ENDPOINT).count() == 1

    def test_other_account_winning_is_a_conflict(self, app, mocker):
        """Losing to another account's request is the F-11 conflict, not a takeover."""
        with app.app_context():
            winner = CustomerAccountService.register(email="race-w@example.com", password="SecurePass123!")
            loser = CustomerAccountService.register(email="race-l@example.com", password="SecurePass123!")
            self._lose_race_to(mocker, winner.id)

            with pytest.raises(AlreadyExistsError) as exc_info:
                PushSubscriptionService.subscribe(loser.id, self.ENDPOINT, "evil", "evil-auth")

            assert exc_info.value.error_code == "push_subscription.owned_by_other_account"
            mocker.stopall()
            db.session.rollback()
            row = PushSubscription.query.filter_by(endpoint=self.ENDPOINT).one()
            assert (row.customer_account_id, row.p256dh) == (winner.id, "winner-key")

    def test_does_not_recurse(self, app, mocker):
        """subscribe() is entered once; the retry is a single explicit pass."""
        with app.app_context():
            account = CustomerAccountService.register(email="race2@example.com", password="SecurePass123!")
            self._lose_race_to(mocker, account.id)
            spy = mocker.spy(PushSubscriptionService, "subscribe")

            PushSubscriptionService.subscribe(account.id, self.ENDPOINT, "k", "a")

            assert spy.call_count == 1


class TestUnsubscribe:
    """Test cases for PushSubscriptionService.unsubscribe."""

    def test_removes_the_subscription(self, app):
        """Unsubscribing deletes the matching row."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="buyer@example.com", password="SecurePass123!"
            )
            PushSubscriptionService.subscribe(
                account.id, "https://fcm.googleapis.com/fcm/send/abc", "key", "auth"
            )

            PushSubscriptionService.unsubscribe(account.id, "https://fcm.googleapis.com/fcm/send/abc")

            count = (
                PushSubscription.query.filter_by(endpoint="https://fcm.googleapis.com/fcm/send/abc")
                .count()
            )
            assert count == 0

    def test_raises_not_found_for_unknown_endpoint(self, app):
        """An unknown endpoint raises NotFoundError."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="buyer@example.com", password="SecurePass123!"
            )

            with pytest.raises(NotFoundError) as exc_info:
                PushSubscriptionService.unsubscribe(account.id, "https://fcm.googleapis.com/fcm/send/nope")

            assert exc_info.value.error_code == "push_subscription.not_found"

    def test_raises_not_found_for_another_accounts_subscription(self, app):
        """An account cannot unsubscribe another account's endpoint."""
        with app.app_context():
            account1 = CustomerAccountService.register(
                email="first@example.com", password="SecurePass123!"
            )
            account2 = CustomerAccountService.register(
                email="second@example.com", password="SecurePass123!"
            )
            PushSubscriptionService.subscribe(
                account1.id, "https://fcm.googleapis.com/fcm/send/abc", "key", "auth"
            )

            with pytest.raises(NotFoundError):
                PushSubscriptionService.unsubscribe(account2.id, "https://fcm.googleapis.com/fcm/send/abc")
