"""Business logic for linking a physical ticket's winning number to a CustomerAccount."""

import uuid

from sqlalchemy.exc import IntegrityError

from app import db
from app.core.shared.db.org_context import get_public_org_session
from app.core.shared.exceptions import (
    AlreadyExistsError,
    NotFoundError,
    ValidationError,
)
from app.core.shared.utils.claim_secret_crypto import hash_claim_secret
from app.features.membership.customer.domain import winning_number_limit
from app.features.membership.customer.domain.models import Customer, WinningNumber
from app.features.membership.customer_account.domain import late_claim
from app.features.membership.customer_account.domain.account_lock import (
    account_in_use,
    ensure_org_link,
    usable_portal_customer,
)
from app.features.membership.customer_account.domain.models import (
    CustomerAccount,
)
from app.features.membership.organization.domain.organization_model import (
    Organization,
)
from app.features.tombola.draw.domain.draw_assignment_service import (
    DrawAssignmentService,
)


class WinningNumberClaimService:
    """Winning-number claim linking for Account Mode (HAP-22)."""

    @staticmethod
    def claim_winning_number(
        customer_account_id: uuid.UUID,
        org_slug: str,
        claim_secret: str,
        expected_number: int,
    ) -> WinningNumber:
        """Link a winning number (by its claim_secret) to a CustomerAccount.

        Args:
            customer_account_id: The claiming account's id.
            org_slug: The organization's public slug (org context always
                comes from the URL, never a form field — claim_secret is
                only unique within one org's schema).
            claim_secret: The UUID printed on the physical ticket (scanned
                via QR or typed manually) — a stringified UUID.
            expected_number: The winning number the caller believes this
                claim_secret belongs to (HAP-22) — required alongside
                claim_secret so a claim only succeeds when both match,
                per the design spec's confirmed usability decision.

        Returns:
            The claimed WinningNumber row; `late_claimed_at` is set if its
            year already had a draw (#85).

        Raises:
            NotFoundError: If `org_slug` doesn't resolve to an organization
                (`error_code="organization.not_found"`), or no WinningNumber
                has this `claim_secret` in that org
                (`error_code="winning_number.claim_secret_not_found"`), or the
                account is gone (`error_code="customer_account.not_found"`).
            ValidationError: `winning_number.claim_number_mismatch` for another
                number, `winning_number.above_highest` if it can never win.
            AlreadyExistsError: If the ticket is already linked to a
                different account (or a Customer with no linked account at
                all) (`error_code="winning_number.already_claimed"`). A
                re-claim by the SAME account that already owns it is an
                idempotent success, not an error (confirmed usability
                decision — re-scanning the same ticket on a second device).
            LockTimeoutError: If a draw for the ticket's year is running
                (`error_code="draw.in_progress"`); the claim can be retried.
        """
        with account_in_use(customer_account_id):
            return WinningNumberClaimService._claim(
                customer_account_id, org_slug, claim_secret, expected_number
            )

    @staticmethod
    def _claim(
        customer_account_id: uuid.UUID,
        org_slug: str,
        claim_secret: str,
        expected_number: int,
    ) -> WinningNumber:
        """Body of ``claim_winning_number``; the caller holds the account lock."""
        session = get_public_org_session(org_slug)
        try:
            # with_for_update() locks this row for the transaction: without
            # it, two concurrent claims of the same blank ticket by two
            # different accounts could both read customer_id IS NULL before
            # either commits, and the second commit would silently overwrite
            # the first — exactly the "one winning number, one account"
            # invariant this method exists to enforce.
            wn = (
                session.query(WinningNumber)
                .filter_by(claim_secret_lookup_hash=hash_claim_secret(claim_secret))
                .with_for_update()
                .first()
            )
            if wn is None:
                raise NotFoundError(
                    "No winning number found for this claim code",
                    error_code="winning_number.claim_secret_not_found",
                )

            if wn.number != expected_number:
                raise ValidationError(
                    "The winning number does not match this claim code",
                    error_code="winning_number.claim_number_mismatch",
                )

            if wn.customer_id is not None:
                existing_customer = session.get(Customer, wn.customer_id)
                if (
                    existing_customer is not None
                    and existing_customer.portal_account_id == customer_account_id
                ):
                    session.expunge(wn)
                    WinningNumberClaimService._ensure_org_link(
                        customer_account_id, org_slug
                    )
                    return wn  # idempotent: same account re-claiming
                raise AlreadyExistsError(
                    "This winning number has already been claimed",
                    error_code="winning_number.already_claimed",
                )

            customer = usable_portal_customer(session, customer_account_id)
            if customer is None:
                account = db.session.get(CustomerAccount, customer_account_id)
                if account is None:
                    raise NotFoundError(
                        "Customer account not found",
                        error_code="customer_account.not_found",
                    )
                # RegisterScreen doesn't collect first/last name today, so
                # account.first_name/last_name are usually None — falling
                # back to "" would leave blank-name rows visible in the
                # admin's customer list and tax-relevant exports. The email
                # local-part is at least a real, human-recognizable label
                # until a future ticket collects a proper name.
                email_local_part = account.email.split("@", 1)[0]
                new_customer = Customer(
                    first_name=account.first_name or email_local_part,
                    last_name=account.last_name or "",
                    email=account.email,
                    portal_account_id=customer_account_id,
                )
                try:
                    # A SAVEPOINT (not a full rollback): losing this race
                    # must not release the with_for_update() lock held on
                    # `wn` above, or two concurrent claims could still both
                    # win it.
                    with session.begin_nested():
                        session.add(new_customer)
                        session.flush()
                except IntegrityError:
                    # Lost the race: another concurrent claim by this same
                    # account already inserted the Customer row for this
                    # portal_account_id — fall back to it instead of 500ing.
                    customer = (
                        session.query(Customer)
                        .filter_by(portal_account_id=customer_account_id)
                        .first()
                    )
                    if customer is None:
                        raise
                else:
                    customer = new_customer

            late = late_claim.mark_if_late(session, wn)
            winning_number_limit.raise_if_above_highest(session, wn.number, wn.year)
            wn.customer_id = customer.id
            session.flush()
            DrawAssignmentService.freeze_snapshots_for_claimed_winning_number(session, wn)
            session.commit()
            session.refresh(wn)
            if late:
                late_claim.log_late_claim(org_slug, wn.year, wn.number)
            session.expunge(wn)
            WinningNumberClaimService._ensure_org_link(customer_account_id, org_slug)
            return wn
        finally:
            session.close()

    @staticmethod
    def _ensure_org_link(customer_account_id: uuid.UUID, org_slug: str) -> None:
        """Upsert a `CustomerAccountOrgLink` row for this account/org pair.

        Insert-if-not-exists: re-claiming, or a concurrent claim of a
        different number by the same account in the same org, must not
        duplicate the link (mirrors the `Customer` creation race handling
        above — this writes to the default bind via `db.session`, while
        `session` stays the org-scoped one for `Customer`/`WinningNumber`).

        Args:
            customer_account_id: The claiming account's id.
            org_slug: The organization's public slug.
        """
        organization = Organization.query.filter_by(slug=org_slug, deleted_at=None).first()
        if organization is None:
            # Should not happen: `get_public_org_session` above already
            # resolved this same slug. Nothing to link if it somehow did.
            return

        ensure_org_link(customer_account_id, organization.id)
        db.session.commit()
