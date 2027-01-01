"""Tests for PortalAssignmentService."""

from datetime import date

import pytest

from app.core.shared.db.org_engine import get_org_session
from app.core.shared.exceptions import NotFoundError, ValidationError
from app.features.customer_portal.domain.portal_assignment_service import (
    PortalAssignmentService,
)
from app.features.customer_portal.domain.portal_change_request_service import (
    PortalChangeRequestService,
)
from app.features.membership.customer.domain.models import Customer, WinningNumber
from app.features.membership.customer_account.domain.services import (
    CustomerAccountService,
)
from app.features.membership.donator.domain.models import Donator
from app.features.tombola.draw.domain.draw_assignment_model import DrawAssignment
from app.features.tombola.draw.domain.draw_model import DrawResult
from app.features.tombola.draw.domain.draw_supersession import mark_superseded
from app.features.tombola.item.domain.item_model import Item
from app.features.tombola.year.domain.delivery_method_model import DeliveryMethod


def _seed_assignment(org_id, year=2026, number=7, status="offen", customer=None):
    session = get_org_session(org_id)
    donator = Donator(name="Bäckerei Müller")
    session.add(donator)
    session.flush()
    item = Item(name="Adventskranz", quantity=1, donator_id=donator.id, year=year, unit_price=25)
    session.add(item)
    draw_result = DrawResult(year=year)
    session.add(draw_result)
    session.flush()

    if customer is None:
        customer = Customer(first_name="Erika", last_name="Muster")
        session.add(customer)
        session.flush()
    else:
        customer = session.merge(customer)

    wn = WinningNumber(customer_id=customer.id, number=number, year=year)
    session.add(wn)
    session.flush()

    assignment = DrawAssignment(
        draw_result_id=draw_result.id,
        item_id=item.id,
        draw_date=date(year, 12, 3),
        winning_number=number,
        status=status,
    )
    session.add(assignment)
    if not session.query(DeliveryMethod).filter_by(year=year).first():
        session.add_all(
            [
                DeliveryMethod(year=year, name="Versand", is_default=True),
                DeliveryMethod(year=year, name="Abholung", is_default=True),
            ]
        )
    session.commit()
    assignment_id = assignment.id
    customer_id = customer.id
    session.close()
    return assignment_id, customer_id


class TestListDeliveryMethods:
    """Test cases for PortalAssignmentService.list_delivery_methods."""

    def test_returns_defaults_first(self, app, test_organization):
        """Default methods are listed, defaults sorted before custom ones."""
        with app.app_context():
            session = get_org_session(test_organization["id"])
            session.add_all(
                [
                    DeliveryMethod(year=2026, name="Kurier", is_default=False),
                    DeliveryMethod(year=2026, name="Versand", is_default=True),
                ]
            )
            session.commit()
            session.close()

            methods = PortalAssignmentService.list_delivery_methods(
                test_organization["slug"], 2026
            )

            assert [m["name"] for m in methods] == ["Versand", "Kurier"]


    def test_falls_back_to_unpersisted_defaults_when_none_configured(
        self, app, test_organization
    ):
        """An org with no rows for the year gets Versand/Abholung with synthetic ids."""
        with app.app_context():
            methods = PortalAssignmentService.list_delivery_methods(
                test_organization["slug"], 2026
            )

            assert [m["name"] for m in methods] == ["Versand", "Abholung"]
            assert all(m["id"] < 0 for m in methods)


class TestListMyAssignments:
    """Test cases for PortalAssignmentService.list_my_assignments."""

    def test_returns_assignments_for_the_linked_customer(self, app, test_organization):
        """Assignments for a Customer linked to the calling account are returned."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="buyer@example.com", password="SecurePass123!"
            )
            session = get_org_session(test_organization["id"])
            customer = Customer(
                first_name="Erika", last_name="Muster", portal_account_id=account.id
            )
            session.add(customer)
            session.flush()
            session.commit()
            session.close()
            _seed_assignment(test_organization["id"], customer=customer)

            assignments = PortalAssignmentService.list_my_assignments(
                account.id, test_organization["slug"]
            )

            assert len(assignments) == 1
            assert assignments[0]["status"] == "offen"
            assert assignments[0]["item_name"] == "Adventskranz"

    def test_excludes_another_customers_assignment_with_the_same_number(
        self, app, test_organization
    ):
        """Same ticket number, different customer/year: never leaked to this account.

        `WinningNumber.number` is only unique per year, so a naive
        number-only filter would need to be narrowed correctly — this
        proves the (number, year) pairing actually does that.
        """
        with app.app_context():
            account = CustomerAccountService.register(
                email="buyer@example.com", password="SecurePass123!"
            )
            session = get_org_session(test_organization["id"])
            customer = Customer(
                first_name="Erika", last_name="Muster", portal_account_id=account.id
            )
            session.add(customer)
            session.commit()
            session.close()
            _seed_assignment(test_organization["id"], year=2026, number=7, customer=customer)
            # Same number, different year, different (walk-in) customer.
            _seed_assignment(test_organization["id"], year=2025, number=7)

            assignments = PortalAssignmentService.list_my_assignments(
                account.id, test_organization["slug"]
            )

            assert len(assignments) == 1
            assert assignments[0]["year"] == 2026

    def test_returns_empty_list_when_account_has_no_linked_customer(
        self, app, test_organization
    ):
        """An account with no Customer row in this org gets an empty list."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="buyer@example.com", password="SecurePass123!"
            )

            assignments = PortalAssignmentService.list_my_assignments(
                account.id, test_organization["slug"]
            )

            assert assignments == []


