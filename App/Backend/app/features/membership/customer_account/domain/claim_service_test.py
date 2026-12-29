"""Tests for WinningNumberClaimService."""

import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import date

import pytest

from app.core.shared.db.org_engine import get_org_session
from app.core.shared.exceptions import (
    AlreadyExistsError,
    NotFoundError,
    ValidationError,
)
from app.features.membership.customer.domain.models import Customer, WinningNumber
from app.features.membership.customer_account.domain.claim_service import (
    WinningNumberClaimService,
)
from app.features.membership.customer_account.domain.models import (
    CustomerAccountOrgLink,
)
from app.features.membership.customer_account.domain.services import (
    CustomerAccountService,
)
from app.features.membership.donator.domain.models import Donator
from app.features.tombola.draw.domain.draw_assignment_model import DrawAssignment
from app.features.tombola.draw.domain.draw_model import DrawResult
from app.features.tombola.draw.domain.draw_supersession import mark_superseded
from app.features.tombola.item.domain.item_model import Item


class TestClaimWinningNumber:
    """Test cases for WinningNumberClaimService.claim_winning_number."""

    def _seed_blank_winning_number(self, org_id, year=2026, number=1):
        session = get_org_session(org_id)
        wn = WinningNumber(customer_id=None, number=number, year=year)
        session.add(wn)
        session.commit()
        claim_secret = str(wn.claim_secret)
        session.close()
        return claim_secret

    def _seed_assignment_for_number(self, org_id, number, year=2026, status="verteilt"):
        """Seed a DrawAssignment for `number` that already left "offen" (HAP-35 setup)."""
        session = get_org_session(org_id)
        donator = Donator(name="Bäckerei Müller")
        session.add(donator)
        session.flush()
        item = Item(
            name="Adventskranz", quantity=1, donator_id=donator.id, year=year, unit_price=25
        )
        session.add(item)
        draw_result = DrawResult(year=year)
        session.add(draw_result)
        session.flush()
        assignment = DrawAssignment(
            draw_result_id=draw_result.id,
            item_id=item.id,
            draw_date=date(year, 12, 3),
            winning_number=number,
            status=status,
        )
        session.add(assignment)
        session.commit()
        assignment_id = assignment.id
        session.close()
        return assignment_id

    def test_claims_a_blank_winning_number(self, app, test_organization):
        """Claiming a blank ticket links it to a new per-org Customer."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="buyer@example.com", password="SecurePass123!"
            )
            claim_secret = self._seed_blank_winning_number(test_organization["id"])

            wn = WinningNumberClaimService.claim_winning_number(
                customer_account_id=account.id,
                org_slug=test_organization["slug"],
                claim_secret=claim_secret,
                expected_number=1,
            )

            assert wn.customer_id is not None
            session = get_org_session(test_organization["id"])
            customer = session.get(Customer, wn.customer_id)
            assert customer.portal_account_id == account.id
            session.close()

    def test_mismatched_winning_number_is_rejected(self, app, test_organization):
        """The submitted winning number must match the one claim_secret resolves to (HAP-22)."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="buyer@example.com", password="SecurePass123!"
            )
            claim_secret = self._seed_blank_winning_number(
                test_organization["id"], number=5
            )

            with pytest.raises(ValidationError) as exc_info:
                WinningNumberClaimService.claim_winning_number(
                    account.id,
                    test_organization["slug"],
                    claim_secret,
                    expected_number=999,
                )

            assert exc_info.value.error_code == "winning_number.claim_number_mismatch"

    def test_reuses_existing_customer_for_a_second_claim_same_org(
        self, app, test_organization
    ):
        """A second claim by the same account in the same org reuses one Customer row."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="buyer@example.com", password="SecurePass123!"
            )
            secret1 = self._seed_blank_winning_number(
                test_organization["id"], number=1
            )
            secret2 = self._seed_blank_winning_number(
                test_organization["id"], number=2
            )

            wn1 = WinningNumberClaimService.claim_winning_number(
                account.id, test_organization["slug"], secret1, expected_number=1
            )
            wn2 = WinningNumberClaimService.claim_winning_number(
                account.id, test_organization["slug"], secret2, expected_number=2
            )

            assert wn1.customer_id == wn2.customer_id

    def test_reclaim_by_same_account_is_idempotent(self, app, test_organization):
        """Claiming an already-owned ticket again by the same account succeeds as a no-op."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="buyer@example.com", password="SecurePass123!"
            )
            claim_secret = self._seed_blank_winning_number(test_organization["id"])

            wn_first = WinningNumberClaimService.claim_winning_number(
                account.id, test_organization["slug"], claim_secret, expected_number=1
            )
            wn_second = WinningNumberClaimService.claim_winning_number(
                account.id, test_organization["slug"], claim_secret, expected_number=1
            )

            assert wn_first.id == wn_second.id
            assert wn_first.customer_id == wn_second.customer_id

    def test_claim_by_a_different_account_is_rejected(self, app, test_organization):
        """A different account cannot claim an already-linked ticket."""
        with app.app_context():
            account1 = CustomerAccountService.register(
                email="first@example.com", password="SecurePass123!"
            )
            account2 = CustomerAccountService.register(
                email="second@example.com", password="SecurePass123!"
            )
            claim_secret = self._seed_blank_winning_number(test_organization["id"])
            WinningNumberClaimService.claim_winning_number(
                account1.id, test_organization["slug"], claim_secret, expected_number=1
            )

            with pytest.raises(AlreadyExistsError) as exc_info:
                WinningNumberClaimService.claim_winning_number(
                    account2.id, test_organization["slug"], claim_secret, expected_number=1
                )

            assert exc_info.value.error_code == "winning_number.already_claimed"

    def test_claim_freezes_a_snapshot_for_an_assignment_that_left_offen_while_still_blank(
        self, app, test_organization
    ):
        """Claiming a ticket retroactively freezes an assignment stuck without a snapshot (HAP-35).

        Reproduces the exact HAP-35 scenario: an admin moved the
        DrawAssignment off "offen" while the winning number was still
        blank, so `update_assignment`'s one-shot freeze found no customer
        and skipped. The freeze must not be lost forever — claiming the
        ticket afterwards has to catch it up.
        """
        with app.app_context():
            account = CustomerAccountService.register(
                email="buyer@example.com", password="SecurePass123!"
            )

            # First claim establishes this account's org Customer row, then
            # give it a real address — the PWA doesn't collect one at
            # registration, but a later assignment freeze needs one to
            # actually snapshot.
            first_secret = self._seed_blank_winning_number(
                test_organization["id"], number=1
            )
            WinningNumberClaimService.claim_winning_number(
                account.id, test_organization["slug"], first_secret, expected_number=1
            )
            session = get_org_session(test_organization["id"])
            customer = (
                session.query(Customer).filter_by(portal_account_id=account.id).first()
            )
            customer.street = "Hauptstr. 1"
            customer.city = "Berlin"
            customer.postal_code = "10115"
            session.commit()
            session.close()

            # A second, still-blank ticket whose assignment already left
            # "offen" before anyone claimed it.
            second_secret = self._seed_blank_winning_number(
                test_organization["id"], number=2
            )
            assignment_id = self._seed_assignment_for_number(
                test_organization["id"], number=2, status="verteilt"
            )

            WinningNumberClaimService.claim_winning_number(
                account.id, test_organization["slug"], second_secret, expected_number=2
            )

            session = get_org_session(test_organization["id"])
            assignment = session.get(DrawAssignment, assignment_id)
            assert assignment.address_snapshot == {
                "street": "Hauptstr. 1",
                "city": "Berlin",
                "postal_code": "10115",
            }
            session.close()

    def test_claim_does_not_freeze_an_assignment_still_offen(self, app, test_organization):
        """An assignment still sitting in "offen" is untouched by a claim."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="buyer@example.com", password="SecurePass123!"
            )
            claim_secret = self._seed_blank_winning_number(
                test_organization["id"], number=1
            )
            assignment_id = self._seed_assignment_for_number(
                test_organization["id"], number=1, status="offen"
            )

            WinningNumberClaimService.claim_winning_number(
                account.id, test_organization["slug"], claim_secret, expected_number=1
            )

            session = get_org_session(test_organization["id"])
            assignment = session.get(DrawAssignment, assignment_id)
            assert assignment.address_snapshot is None
            session.close()

    def test_unknown_claim_secret_raises_not_found(self, app, test_organization):
        """An unknown claim_secret raises NotFoundError."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="buyer@example.com", password="SecurePass123!"
            )

            with pytest.raises(NotFoundError) as exc_info:
                WinningNumberClaimService.claim_winning_number(
                    account.id,
                    test_organization["slug"],
                    "00000000-0000-0000-0000-000000000000",
                    expected_number=1,
                )

            assert exc_info.value.error_code == "winning_number.claim_secret_not_found"

    def test_unknown_org_slug_raises_not_found(self, app):
        """An unknown org slug propagates organization.not_found."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="buyer@example.com", password="SecurePass123!"
            )

            with pytest.raises(NotFoundError) as exc_info:
                WinningNumberClaimService.claim_winning_number(
                    account.id,
                    "does-not-exist",
                    "00000000-0000-0000-0000-000000000000",
                    expected_number=1,
                )

            assert exc_info.value.error_code == "organization.not_found"

    def test_claim_already_owned_by_a_non_portal_customer_is_rejected(
        self, app, test_organization
    ):
        """A ticket already linked to a Customer with no portal_account_id cannot be claimed.

        Simulates an org-admin manually assigning the ticket to a walk-in
        customer who never used the PWA — claiming it via Account Mode must
        not silently take it over.
        """
        with app.app_context():
            account = CustomerAccountService.register(
                email="buyer@example.com", password="SecurePass123!"
            )
            session = get_org_session(test_organization["id"])
            customer = Customer(first_name="Walk", last_name="In")
            session.add(customer)
            session.flush()
            wn = WinningNumber(customer_id=customer.id, number=1, year=2026)
            session.add(wn)
            session.commit()
            claim_secret = str(wn.claim_secret)
            session.close()

            with pytest.raises(AlreadyExistsError) as exc_info:
                WinningNumberClaimService.claim_winning_number(
                    account.id, test_organization["slug"], claim_secret, expected_number=1
                )

            assert exc_info.value.error_code == "winning_number.already_claimed"

    def test_same_account_claiming_two_tickets_concurrently_dont_500(
        self, app, test_organization
    ):
        """Same account claiming two different tickets at once: both succeed, one Customer row.

        Proves the race on the unique Customer.portal_account_id index is
        caught: without the SAVEPOINT/IntegrityError handling, the loser's
        flush would raise instead of falling back to the winner's row.
        """
        with app.app_context():
            account = CustomerAccountService.register(
                email="buyer@example.com", password="SecurePass123!"
            )
            account_id = account.id
            secret1 = self._seed_blank_winning_number(
                test_organization["id"], number=1
            )
            secret2 = self._seed_blank_winning_number(
                test_organization["id"], number=2
            )

        thread_count = 2
        barrier = threading.Barrier(thread_count)
        secrets = [secret1, secret2]

        def _call_from_thread(index):
            barrier.wait()
            with app.app_context():
                wn = WinningNumberClaimService.claim_winning_number(
                    account_id, test_organization["slug"], secrets[index], expected_number=index + 1
                )
                return wn.customer_id

        with ThreadPoolExecutor(max_workers=thread_count) as executor:
            futures = [
                executor.submit(_call_from_thread, i) for i in range(thread_count)
            ]
            customer_ids = [future.result() for future in futures]

        assert customer_ids[0] == customer_ids[1]

    def test_claim_does_not_freeze_an_address_on_a_superseded_draw(
        self, app, test_organization
    ):
        """Superseded assignments get no address snapshot from a later claim."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="buyer@example.com", password="SecurePass123!"
            )
            secret = self._seed_blank_winning_number(test_organization["id"], number=7)
            assignment_id = self._seed_assignment_for_number(test_organization["id"], 7)
            session = get_org_session(test_organization["id"])
            mark_superseded(session, 2026)
            session.commit()

            WinningNumberClaimService.claim_winning_number(
                account.id, test_organization["slug"], secret, 7
            )

            session.expire_all()
            assert session.get(DrawAssignment, assignment_id).address_snapshot is None
            session.close()


