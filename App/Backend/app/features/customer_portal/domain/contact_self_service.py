"""Business logic for the Konto screen's standalone contact-details self-service."""

import uuid
from datetime import UTC, datetime
from typing import Any, cast

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.shared.db.org_context import get_public_org_session
from app.core.shared.exceptions import ValidationError
from app.features.membership.customer.domain.models import Customer
from app.features.membership.customer_account.domain.account_lock import (
    account_in_use,
    usable_portal_customer,
)
from app.features.membership.customer_account.domain.models import CustomerAccount

_REQUIRED_FIELDS = ("first_name", "last_name", "street", "city", "postal_code")
# Must match the live Customer column widths exactly
# (app/features/membership/customer/domain/models.py) so a submission that
# passes validation can never fail with a DB-level DataError on accept.
_MAX_FIELD_LENGTHS = {
    "first_name": 100,
    "last_name": 100,
    "street": 200,
    "city": 100,
    "postal_code": 20,
}


class ContactSelfServiceService:
    """Read/propose the Konto screen's per-org name+address self-service."""

    @staticmethod
    def get_contact(customer_account_id: uuid.UUID, org_slug: str) -> dict[str, Any]:
        """Return the calling account's current contact fields for one org.

        Args:
            customer_account_id: The calling account's id.
            org_slug: The organization's public slug.

        Returns:
            All-null contact fields (and no pending change) if the account
            has no Customer row in this org yet; otherwise the row's live
            fields plus its pending_contact_change, if any. Either way the
            account's login `email` is included — the PWA's Konto header
            needs it, and the access token deliberately carries no email
            claim (see AuthService.generate_tokens).

        Raises:
            NotFoundError: If `org_slug` doesn't resolve to an organization
                (`error_code="organization.not_found"`, raised by
                `get_public_org_session`).
        """
        email = ContactSelfServiceService._account_email(customer_account_id)
        session = get_public_org_session(org_slug)
        try:
            customer = ContactSelfServiceService._customer(session, customer_account_id)
            return ContactSelfServiceService._to_dict(customer, email)
        finally:
            session.close()

    @staticmethod
    def propose_contact(
        customer_account_id: uuid.UUID,
        org_slug: str,
        first_name: str,
        last_name: str,
        street: str,
        city: str,
        postal_code: str,
    ) -> dict[str, Any]:
        """Stage a name/address change for organizer review.

        Creates a bare Customer row (all live fields null-ish) if the
        account has none yet in this org — even then, the submitted values
        are staged in pending_contact_change, never written directly, so a
        first-time submission is reviewed exactly like any other (see the
        design spec's "always review" decision).

        Args:
            customer_account_id: The calling account's id.
            org_slug: The organization's public slug.
            first_name: Proposed first name.
            last_name: Proposed last name.
            street: Proposed street and house number.
            city: Proposed city.
            postal_code: Proposed postal/ZIP code.

        Returns:
            The contact dict (see `get_contact`), with the new
            `pending_contact_change` reflected.

        Raises:
            NotFoundError: If `org_slug` doesn't resolve to an organization
                (`error_code="organization.not_found"`) or the account is
                gone (`error_code="customer_account.not_found"`).
            ValidationError: If a required field is blank
                (`error_code="contact_change.<field>_required"`) or too long
                (`error_code="contact_change.value_too_long"`).
        """
        submitted = {
            "first_name": first_name,
            "last_name": last_name,
            "street": street,
            "city": city,
            "postal_code": postal_code,
        }
        ContactSelfServiceService._validate(submitted)
        with account_in_use(customer_account_id):
            return ContactSelfServiceService._stage(customer_account_id, org_slug, submitted)

    @staticmethod
    def _stage(
        customer_account_id: uuid.UUID, org_slug: str, submitted: dict[str, str]
    ) -> dict[str, Any]:
        """Body of ``propose_contact``; the caller holds the account lock."""
        email = ContactSelfServiceService._account_email(customer_account_id)
        session = get_public_org_session(org_slug)
        try:
            customer = usable_portal_customer(session, customer_account_id)
            if customer is None:
                # first_name/last_name are DB-level NOT NULL; a bare
                # placeholder-but-non-null value is used here rather than
                # leaving them null, mirroring how claim_winning_number
                # always supplies a non-null fallback. _to_dict() below
                # normalizes the empty-string placeholder back to None in
                # the API response.
                customer = Customer(
                    first_name="", last_name="", portal_account_id=customer_account_id
                )
                try:
                    with session.begin_nested():
                        session.add(customer)
                        session.flush()
                except IntegrityError:
                    customer = ContactSelfServiceService._customer(session, customer_account_id)
                    if customer is None:
                        raise

            customer.pending_contact_change = {
                **submitted,
                "requested_at": datetime.now(UTC).isoformat(),
            }
            session.commit()
            session.refresh(customer)
            return ContactSelfServiceService._to_dict(customer, email)
        finally:
            session.close()

    @staticmethod
    def _customer(session: Session, customer_account_id: uuid.UUID) -> Customer | None:
        return session.query(Customer).filter_by(portal_account_id=customer_account_id).first()

    @staticmethod
    def _validate(submitted: dict[str, str]) -> None:
        for field in _REQUIRED_FIELDS:
            value = (submitted.get(field) or "").strip()
            if not value:
                raise ValidationError(
                    f"'{field}' is required",
                    error_code=f"contact_change.{field}_required",
                )
            if len(value) > _MAX_FIELD_LENGTHS[field]:
                raise ValidationError(
                    f"'{field}' is too long",
                    error_code="contact_change.value_too_long",
                )

    @staticmethod
    def _account_email(customer_account_id: uuid.UUID) -> str | None:
        """Return the account's login email from the default (non-org) bind.

        Args:
            customer_account_id: The calling account's id.

        Returns:
            The account's email, or None if the row is gone (a token
            outliving its account — treated as "no email" rather than an
            error, since the contact fields are still answerable).
        """
        account = CustomerAccount.query.filter_by(id=customer_account_id).first()
        return account.email if account else None

    @staticmethod
    def _to_dict(customer: Customer | None, email: str | None) -> dict[str, Any]:
        if customer is None:
            return {
                "email": email,
                "first_name": None,
                "last_name": None,
                "street": None,
                "city": None,
                "postal_code": None,
                "pending_contact_change": None,
            }
        return {
            "email": email,
            "first_name": customer.first_name or None,
            "last_name": customer.last_name or None,
            "street": customer.street,
            "city": customer.city,
            "postal_code": customer.postal_code,
            "pending_contact_change": cast(
                "dict[str, Any] | None", customer.pending_contact_change
            ),
        }