class TestProposeChange:
    """Test cases for PortalAssignmentService.propose_change."""

    def _link_account_and_customer(self, org_id, account_id):
        session = get_org_session(org_id)
        customer = Customer(
            first_name="Erika", last_name="Muster", portal_account_id=account_id
        )
        session.add(customer)
        session.commit()
        session.close()
        return customer

    def test_delivery_method_applies_directly_while_offen(self, app, test_organization):
        """A delivery_method change on an 'offen' assignment applies immediately."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="buyer@example.com", password="SecurePass123!"
            )
            customer = self._link_account_and_customer(
                test_organization["id"], account.id
            )
            assignment_id, _ = _seed_assignment(
                test_organization["id"], status="offen", customer=customer
            )

            result = PortalAssignmentService.propose_change(
                account.id,
                test_organization["slug"],
                assignment_id,
                {"delivery_method": "Abholung"},
            )

            assert result["delivery_method"] == "Abholung"
            assert result["pending_change_request"] is None

    def test_address_change_always_goes_to_pending_even_while_offen(
        self, app, test_organization
    ):
        """Address edits never apply directly: Customer's address is shared

        across every assignment that customer holds, so a direct write
        through one 'offen' assignment could silently move the shipping
        address already recorded for a different, already-'verteilt' one.
        """
        with app.app_context():
            account = CustomerAccountService.register(
                email="buyer@example.com", password="SecurePass123!"
            )
            customer = self._link_account_and_customer(
                test_organization["id"], account.id
            )
            assignment_id, _ = _seed_assignment(
                test_organization["id"], status="offen", customer=customer
            )

            result = PortalAssignmentService.propose_change(
                account.id,
                test_organization["slug"],
                assignment_id,
                {"street": "Hauptstr. 1"},
            )

            assert result["address"]["street"] is None  # unchanged
            assert result["pending_change_request"]["street"] == "Hauptstr. 1"

    def test_creates_pending_request_when_not_offen(self, app, test_organization):
        """A change on a 'problem' assignment is stored for organizer review."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="buyer@example.com", password="SecurePass123!"
            )
            customer = self._link_account_and_customer(
                test_organization["id"], account.id
            )
            assignment_id, _ = _seed_assignment(
                test_organization["id"], status="problem", customer=customer
            )

            result = PortalAssignmentService.propose_change(
                account.id,
                test_organization["slug"],
                assignment_id,
                {"delivery_method": "Abholung"},
            )

            assert result["delivery_method"] == "Versand"  # unchanged
            assert result["pending_change_request"]["delivery_method"] == "Abholung"
            assert "requested_at" in result["pending_change_request"]

    def test_rejects_change_on_distributed_assignment(self, app, test_organization):
        """A 'verteilt' prize has nothing left to change (HAP-44)."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="buyer@example.com", password="SecurePass123!"
            )
            customer = self._link_account_and_customer(
                test_organization["id"], account.id
            )
            assignment_id, _ = _seed_assignment(
                test_organization["id"], status="verteilt", customer=customer
            )

            with pytest.raises(ValidationError) as exc_info:
                PortalAssignmentService.propose_change(
                    account.id,
                    test_organization["slug"],
                    assignment_id,
                    {"delivery_method": "Abholung"},
                )

            assert exc_info.value.error_code == "draw_assignment.already_distributed"

    def test_rejects_assignment_not_owned_by_the_account(self, app, test_organization):
        """An assignment linked to a different customer raises NotFoundError."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="buyer@example.com", password="SecurePass123!"
            )
            self._link_account_and_customer(test_organization["id"], account.id)
            assignment_id, _ = _seed_assignment(test_organization["id"])  # other customer

            with pytest.raises(NotFoundError) as exc_info:
                PortalAssignmentService.propose_change(
                    account.id,
                    test_organization["slug"],
                    assignment_id,
                    {"delivery_method": "Abholung"},
                )

            assert exc_info.value.error_code == "draw_assignment.not_found"

    def test_rejects_unknown_assignment_id(self, app, test_organization):
        """A non-existent assignment id raises NotFoundError."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="buyer@example.com", password="SecurePass123!"
            )
            self._link_account_and_customer(test_organization["id"], account.id)

            with pytest.raises(NotFoundError) as exc_info:
                PortalAssignmentService.propose_change(
                    account.id,
                    test_organization["slug"],
                    999999,
                    {"delivery_method": "Abholung"},
                )

            assert exc_info.value.error_code == "draw_assignment.not_found"

    def test_rejects_empty_payload(self, app, test_organization):
        """A payload with no recognized field is rejected, not silently accepted."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="buyer@example.com", password="SecurePass123!"
            )
            customer = self._link_account_and_customer(
                test_organization["id"], account.id
            )
            assignment_id, _ = _seed_assignment(
                test_organization["id"], status="offen", customer=customer
            )

            with pytest.raises(ValidationError) as exc_info:
                PortalAssignmentService.propose_change(
                    account.id, test_organization["slug"], assignment_id, {}
                )

            assert exc_info.value.error_code == "draw_assignment.no_changes"

    def test_rejects_delivery_method_not_configured_for_the_org(
        self, app, test_organization
    ):
        """A delivery_method not among the org's configured methods is rejected."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="buyer@example.com", password="SecurePass123!"
            )
            customer = self._link_account_and_customer(
                test_organization["id"], account.id
            )
            assignment_id, _ = _seed_assignment(
                test_organization["id"], status="offen", customer=customer
            )

            with pytest.raises(ValidationError) as exc_info:
                PortalAssignmentService.propose_change(
                    account.id,
                    test_organization["slug"],
                    assignment_id,
                    {"delivery_method": "Not A Real Method"},
                )

            assert (
                exc_info.value.error_code == "draw_assignment.delivery_method_invalid"
            )

    def test_rejects_a_field_exceeding_its_column_length(self, app, test_organization):
        """An overlong field is rejected before it can hit a DB length constraint."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="buyer@example.com", password="SecurePass123!"
            )
            customer = self._link_account_and_customer(
                test_organization["id"], account.id
            )
            assignment_id, _ = _seed_assignment(
                test_organization["id"], status="offen", customer=customer
            )

            with pytest.raises(ValidationError) as exc_info:
                PortalAssignmentService.propose_change(
                    account.id,
                    test_organization["slug"],
                    assignment_id,
                    {"street": "x" * 201},
                )

            assert exc_info.value.error_code == "draw_assignment.value_too_long"


