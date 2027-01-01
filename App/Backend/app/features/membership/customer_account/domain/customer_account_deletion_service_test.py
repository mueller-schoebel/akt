"""Tests for CustomerAccountDeletionService (HAP-50)."""

from contextlib import contextmanager
from datetime import date

import pytest
from sqlalchemy import text

from app import db
from app.core.shared.db.org_engine import (
    dispose_org_engine,
    get_org_engine,
    get_org_session,
)
from app.core.shared.db.org_migrations import apply_org_migrations
from app.core.shared.exceptions import NotFoundError
from app.core.shared.utils.claim_secret_crypto import hash_claim_secret
from app.features.membership.customer.domain.customer_deletion import (
    delete_or_anonymize_customer,
)
from app.features.membership.customer.domain.models import Customer, WinningNumber
from app.features.membership.customer_account.domain.customer_account_deletion_service import (
    CustomerAccountDeletionService,
)
from app.features.membership.customer_account.domain.models import (
    CustomerAccount,
    CustomerAccountOrgLink,
)
from app.features.membership.customer_account.domain.services import (
    CustomerAccountService,
)
from app.features.membership.donator.domain.models import Donator
from app.features.membership.organization.domain.organization_model import Organization
from app.features.membership.organization.domain.retention_anonymizer import (
    anonymized_with_portal_link,
    scrub_values,
)
from app.features.membership.organization.domain.retention_candidates import (
    ANONYMIZED_PLACEHOLDER,
)
from app.features.tombola.draw.domain.draw_assignment_model import DrawAssignment
from app.features.tombola.draw.domain.draw_model import DrawResult
from app.features.tombola.item.domain.item_model import Item


def _link_customer(org_id, org_slug, account_id, first_name="Erika", last_name="Muster"):
    """Create a Customer linked to `account_id` in the given org, plus its org link."""
    session = get_org_session(org_id)
    customer = Customer(
        first_name=first_name, last_name=last_name, portal_account_id=account_id
    )
    session.add(customer)
    session.commit()
    customer_id = customer.id
    session.close()

    from app.features.membership.organization.domain.organization_model import (
        Organization,
    )

    organization = Organization.query.filter_by(slug=org_slug).first()
    db.session.add(
        CustomerAccountOrgLink(customer_account_id=account_id, organization_id=organization.id)
    )
    db.session.commit()
    return customer_id


def _seed_won_prize(org_id, customer_id, number=7, year=2026):
    """Give `customer_id` a WinningNumber with a real DrawAssignment resolving to it."""
    session = get_org_session(org_id)
    donator = Donator(name="Bäckerei Müller")
    session.add(donator)
    session.flush()
    item = Item(name="Adventskranz", quantity=1, donator_id=donator.id, year=year, unit_price=25)
    session.add(item)
    draw_result = DrawResult(year=year)
    session.add(draw_result)
    session.flush()

    wn = WinningNumber(customer_id=customer_id, number=number, year=year)
    session.add(wn)
    session.flush()

    assignment = DrawAssignment(
        draw_result_id=draw_result.id,
        item_id=item.id,
        draw_date=date(year, 12, 3),
        winning_number=number,
        status="verteilt",
        address_snapshot="Erika Muster, Musterstraße 1, 12345 Musterstadt",
    )
    session.add(assignment)
    session.commit()
    session.close()


class TestDeleteAccount:
    """Test cases for CustomerAccountDeletionService.delete_account."""

    def test_unknown_account_raises_not_found(self, app):
        """Test that an unknown account id raises NotFoundError."""
        import uuid

        with app.app_context(), pytest.raises(NotFoundError) as exc_info:
            CustomerAccountDeletionService.delete_account(uuid.uuid4())

        assert exc_info.value.error_code == "customer_account.not_found"

    def test_deletes_account_and_unlinks_customer_keeping_data(self, app, test_organization):
        """The account row and its org links are gone; the org's Customer row survives, unlinked."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="deleteme@example.com", password="SecurePass123!"
            )
            account_id = account.id
            customer_id = _link_customer(
                test_organization["id"], test_organization["slug"], account_id
            )

            CustomerAccountDeletionService.delete_account(account_id)

            assert db.session.get(CustomerAccount, account_id) is None
            assert (
                CustomerAccountOrgLink.query.filter_by(customer_account_id=account_id).count()
                == 0
            )
            session = get_org_session(test_organization["id"])
            customer = session.get(Customer, customer_id)
            assert customer is not None
            assert customer.portal_account_id is None
            session.close()

    def test_account_with_no_org_links_just_deletes(self, app):
        """An account that never claimed anything anywhere still deletes cleanly."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="neverclaimed@example.com", password="SecurePass123!"
            )
            account_id = account.id

            CustomerAccountDeletionService.delete_account(account_id)

            assert db.session.get(CustomerAccount, account_id) is None


