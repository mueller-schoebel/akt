"""Business logic for accepting/rejecting a customer's pending_contact_change.

Split out of CustomerService (which delegates here) purely to keep both
files under this repo's 200-line convention — mirrors how CustomerService
already delegates winning-number operations to WinningNumberService.
"""

from app.core.shared.db.org_context import get_current_org_session
from app.core.shared.exceptions import NotFoundError
from app.features.membership.customer.domain.models import Customer


class CustomerContactChangeService:
    """Accept/reject a customer's self-service pending_contact_change."""

    @staticmethod
    def accept_contact_change(customer_id: int) -> Customer:
        """Apply a customer's pending_contact_change and clear it.

        Args:
            customer_id: The Customer's id.

        Returns:
            The updated customer.

        Raises:
            NotFoundError: If no customer matches `customer_id`
                (`error_code="customer.not_found"`) or if there is no
                unresolved pending change
                (`error_code="customer.no_pending_contact_change"`).
        """
        customer = CustomerContactChangeService._get_pending_or_404(customer_id)
        pending = customer.pending_contact_change
        customer.first_name = pending["first_name"]
        customer.last_name = pending["last_name"]
        customer.street = pending["street"]
        customer.city = pending["city"]
        customer.postal_code = pending["postal_code"]
        customer.pending_contact_change = None
        get_current_org_session().commit()
        return customer

    @staticmethod
    def reject_contact_change(customer_id: int) -> Customer:
        """Discard a customer's pending_contact_change without applying it.

        Args:
            customer_id: The Customer's id.

        Returns:
            The updated customer.

        Raises:
            NotFoundError: If no customer matches `customer_id`
                (`error_code="customer.not_found"`) or if there is no
                unresolved pending change
                (`error_code="customer.no_pending_contact_change"`).
        """
        customer = CustomerContactChangeService._get_pending_or_404(customer_id)
        customer.pending_contact_change = None
        get_current_org_session().commit()
        return customer

    @staticmethod
    def _get_pending_or_404(customer_id: int) -> Customer:
        session = get_current_org_session()
        customer = session.get(Customer, customer_id)
        if not customer:
            raise NotFoundError(
                f"Customer with ID {customer_id} not found",
                error_code="customer.not_found",
            )
        if not customer.pending_contact_change:
            raise NotFoundError(
                "This customer has no unresolved contact change request",
                error_code="customer.no_pending_contact_change",
            )
        return customer
