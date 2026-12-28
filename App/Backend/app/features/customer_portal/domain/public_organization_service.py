"""Domain service backing the public (unauthenticated) organization lookup."""

from app.core.shared.db.org_context import resolve_public_org


class PublicOrganizationService:
    """Exposes an organization's public identity for the customer-facing PWA."""

    @staticmethod
    def get_organization(org_slug: str) -> dict:
        """Return an organization's public display identity for a given slug.

        Backs the PWA's app header, which shows whose Advent calendar the
        visitor is looking at. Deliberately narrow: only the two fields
        that are already public (the slug is in the URL customers use to
        reach the calendar, and the name is printed on the calendar
        itself). No counts, no ids, no internal state.

        Args:
            org_slug: The organization's public slug.

        Returns:
            A dict with the organization's `name` and `slug`.

        Raises:
            NotFoundError: If `org_slug` doesn't resolve to an active
                organization (`error_code="organization.not_found"`).
        """
        organization = resolve_public_org(org_slug)
        return {"name": organization.name, "slug": organization.slug}
