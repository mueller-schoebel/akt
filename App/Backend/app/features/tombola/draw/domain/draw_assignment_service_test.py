"""Tests for DrawAssignmentService."""

from datetime import date

import pytest

from app.core.shared.db.org_engine import get_org_session
from app.core.shared.exceptions import NotFoundError, ValidationError
from app.features.membership.customer.domain.models import Customer, WinningNumber
from app.features.membership.donator.domain.models import Donator
from app.features.tombola.draw.domain.draw_assignment_model import DrawAssignment
from app.features.tombola.draw.domain.draw_assignment_service import (
    DrawAssignmentService,
)
from app.features.tombola.draw.domain.draw_model import DrawResult
from app.features.tombola.item.domain.item_model import Item


@pytest.fixture
def org_session(app, test_organization):
    """An org-scoped session, closed on teardown even if the test's assertions fail.

    A bare `session.close()` at the end of a test body is skipped whenever
    an earlier `assert` in that same body raises — leaving the session
    open and blocking `test_organization`'s own schema-drop teardown
    (confirmed empirically: this is not theoretical).
    """
    with app.app_context():
        session = get_org_session(test_organization["id"])
        yield session
        session.close()


def _seed_assignment(org_id, year=2026, number=7, status="offen", customer=None, pending=None):
    session = get_org_session(org_id)
    donator = Donator(name="Bäckerei Müller")
    session.add(donator)
    session.flush()
    item = Item(name="Adventskranz", quantity=1, donator_id=donator.id, year=year, unit_price=25)
    session.add(item)
    draw_result = DrawResult(year=year)
    session.add(draw_result)
    session.flush()

    if customer is not None:
        customer = session.merge(customer)
        session.flush()
        wn = WinningNumber(customer_id=customer.id, number=number, year=year)
        session.add(wn)
        session.flush()

    assignment = DrawAssignment(
        draw_result_id=draw_result.id,
        item_id=item.id,
        draw_date=date(year, 12, 3),
        winning_number=number if customer is not None else None,
        status=status,
        pending_change_request=pending,
    )
    session.add(assignment)
    session.commit()
    assignment_id = assignment.id
    customer_id = customer.id if customer is not None else None
    session.close()
    return assignment_id, customer_id


class TestUpdateAssignment:
    """Test cases for DrawAssignmentService.update_assignment."""

    def test_updates_notes_status_and_delivery_method(self, org_session, test_organization):
        """All three fields update when present in the payload."""
        assignment_id, _ = _seed_assignment(test_organization["id"])

        updated = DrawAssignmentService.update_assignment(
            org_session,
            assignment_id,
            {"notes": "fragile", "status": "verteilt", "delivery_method": "DHL"},
        )

        assert updated.notes == "fragile"
        assert updated.status == "verteilt"
        assert updated.delivery_method == "DHL"

    def test_rejects_invalid_status(self, org_session, test_organization):
        """An unrecognized status value is rejected."""
        assignment_id, _ = _seed_assignment(test_organization["id"])

        with pytest.raises(ValidationError) as exc_info:
            DrawAssignmentService.update_assignment(
                org_session, assignment_id, {"status": "not-a-status"}
            )

        assert exc_info.value.error_code == "draw_assignment.invalid_status"

    def test_raises_not_found_for_unknown_assignment(self, org_session):
        """An unknown assignment id raises NotFoundError."""
        with pytest.raises(NotFoundError) as exc_info:
            DrawAssignmentService.update_assignment(org_session, 999999, {"notes": "x"})

        assert exc_info.value.error_code == "draw_assignment.not_found"

    def test_freezes_address_snapshot_on_first_exit_from_offen(self, org_session, test_organization):
        """Leaving 'offen' for the first time freezes the customer's current address."""
        customer = Customer(
            first_name="Erika", last_name="Muster", street="Hauptstr. 1", city="Berlin", postal_code="10115"
        )
        assignment_id, _ = _seed_assignment(
            test_organization["id"], status="offen", customer=customer
        )

        updated = DrawAssignmentService.update_assignment(
            org_session, assignment_id, {"status": "verteilt"}
        )

        assert updated.address_snapshot == {
            "street": "Hauptstr. 1",
            "city": "Berlin",
            "postal_code": "10115",
        }

    def test_does_not_refreeze_an_existing_snapshot(self, org_session, test_organization):
        """A later status change doesn't overwrite an already-frozen snapshot."""
        customer = Customer(
            first_name="Erika", last_name="Muster", street="Hauptstr. 1", city="Berlin", postal_code="10115"
        )
        assignment_id, customer_id = _seed_assignment(
            test_organization["id"], status="offen", customer=customer
        )
        DrawAssignmentService.update_assignment(org_session, assignment_id, {"status": "problem"})

        # Address changes after the freeze (simulating an admin-accepted
        # change elsewhere) must not be silently re-captured by a mere
        # status bounce between the two non-"offen" statuses.
        customer_row = org_session.get(Customer, customer_id)
        customer_row.street = "New Address 2"
        org_session.commit()
        updated = DrawAssignmentService.update_assignment(
            org_session, assignment_id, {"status": "verteilt"}
        )

        assert updated.address_snapshot["street"] == "Hauptstr. 1"

    def test_leaves_snapshot_null_when_assignment_has_no_customer_yet(
        self, org_session, test_organization
    ):
        """An unclaimed (blank-ticket) assignment gets no snapshot on status change."""
        assignment_id, _ = _seed_assignment(test_organization["id"], status="offen")

        updated = DrawAssignmentService.update_assignment(
            org_session, assignment_id, {"status": "problem"}
        )

        assert updated.address_snapshot is None