class TestDeleteOrgData:
    """Test cases for CustomerAccountDeletionService.delete_org_data."""

    def test_no_customer_row_returns_all_false(self, app, test_organization):
        """An account with no Customer row in this org: nothing to delete or anonymize."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="neverclaimedhere@example.com", password="SecurePass123!"
            )

            result = CustomerAccountDeletionService.delete_org_data(
                account.id, test_organization["slug"]
            )

            assert result == {"deleted": False, "anonymized": False, "account_deleted": False}
            # Never linked anywhere: nothing was erased, so the login stays.
            assert db.session.get(CustomerAccount, account.id) is not None

    def test_no_draw_history_hard_deletes(self, app, test_organization):
        """A Customer with no draw history is hard-deleted, cascading its WinningNumbers."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="norprize@example.com", password="SecurePass123!"
            )
            account_id = account.id
            customer_id = _link_customer(
                test_organization["id"], test_organization["slug"], account_id
            )
            session = get_org_session(test_organization["id"])
            wn = WinningNumber(customer_id=customer_id, number=42, year=2026)
            session.add(wn)
            session.commit()
            session.close()

            result = CustomerAccountDeletionService.delete_org_data(
                account_id, test_organization["slug"]
            )

            assert result == {"deleted": True, "anonymized": False, "account_deleted": True}
            session = get_org_session(test_organization["id"])
            assert session.get(Customer, customer_id) is None
            assert (
                session.query(WinningNumber).filter_by(customer_id=customer_id).count() == 0
            )
            session.close()
            assert (
                CustomerAccountOrgLink.query.filter_by(customer_account_id=account_id).count()
                == 0
            )

    def test_draw_history_anonymizes_instead_of_deleting(self, app, test_organization):
        """A Customer with a resolved DrawAssignment is anonymized, not deleted."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="wonaprize@example.com", password="SecurePass123!"
            )
            account_id = account.id
            customer_id = _link_customer(
                test_organization["id"],
                test_organization["slug"],
                account_id,
                first_name="Erika",
                last_name="Muster",
            )
            _seed_won_prize(test_organization["id"], customer_id, number=7, year=2026)

            result = CustomerAccountDeletionService.delete_org_data(
                account_id, test_organization["slug"]
            )

            assert result == {"deleted": False, "anonymized": True, "account_deleted": True}
            session = get_org_session(test_organization["id"])
            customer = session.get(Customer, customer_id)
            assert customer is not None
            # Same marker as the admin delete and the retention run (#987).
            assert customer.first_name == ANONYMIZED_PLACEHOLDER
            assert customer.last_name == ANONYMIZED_PLACEHOLDER
            assert customer.email is None
            assert customer.street is None
            assert customer.portal_account_id is None
            # The WinningNumber survives so the DrawAssignment can still
            # resolve a customer_id/name for tax/delivery record-keeping.
            wn = session.query(WinningNumber).filter_by(customer_id=customer_id).first()
            assert wn is not None
            # The frozen shipping address on the DrawAssignment itself must
            # be erased immediately too, not left for the 180-day retention
            # job — only the tax/delivery-relevant row survives, not the PII.
            assignment = session.query(DrawAssignment).filter_by(winning_number=7).first()
            assert assignment.address_snapshot is None
            session.close()
            assert (
                CustomerAccountOrgLink.query.filter_by(customer_account_id=account_id).count()
                == 0
            )

    def test_unknown_org_slug_raises_not_found(self, app):
        """An unknown org slug raises organization.not_found."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="orgnotfound@example.com", password="SecurePass123!"
            )

            with pytest.raises(NotFoundError) as exc_info:
                CustomerAccountDeletionService.delete_org_data(account.id, "does-not-exist")

            assert exc_info.value.error_code == "organization.not_found"

    @pytest.mark.parametrize("drawn", [False, True])
    def test_works_while_the_org_has_its_pwa_switched_off(self, app, test_organization, drawn):
        """The PWA switch does not stop people from deleting their own data."""
        org_id = test_organization["id"]
        with app.app_context():
            account = CustomerAccountService.register(
                email="pwadisabled@example.com", password="SecurePass123!"
            )
            account_id = account.id
            customer_id = _link_customer(org_id, test_organization["slug"], account_id)
            if drawn:
                _seed_won_prize(org_id, customer_id)
            db.session.get(Organization, org_id).pwa_enabled = False
            db.session.commit()

            result = CustomerAccountDeletionService.delete_org_data(
                account_id, test_organization["slug"]
            )

            assert result == {
                "deleted": not drawn,
                "anonymized": drawn,
                "account_deleted": True,
            }
            with _org_session(org_id) as session:
                customer = session.get(Customer, customer_id)
                if drawn:
                    assert customer.last_name != "Muster"
                    assert customer.portal_account_id is None
                else:
                    assert customer is None


