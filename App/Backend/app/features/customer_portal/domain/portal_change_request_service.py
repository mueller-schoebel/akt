"""Customer-side withdrawal of an unresolved assignment change request (HAP-44)."""

import uuid
from typing import Any

from app.core.shared.db.org_context import get_public_org_session
from app.core.shared.exceptions import ValidationError
from app.features.customer_portal.domain.portal_assignment_access import (
    assignment_to_dict,
    load_owned_assignment,
)


class PortalChangeRequestService:
    """Manage the calling CustomerAccount's own pending change requests."""

    @staticmethod
    def withdraw_change(
        customer_account_id: uuid.UUID, org_slug: str, assignment_id: int
    ) -> dict[str, Any]:
        """Discard the calling account's own unresolved change request.

        Args:
            customer_account_id: The calling account's id (for ownership).
            org_slug: The organization's public slug.
            assignment_id: The DrawAssignment's id.

        Returns:
            The updated assignment dict.

        Raises:
            NotFoundError: If the assignment doesn't exist or isn't linked to
                the calling account (`error_code="draw_assignment.not_found"`).
            ValidationError: If there is no unresolved change request
                (`error_code="draw_assignment.no_pending_change"`).
        """
        session = get_public_org_session(org_slug)
        try:
            customer, assignment = load_owned_assignment(
                session, customer_account_id, assignment_id
            )
            if not assignment.pending_change_request:
                raise ValidationError(
                    "This assignment has no unresolved change request",
                    error_code="draw_assignment.no_pending_change",
                )
            assignment.pending_change_request = None
            session.commit()
            session.refresh(assignment)
            return assignment_to_dict(assignment, customer)
        finally:
            session.close()
