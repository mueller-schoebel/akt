"""Business logic for capturing/removing a CustomerAccount's Web Push subscriptions (HAP-27)."""

import logging
import uuid

from sqlalchemy.exc import IntegrityError

from app import db
from app.core.shared.exceptions import (
    AlreadyExistsError,
    NotFoundError,
    ValidationError,
)
from app.features.membership.customer_account.domain.push_endpoint_policy import (
    validate_push_endpoint,
)
from app.features.membership.customer_account.domain.push_subscription_model import (
    PushSubscription,
)

logger = logging.getLogger(__name__)

_MAX_ENDPOINT_LENGTH = 2000
_MAX_KEY_LENGTH = 255


class PushSubscriptionService:
    """Create and remove PushSubscription rows for a CustomerAccount."""

    @staticmethod
    def subscribe(
        customer_account_id: uuid.UUID,
        endpoint: str,
        p256dh: str,
        auth: str,
        user_agent: str | None = None,
    ) -> PushSubscription:
        """Capture a browser's push subscription, or refresh it if already known.

        `endpoint` is globally unique per browser subscription — if a row
        already exists for it under the same account (a re-subscribe after
        key rotation), it is updated in place rather than duplicated. A row
        owned by a *different* account is never moved (#993, audit F-11):
        knowing an endpoint URL must not let anyone take over that device's
        notifications, so the call is rejected and the previous owner's row
        stays untouched. A concurrent first-time subscribe from two requests
        for the same brand-new endpoint is handled by retrying after the
        losing insert's unique-constraint violation, rather than surfacing
        a raw 500.

        Args:
            customer_account_id: The subscribing account's id.
            endpoint: The push service URL from `PushSubscription.toJSON()`.
            p256dh: Base64url-encoded client public key.
            auth: Base64url-encoded client auth secret.
            user_agent: Optional browser user-agent string.

        Returns:
            The created or updated PushSubscription.

        Raises:
            ValidationError: If `endpoint` isn't an `https://` URL, or any
                field exceeds its column length
                (`error_code="push_subscription.invalid"`); or if the
                endpoint isn't a URL of an allowed Web Push service
                (`error_code="push.endpoint_not_allowed"`).
            AlreadyExistsError: If the endpoint is already registered to
                another account
                (`error_code="push_subscription.owned_by_other_account"`).
        """
        PushSubscriptionService._validate(endpoint, p256dh, auth)

        existing = PushSubscriptionService._find(endpoint)
        if existing is None:
            subscription = PushSubscription(
                customer_account_id=customer_account_id,
                endpoint=endpoint,
                p256dh=p256dh,
                auth=auth,
                user_agent=user_agent,
            )
            db.session.add(subscription)
            try:
                db.session.commit()
            except IntegrityError:
                # Lost a race with a concurrent first-time subscribe for the
                # same endpoint: one explicit second pass against the row
                # the other request created (no recursion).
                db.session.rollback()
                existing = PushSubscriptionService._find(endpoint)
                if existing is None:
                    # Conflicting row already gone again: not a state a
                    # second pass can resolve, surface the original error.
                    raise
            else:
                return subscription

        if existing.customer_account_id != customer_account_id:
            logger.warning(
                "Push subscription endpoint already belongs to a different account",
                extra={"push_subscription_id": str(existing.id)},
            )
            raise AlreadyExistsError(
                "This push endpoint is registered to another account",
                error_code="push_subscription.owned_by_other_account",
            )
        existing.p256dh = p256dh
        existing.auth = auth
        existing.user_agent = user_agent
        db.session.commit()
        return existing

    @staticmethod
    def _find(endpoint: str) -> PushSubscription | None:
        return db.session.query(PushSubscription).filter_by(endpoint=endpoint).first()

    @staticmethod
    def unsubscribe(customer_account_id: uuid.UUID, endpoint: str) -> None:
        """Remove a subscription belonging to the calling account.

        Args:
            customer_account_id: The calling account's id (for ownership).
            endpoint: The push service URL to remove.

        Raises:
            NotFoundError: If no matching subscription exists for this
                account (`error_code="push_subscription.not_found"`).
        """
        subscription = (
            db.session.query(PushSubscription)
            .filter_by(endpoint=endpoint, customer_account_id=customer_account_id)
            .first()
        )
        if subscription is None:
            raise NotFoundError(
                "No push subscription found for this account and endpoint",
                error_code="push_subscription.not_found",
            )
        db.session.delete(subscription)
        db.session.commit()

    @staticmethod
    def _validate(endpoint: str, p256dh: str, auth: str) -> None:
        if not endpoint.startswith("https://"):
            raise ValidationError(
                "endpoint must be an https:// URL",
                error_code="push_subscription.invalid",
            )
        if (
            len(endpoint) > _MAX_ENDPOINT_LENGTH
            or len(p256dh) > _MAX_KEY_LENGTH
            or len(auth) > _MAX_KEY_LENGTH
        ):
            raise ValidationError(
                "A field exceeds its maximum length",
                error_code="push_subscription.invalid",
            )
        validate_push_endpoint(endpoint)
