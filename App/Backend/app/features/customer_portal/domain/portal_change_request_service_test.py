"""Tests for PortalChangeRequestService (HAP-44)."""

import pytest

from app.core.shared.db.org_engine import get_org_session
from app.core.shared.exceptions import NotFoundError, ValidationError
from app.features.customer_portal.domain.portal_assignment_service import (
    PortalAssignmentService,
)
from app.features.customer_portal.domain.portal_assignment_service_test import (
    _seed_assignment,
)
from app.features.customer_portal.domain.portal_change_request_service import (
    PortalChangeRequestService,
)
from app.features.membership.customer.domain.models import Customer
from app.features.membership.customer_account.domain.services import (
    CustomerAccountService,
)


class TestWithdrawChange:
    """Test cases for PortalChangeRequestService.withdraw_change."""

    def _setup(self, org_id, status="problem"):
        account = CustomerAccountService.register(
            email="buyer@example.com", password="SecurePass123!"
        )
        session = get_org_session(org_id)
        customer = Customer(first_name="Erika", last_name="Muster", portal_account_id=account.id)
        session.add(customer)
        session.commit()
        session.close()
        assignment_id, _ = _seed_assignment(org_id, status=status, customer=customer)
        return account, assignment_id

    def test_clears_own_pending_request(self, app, test_organization):
        """A submitted request is discarded; the live delivery method is untouched."""
        with app.app_context():
            account, assignment_id = self._setup(test_organization["id"])
            PortalAssignmentService.propose_change(
                account.id, test_organization["slug"], assignment_id, {"delivery_method": "Abholung"}
            )

            result = PortalChangeRequestService.withdraw_change(
                account.id, test_organization["slug"], assignment_id
            )

            assert result["pending_change_request"] is None
            assert result["delivery_method"] == "Versand"

    def test_rejects_when_no_pending_request(self, app, test_organization):
        """Withdrawing with nothing pending raises no_pending_change."""
        with app.app_context():
            account, assignment_id = self._setup(test_organization["id"])

            with pytest.raises(ValidationError) as exc_info:
                PortalChangeRequestService.withdraw_change(
                    account.id, test_organization["slug"], assignment_id
                )

            assert exc_info.value.error_code == "draw_assignment.no_pending_change"

    def test_rejects_assignment_of_another_customer(self, app, test_organization):
        """Another customer's assignment is reported as not found."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="buyer@example.com", password="SecurePass123!"
            )
            session = get_org_session(test_organization["id"])
            session.add(Customer(first_name="A", last_name="B", portal_account_id=account.id))
            session.commit()
            session.close()
            assignment_id, _ = _seed_assignment(test_organization["id"])

            with pytest.raises(NotFoundError) as exc_info:
                PortalChangeRequestService.withdraw_change(
                    account.id, test_organization["slug"], assignment_id
                )

            assert exc_info.value.error_code == "draw_assignment.not_found"