DRAWN, OPEN = 2024, 2025
SECRET = "11111111-2222-3333-4444-555555555555"
RELEASE = (
    "app.features.membership.customer_account.domain."
    "portal_account_release.release_portal_accounts"
)


@contextmanager
def _org_session(org_id):
    """An org session that is closed even when an assertion inside fails."""
    session = get_org_session(org_id)
    try:
        yield session
    finally:
        session.close()


def _add(org_id, *rows):
    with _org_session(org_id) as session:
        session.add_all(rows)
        session.commit()


def _register(email):
    return CustomerAccountService.register(email=email, password="SecurePass123!")


class TestDeleteOrgDataDrawnYear:
    """Self-deletion keeps drawn-year numbers like the admin delete (#987, #985)."""

    def test_non_winning_number_in_drawn_year_anonymizes(self, app, test_organization):
        """No DrawAssignment, but a drawn-year number: anonymized, number kept."""
        with app.app_context():
            account = _register("nonwinner@example.com")
            account_id = account.id
            org_id = test_organization["id"]
            customer_id = _link_customer(org_id, test_organization["slug"], account_id)
            _add(
                org_id,
                DrawResult(year=DRAWN),
                WinningNumber(
                    customer_id=customer_id, number=13, year=DRAWN, claim_secret=SECRET
                ),
            )

            result = CustomerAccountDeletionService.delete_org_data(
                account_id, test_organization["slug"]
            )

            assert result == {"deleted": False, "anonymized": True, "account_deleted": True}
            with _org_session(org_id) as session:
                customer = session.get(Customer, customer_id)
                assert customer is not None
                assert customer.first_name == ANONYMIZED_PLACEHOLDER
                assert customer.last_name == ANONYMIZED_PLACEHOLDER
                assert customer.portal_account_id is None
                number = session.query(WinningNumber).filter_by(customer_id=customer_id).one()
                assert (number.number, number.year) == (13, DRAWN)
                # The old claim URL must no longer resolve.
                assert number.claim_secret_lookup_hash != hash_claim_secret(SECRET)
                assert anonymized_with_portal_link(session) == []
            assert (
                CustomerAccountOrgLink.query.filter_by(customer_account_id=account_id).count()
                == 0
            )
            # No organization left: the login goes too, like the admin path (#84).
            assert db.session.get(CustomerAccount, account_id) is None

    def test_undrawn_year_numbers_are_deleted(self, app, test_organization):
        """Drawn-year numbers stay on the anonymized row, undrawn ones go."""
        with app.app_context():
            account = _register("mixedyears@example.com")
            account_id = account.id
            org_id = test_organization["id"]
            customer_id = _link_customer(org_id, test_organization["slug"], account_id)
            _add(
                org_id,
                DrawResult(year=DRAWN),
                WinningNumber(customer_id=customer_id, number=13, year=DRAWN),
                WinningNumber(customer_id=customer_id, number=14, year=OPEN),
            )

            CustomerAccountDeletionService.delete_org_data(account_id, test_organization["slug"])

            with _org_session(org_id) as session:
                numbers = session.query(WinningNumber).filter_by(customer_id=customer_id)
                assert [n.year for n in numbers] == [DRAWN]

    def test_same_result_as_admin_delete(self, app, test_organization):
        """Self-deletion and admin delete leave identical personal columns."""
        with app.app_context():
            org_id = test_organization["id"]
            _add(org_id, DrawResult(year=DRAWN))
            ids = []
            for number, email in enumerate(("self@example.com", "admin@example.com")):
                account = _register(email)
                customer_id = _link_customer(org_id, test_organization["slug"], account.id)
                _add(org_id, WinningNumber(customer_id=customer_id, number=number, year=DRAWN))
                ids.append((account.id, customer_id))

            CustomerAccountDeletionService.delete_org_data(ids[0][0], test_organization["slug"])
            with _org_session(org_id) as session:
                assert delete_or_anonymize_customer(session, org_id, ids[1][1]) == "anonymized"

            with _org_session(org_id) as session:
                rows = [session.get(Customer, cid) for _, cid in ids]
                for column in [*scrub_values(Customer, "customer"), "portal_account_id"]:
                    assert getattr(rows[0], column) == getattr(rows[1], column), column


