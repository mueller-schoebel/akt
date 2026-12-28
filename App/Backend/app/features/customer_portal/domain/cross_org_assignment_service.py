"""Business logic for a customer's own prize assignments across every org (HAP-45)."""

import uuid
from typing import Any

from app.core.shared.exceptions import PermissionError
from app.features.customer_portal.domain.portal_assignment_service import (
    PortalAssignmentService,
)
from app.features.membership.customer_account.domain.models import (
    CustomerAccountOrgLink,
)
from app.features.membership.organization.domain.organization_model import (
    Organization,
)


class CrossOrgAssignmentService:
    """Aggregates `PortalAssignmentService.list_my_assignments` across every linked org."""

    @staticmethod
    def list_my_assignments_across_orgs(
        customer_account_id: uuid.UUID,
    ) -> list[dict[str, Any]]:
        """List every DrawAssignment linked to the calling account, across every org.

        Uses `CustomerAccountOrgLink` (the default-bind index populated at
        claim time, see `WinningNumberClaimService._ensure_org_link`) to
        learn which orgs this account has ever claimed a prize in, then
        reuses `PortalAssignmentService.list_my_assignments`'s per-org logic
        for each one — an org with no claims for this account simply
        contributes an empty list, never an error.

        Args:
            customer_account_id: The calling account's id.

        Returns:
            A list of assignment dicts (see `portal_assignment_access.assignment_to_dict`),
            each additionally tagged with `organization_name`/`organization_slug`
            identifying which org it came from.
        """
        links = CustomerAccountOrgLink.query.filter_by(
            customer_account_id=customer_account_id
        ).all()
        if not links:
            return []

        organizations = {
            org.id: org
            for org in Organization.query.filter(
                Organization.id.in_([link.organization_id for link in links]),
                Organization.deleted_at.is_(None),
            ).all()
        }

        results: list[dict[str, Any]] = []
        for link in links:
            organization = organizations.get(link.organization_id)
            if organization is None:
                # Org was soft-deleted since the link was created — skip it
                # rather than erroring the whole cross-org listing.
                continue
            try:
                assignments = PortalAssignmentService.list_my_assignments(
                    customer_account_id=customer_account_id, org_slug=organization.slug
                )
            except PermissionError:
                # Org has since had its PWA disabled (HAP-49) — skip it
                # rather than erroring the whole cross-org listing.
                continue
            for assignment in assignments:
                results.append(
                    {
                        **assignment,
                        "organization_name": organization.name,
                        "organization_slug": organization.slug,
                    }
                )
        return results

    @staticmethod
    def list_my_organizations(customer_account_id: uuid.UUID) -> list[dict[str, Any]]:
        """List every org this account has ever claimed a prize in, with a claim count.

        Backs the customer PWA's org-switcher (`AppHeader` → `OrgSwitcher`):
        the visible entry point into an org a customer already knows, without
        needing a fresh QR code. Reuses `CustomerAccountOrgLink` — the same
        index `list_my_assignments_across_orgs` reads — and, for the count,
        `PortalAssignmentService.list_my_assignments`'s per-org query. This
        duplicates one query-per-org rather than adding a second index, since
        the switcher list is at most a handful of orgs per account.

        Args:
            customer_account_id: The calling account's id.

        Returns:
            A list of dicts `{"name", "slug", "claim_count"}`, one per linked
            org, ordered by `first_claimed_at` (oldest link first) so a
            returning customer sees their first org first.
        """
        links = (
            CustomerAccountOrgLink.query.filter_by(
                customer_account_id=customer_account_id
            )
            .order_by(CustomerAccountOrgLink.first_claimed_at)
            .all()
        )
        if not links:
            return []

        organizations = {
            org.id: org
            for org in Organization.query.filter(
                Organization.id.in_([link.organization_id for link in links]),
                Organization.deleted_at.is_(None),
            ).all()
        }

        results: list[dict[str, Any]] = []
        for link in links:
            organization = organizations.get(link.organization_id)
            if organization is None:
                continue
            try:
                claim_count = len(
                    PortalAssignmentService.list_my_assignments(
                        customer_account_id=customer_account_id,
                        org_slug=organization.slug,
                    )
                )
            except PermissionError:
                # Org has since had its PWA disabled (HAP-49) — skip it
                # rather than erroring the whole org-switcher listing.
                continue
            results.append(
                {
                    "name": organization.name,
                    "slug": organization.slug,
                    "claim_count": claim_count,
                }
            )
        return results