class TestCustomerAccountOrgLink:
    """Test cases for the customer_account_org_link population at claim time (HAP-45)."""

    def _seed_blank_winning_number(self, org_id, year=2026, number=1):
        session = get_org_session(org_id)
        wn = WinningNumber(customer_id=None, number=number, year=year)
        session.add(wn)
        session.commit()
        claim_secret = str(wn.claim_secret)
        session.close()
        return claim_secret

    def test_claim_creates_a_link(self, app, test_organization):
        """A successful claim inserts exactly one link row for that account/org."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="buyer@example.com", password="SecurePass123!"
            )
            claim_secret = self._seed_blank_winning_number(test_organization["id"], number=7)

            WinningNumberClaimService.claim_winning_number(
                account.id, test_organization["slug"], claim_secret, 7
            )

            links = CustomerAccountOrgLink.query.filter_by(
                customer_account_id=account.id
            ).all()
            assert len(links) == 1
            assert links[0].organization_id == test_organization["id"]

    def test_reclaiming_does_not_duplicate_the_link(self, app, test_organization):
        """Idempotent re-claim (same account, same number) doesn't insert a second row."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="buyer@example.com", password="SecurePass123!"
            )
            claim_secret = self._seed_blank_winning_number(test_organization["id"], number=7)

            WinningNumberClaimService.claim_winning_number(
                account.id, test_organization["slug"], claim_secret, 7
            )
            WinningNumberClaimService.claim_winning_number(
                account.id, test_organization["slug"], claim_secret, 7
            )

            links = CustomerAccountOrgLink.query.filter_by(
                customer_account_id=account.id
            ).all()
            assert len(links) == 1

    def test_claiming_a_second_number_in_the_same_org_does_not_duplicate_the_link(
        self, app, test_organization
    ):
        """Two different claims in the same org still yield exactly one link row."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="buyer@example.com", password="SecurePass123!"
            )
            secret_a = self._seed_blank_winning_number(test_organization["id"], number=7)
            secret_b = self._seed_blank_winning_number(test_organization["id"], number=8)

            WinningNumberClaimService.claim_winning_number(
                account.id, test_organization["slug"], secret_a, 7
            )
            WinningNumberClaimService.claim_winning_number(
                account.id, test_organization["slug"], secret_b, 8
            )

            links = CustomerAccountOrgLink.query.filter_by(
                customer_account_id=account.id
            ).all()
            assert len(links) == 1
