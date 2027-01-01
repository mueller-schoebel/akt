"""Business logic for admin updates to draw assignments (HAP-24)."""

from typing import Any, cast

from app.core.shared.exceptions import NotFoundError, ValidationError
from app.features.membership.customer.domain.models import WinningNumber
from app.features.tombola.draw.domain.draw_assignment_model import DrawAssignment
from app.features.tombola.draw.domain.draw_supersession import current_draw_ids

#: Every status an assignment can have (``DrawAssignment.status``), in workflow order.
ASSIGNMENT_STATUSES = ("offen", "verteilt", "problem")


class DrawAssignmentService:
    """Update a DrawAssignment's admin-editable fields and pending changes."""

    @staticmethod
    def update_assignment(session, assignment_id: int, data: dict[str, Any]) -> DrawAssignment:
        """Update notes/status/delivery_method, freezing the address snapshot on exit from "offen".

        Args:
            session: The current org-scoped session.
            assignment_id: The DrawAssignment's id.
            data: A subset of `{notes, status, delivery_method}`.

        Returns:
            The updated assignment.

        Raises:
            NotFoundError: If no assignment matches `assignment_id`
                (`error_code="draw_assignment.not_found"`).
            ValidationError: If `status` isn't one of the recognized values
                (`error_code="draw_assignment.invalid_status"`).
        """
        assignment = DrawAssignmentService._get_or_404(session, assignment_id)

        if "notes" in data:
            assignment.notes = data["notes"]

        if "status" in data:
            if data["status"] not in ASSIGNMENT_STATUSES:
                raise ValidationError(
                    f"Invalid status. Must be one of: {', '.join(ASSIGNMENT_STATUSES)}",
                    error_code="draw_assignment.invalid_status",
                )
            was_offen = assignment.status == "offen"
            assignment.status = data["status"]
            if was_offen and assignment.status != "offen":
                DrawAssignmentService._freeze_address_snapshot(session, assignment)

        if "delivery_method" in data:
            assignment.delivery_method = data["delivery_method"]

        session.commit()
        return assignment

    @staticmethod
    def accept_pending_change(session, assignment_id: int) -> DrawAssignment:
        """Apply an assignment's pending_change_request and clear it.

        Address fields overwrite `address_snapshot` (never the shared
        `Customer` row directly — see the HAP-23 design spec's rule on why
        address changes are per-assignment-reviewed); `delivery_method`
        overwrites the assignment's own field.

        Args:
            session: The current org-scoped session.
            assignment_id: The DrawAssignment's id.

        Returns:
            The updated assignment.

        Raises:
            NotFoundError: If no assignment matches `assignment_id`
                (`error_code="draw_assignment.not_found"`).
            ValidationError: If there is no unresolved pending change
                (`error_code="draw_assignment.no_pending_change"`).
        """
        assignment = DrawAssignmentService._get_or_404(session, assignment_id)
        pending = DrawAssignmentService._require_pending(assignment)

        # Always write all three keys, even if the pending change only
        # touched one: address_snapshot's other producer (_freeze_address_
        # snapshot) always writes the full triple, and a partial dict here
        # would make the two call sites' output shapes diverge for
        # whatever a caller iterates over.
        has_address_change = any(
            pending.get(field) for field in ("street", "city", "postal_code")
        )
        if has_address_change:
            snapshot = dict.fromkeys(("street", "city", "postal_code"))
            snapshot.update(assignment.address_snapshot or {})
            for field in ("street", "city", "postal_code"):
                if pending.get(field):
                    snapshot[field] = pending[field]
            assignment.address_snapshot = snapshot

        if pending.get("delivery_method"):
            assignment.delivery_method = pending["delivery_method"]

        assignment.pending_change_request = None
        session.commit()
        return assignment

    @staticmethod
    def reject_pending_change(session, assignment_id: int) -> DrawAssignment:
        """Discard an assignment's pending_change_request without applying it.

        Args:
            session: The current org-scoped session.
            assignment_id: The DrawAssignment's id.

        Returns:
            The updated assignment.

        Raises:
            NotFoundError: If no assignment matches `assignment_id`
                (`error_code="draw_assignment.not_found"`).
            ValidationError: If there is no unresolved pending change
                (`error_code="draw_assignment.no_pending_change"`).
        """
        assignment = DrawAssignmentService._get_or_404(session, assignment_id)
        DrawAssignmentService._require_pending(assignment)

        assignment.pending_change_request = None
        session.commit()
        return assignment

    @staticmethod
    def _get_or_404(session, assignment_id: int) -> DrawAssignment:
        assignment = session.get(DrawAssignment, assignment_id)
        if assignment is None:
            raise NotFoundError(
                f"Assignment with ID {assignment_id} not found",
                error_code="draw_assignment.not_found",
            )
        return cast(DrawAssignment, assignment)

    @staticmethod
    def _require_pending(assignment: DrawAssignment) -> dict[str, Any]:
        pending = assignment.pending_change_request
        if not pending or not isinstance(pending, dict):
            raise ValidationError(
                "This assignment has no unresolved change request",
                error_code="draw_assignment.no_pending_change",
            )
        return cast(dict[str, Any], pending)

    @staticmethod
    def freeze_snapshots_for_claimed_winning_number(session, winning_number: WinningNumber) -> None:
        """Retroactively freeze any assignment that exited "offen" before this ticket was claimed.

        `update_assignment`'s offen-exit freeze (`_freeze_address_snapshot`)
        fires exactly once, the moment an admin moves an assignment's status
        away from "offen" — if the ticket's `WinningNumber` was still blank
        (no `customer_id`) at that moment, the freeze is skipped and never
        retried, since the gate on `update_assignment` never re-fires for
        the same assignment. `WinningNumberClaimService.claim_winning_number`
        calls this right after linking a `Customer` to a `WinningNumber`, so
        a claim arriving after that one-shot freeze still gets a snapshot
        (HAP-35) — using the same fields `_freeze_address_snapshot` writes.

        Args:
            session: The org-scoped session `winning_number` was loaded on.
            winning_number: The just-claimed WinningNumber, `.customer` resolvable.
        """
        customer = winning_number.customer
        if customer is None:
            return
        assignments = (
            session.query(DrawAssignment)
            .filter(
                DrawAssignment.winning_number == winning_number.number,
                DrawAssignment.status != "offen",
                DrawAssignment.address_snapshot.is_(None),
                DrawAssignment.draw_result_id.in_(current_draw_ids()),
            )
            .all()
        )
        for assignment in assignments:
            if assignment.draw_date.year != winning_number.year:
                continue
            assignment.address_snapshot = {
                "street": customer.street,
                "city": customer.city,
                "postal_code": customer.postal_code,
            }

    @staticmethod
    def _freeze_address_snapshot(session, assignment: DrawAssignment) -> None:
        if assignment.address_snapshot is not None or not assignment.winning_number:
            return
        wn = (
            session.query(WinningNumber)
            .filter_by(number=assignment.winning_number, year=assignment.draw_date.year)
            .first()
        )
        if wn is None or wn.customer is None:
            return
        customer = wn.customer
        assignment.address_snapshot = {
            "street": customer.street,
            "city": customer.city,
            "postal_code": customer.postal_code,
        }