class TestSupersededDraws:
    """Assignments of a superseded draw are not part of the portal."""

    @pytest.fixture(params=[True, False], ids=["marked", "unmarked"])
    def seeded(self, request, app, test_organization):
        """An account with one replaced (number 7) and one current (8) assignment.

        The replaced draw may lack its marker (stored by an older app version).
        """
        with app.app_context():
            org_id = test_organization["id"]
            account = CustomerAccountService.register(
                email="buyer@example.com", password="SecurePass123!"
            )
            session = get_org_session(org_id)
            customer = Customer(
                first_name="Erika", last_name="Muster", portal_account_id=account.id
            )
            session.add(customer)
            session.commit()
            old_id, _ = _seed_assignment(org_id, number=7, customer=customer)
            session.get(DrawAssignment, old_id).pending_change_request = {
                "delivery_method": "Abholung"
            }
            if request.param:
                mark_superseded(session, 2026)
            session.commit()
            new_id, _ = _seed_assignment(org_id, number=8, customer=customer)
            session.close()
            yield account.id, test_organization["slug"], old_id, new_id

    def test_list_contains_only_the_current_draw(self, seeded):
        """The superseded assignment is not listed."""
        account_id, slug, _, new_id = seeded

        assignments = PortalAssignmentService.list_my_assignments(account_id, slug)

        assert [a["id"] for a in assignments] == [new_id]

    def test_superseded_assignment_cannot_be_changed(self, seeded):
        """Proposing and withdrawing answer like an unknown assignment."""
        account_id, slug, old_id, _ = seeded

        with pytest.raises(NotFoundError) as proposed:
            PortalAssignmentService.propose_change(
                account_id, slug, old_id, {"delivery_method": "Abholung"}
            )
        with pytest.raises(NotFoundError) as withdrawn:
            PortalChangeRequestService.withdraw_change(account_id, slug, old_id)

        assert proposed.value.error_code == "draw_assignment.not_found"
        assert withdrawn.value.error_code == "draw_assignment.not_found"