class TestAcceptPendingChange:
    """Test cases for DrawAssignmentService.accept_pending_change."""

    def test_applies_delivery_method_and_address_into_snapshot(self, org_session, test_organization):
        """Accepting merges the pending fields into delivery_method/address_snapshot."""
        assignment_id, _ = _seed_assignment(
            test_organization["id"],
            status="verteilt",
            pending={
                "delivery_method": "Abholung",
                "street": "New Street 5",
                "requested_at": "2026-08-24T12:00:00+00:00",
            },
        )

        updated = DrawAssignmentService.accept_pending_change(org_session, assignment_id)

        assert updated.delivery_method == "Abholung"
        assert updated.address_snapshot == {
            "street": "New Street 5",
            "city": None,
            "postal_code": None,
        }
        assert updated.pending_change_request is None

    def test_raises_when_no_pending_change(self, org_session, test_organization):
        """Accepting an assignment with no pending change raises ValidationError."""
        assignment_id, _ = _seed_assignment(test_organization["id"])

        with pytest.raises(ValidationError) as exc_info:
            DrawAssignmentService.accept_pending_change(org_session, assignment_id)

        assert exc_info.value.error_code == "draw_assignment.no_pending_change"

    def test_raises_when_pending_change_is_malformed(self, org_session, test_organization):
        """A non-dict pending_change_request is treated as no pending change."""
        assignment_id, _ = _seed_assignment(
            test_organization["id"], status="verteilt", pending=["not", "a", "dict"]
        )

        with pytest.raises(ValidationError) as exc_info:
            DrawAssignmentService.accept_pending_change(org_session, assignment_id)

        assert exc_info.value.error_code == "draw_assignment.no_pending_change"

    def test_preserves_existing_snapshot_fields_not_in_the_pending_change(
        self, org_session, test_organization
    ):
        """Accepting a delivery_method-only change doesn't blank out an existing snapshot."""
        assignment_id, _ = _seed_assignment(
            test_organization["id"],
            status="verteilt",
            pending={"delivery_method": "Abholung", "requested_at": "2026-08-24T12:00:00+00:00"},
        )
        assignment = org_session.get(DrawAssignment, assignment_id)
        assignment.address_snapshot = {"street": "Old St", "city": "Old City", "postal_code": "00000"}
        org_session.commit()

        updated = DrawAssignmentService.accept_pending_change(org_session, assignment_id)

        assert updated.address_snapshot == {
            "street": "Old St",
            "city": "Old City",
            "postal_code": "00000",
        }

    def test_raises_not_found_for_unknown_assignment(self, org_session):
        """An unknown assignment id raises NotFoundError."""
        with pytest.raises(NotFoundError):
            DrawAssignmentService.accept_pending_change(org_session, 999999)


class TestRejectPendingChange:
    """Test cases for DrawAssignmentService.reject_pending_change."""

    def test_clears_the_pending_change_without_applying_it(self, org_session, test_organization):
        """Rejecting discards the proposal and leaves other fields untouched."""
        assignment_id, _ = _seed_assignment(
            test_organization["id"],
            status="verteilt",
            pending={"delivery_method": "Abholung", "requested_at": "2026-08-24T12:00:00+00:00"},
        )

        updated = DrawAssignmentService.reject_pending_change(org_session, assignment_id)

        assert updated.delivery_method == "Versand"
        assert updated.pending_change_request is None

    def test_raises_when_no_pending_change(self, org_session, test_organization):
        """Rejecting an assignment with no pending change raises ValidationError."""
        assignment_id, _ = _seed_assignment(test_organization["id"])

        with pytest.raises(ValidationError) as exc_info:
            DrawAssignmentService.reject_pending_change(org_session, assignment_id)

        assert exc_info.value.error_code == "draw_assignment.no_pending_change"