@pytest.fixture
def second_org(app, test_organization):
    """A second organization with its own provisioned schema."""
    with app.app_context():
        org = Organization(name="Zweiter Verein", slug="zweiter-verein-987", pwa_enabled=True)
        db.session.add(org)
        db.session.commit()
        apply_org_migrations(org.id)
        yield {"id": org.id, "slug": org.slug}
        schema = f"org_{str(org.id).replace('-', '_')}"
        with get_org_engine(org.id).connect() as conn:
            conn.execute(text(f"DROP SCHEMA IF EXISTS {schema} CASCADE"))
            conn.commit()
        dispose_org_engine(org.id)


class TestDeleteOrgDataScopeAndRetry:
    """Assignment scrub, scope and idempotent link cleanup of self-deletion (#987)."""

    def test_assignment_fields_are_cleared(self, app, test_organization):
        """Address snapshot, pending change request and notes of the prize go."""
        with app.app_context():
            account = _register("assignmentfields@example.com")
            account_id = account.id
            org_id = test_organization["id"]
            customer_id = _link_customer(org_id, test_organization["slug"], account_id)
            _seed_won_prize(org_id, customer_id, number=7, year=DRAWN)
            with _org_session(org_id) as session:
                assignment = session.query(DrawAssignment).filter_by(winning_number=7).one()
                assignment.pending_change_request = {"street": "Neuer Weg 2"}
                assignment.notes = "Klingel defekt"
                session.commit()

            CustomerAccountDeletionService.delete_org_data(account_id, test_organization["slug"])

            with _org_session(org_id) as session:
                assignment = session.query(DrawAssignment).filter_by(winning_number=7).one()
                assert assignment.address_snapshot is None
                assert assignment.pending_change_request is None
                assert assignment.notes is None
                assert assignment.status == "verteilt"

    def test_two_drawn_years_keep_their_numbers(self, app, test_organization):
        """Numbers of every drawn year stay, the undrawn one goes."""
        with app.app_context():
            account = _register("twoyears@example.com")
            account_id = account.id
            org_id = test_organization["id"]
            customer_id = _link_customer(org_id, test_organization["slug"], account_id)
            _add(
                org_id,
                DrawResult(year=DRAWN - 1),
                DrawResult(year=DRAWN),
                WinningNumber(customer_id=customer_id, number=12, year=DRAWN - 1),
                WinningNumber(customer_id=customer_id, number=13, year=DRAWN),
                WinningNumber(customer_id=customer_id, number=14, year=OPEN),
            )

            CustomerAccountDeletionService.delete_org_data(account_id, test_organization["slug"])

            with _org_session(org_id) as session:
                numbers = session.query(WinningNumber).filter_by(customer_id=customer_id)
                assert sorted((n.number, n.year) for n in numbers) == [
                    (12, DRAWN - 1),
                    (13, DRAWN),
                ]

    def test_other_customer_in_same_org_is_untouched(self, app, test_organization):
        """Another customer's row, numbers and prize data stay as they were."""
        with app.app_context():
            org_id = test_organization["id"]
            account = _register("self987@example.com")
            account_id = account.id
            customer_id = _link_customer(org_id, test_organization["slug"], account_id)
            other = _register("other987@example.com")
            other_id = _link_customer(
                org_id, test_organization["slug"], other.id, first_name="Max", last_name="Other"
            )
            _seed_won_prize(org_id, other_id, number=8, year=DRAWN)
            _add(org_id, WinningNumber(customer_id=customer_id, number=9, year=DRAWN))

            CustomerAccountDeletionService.delete_org_data(account_id, test_organization["slug"])

            with _org_session(org_id) as session:
                row = session.get(Customer, other_id)
                assert (row.first_name, row.last_name) == ("Max", "Other")
                assert row.portal_account_id == other.id
                assert session.query(WinningNumber).filter_by(customer_id=other_id).count() == 1
                assignment = session.query(DrawAssignment).filter_by(winning_number=8).one()
                assert assignment.address_snapshot is not None
            assert CustomerAccountOrgLink.query.filter_by(customer_account_id=other.id).count() == 1

    def test_other_org_is_untouched(self, app, test_organization, second_org):
        """The same account's customer and link in another org stay."""
        with app.app_context():
            account = _register("twoorgs@example.com")
            customer_id = _link_customer(
                test_organization["id"], test_organization["slug"], account.id
            )
            other_id = _link_customer(second_org["id"], second_org["slug"], account.id)
            _add(
                test_organization["id"],
                DrawResult(year=DRAWN),
                WinningNumber(customer_id=customer_id, number=1, year=DRAWN),
            )
            _add(
                second_org["id"],
                DrawResult(year=DRAWN),
                WinningNumber(customer_id=other_id, number=1, year=DRAWN),
            )

            CustomerAccountDeletionService.delete_org_data(account.id, test_organization["slug"])

            with _org_session(second_org["id"]) as session:
                row = session.get(Customer, other_id)
                assert (row.first_name, row.portal_account_id) == ("Erika", account.id)
            links = CustomerAccountOrgLink.query.filter_by(customer_account_id=account.id).all()
            assert [link.organization_id for link in links] == [second_org["id"]]

    def test_second_call_is_a_no_op(self, app, test_organization):
        """Deleting twice: the second call finds nothing and changes nothing."""
        with app.app_context():
            account = _register("twice987@example.com")
            account_id = account.id
            org_id = test_organization["id"]
            customer_id = _link_customer(org_id, test_organization["slug"], account_id)
            _add(
                org_id,
                DrawResult(year=DRAWN),
                WinningNumber(customer_id=customer_id, number=5, year=DRAWN),
            )
            slug = test_organization["slug"]

            CustomerAccountDeletionService.delete_org_data(account_id, slug)
            result = CustomerAccountDeletionService.delete_org_data(account_id, slug)

            assert result == {"deleted": False, "anonymized": False, "account_deleted": True}
            with _org_session(org_id) as session:
                assert session.get(Customer, customer_id).first_name == ANONYMIZED_PLACEHOLDER
                assert session.query(WinningNumber).filter_by(customer_id=customer_id).count() == 1
            assert CustomerAccountOrgLink.query.filter_by(customer_account_id=account_id).count() == 0

    def test_retry_removes_link_left_by_failed_first_call(self, app, test_organization, mocker):
        """Link delete fails after the org commit: a retry removes the leftover link."""
        with app.app_context():
            account = _register("retry987@example.com")
            account_id = account.id
            org_id = test_organization["id"]
            customer_id = _link_customer(org_id, test_organization["slug"], account_id)
            _add(
                org_id,
                DrawResult(year=DRAWN),
                WinningNumber(customer_id=customer_id, number=6, year=DRAWN),
            )
            slug = test_organization["slug"]
            failing = mocker.patch(RELEASE, side_effect=RuntimeError("down"))

            with pytest.raises(RuntimeError):
                CustomerAccountDeletionService.delete_org_data(account_id, slug)
            mocker.stop(failing)

            with _org_session(org_id) as session:
                assert session.get(Customer, customer_id).first_name == ANONYMIZED_PLACEHOLDER
            assert CustomerAccountOrgLink.query.filter_by(customer_account_id=account_id).count() == 1

            result = CustomerAccountDeletionService.delete_org_data(account_id, slug)

            assert result == {"deleted": False, "anonymized": True, "account_deleted": True}
            assert CustomerAccountOrgLink.query.filter_by(customer_account_id=account_id).count() == 0
            assert db.session.get(CustomerAccount, account_id) is None
