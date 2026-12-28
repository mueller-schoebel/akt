"""Tests for the public (unauthenticated) organization lookup service."""

import pytest

from app.core.shared.exceptions import NotFoundError
from app.features.customer_portal.domain.public_organization_service import (
    PublicOrganizationService,
)


class TestGetOrganization:
    """Test cases for PublicOrganizationService.get_organization."""

    def test_returns_name_and_slug_for_a_known_slug(self, app, test_organization):
        """A known slug resolves to the organization's public name and slug."""
        with app.app_context():
            result = PublicOrganizationService.get_organization(
                test_organization["slug"]
            )

        assert result == {
            "name": test_organization["name"],
            "slug": test_organization["slug"],
        }

    def test_returns_only_public_identity_fields(self, app, test_organization):
        """The payload never leaks internal fields (id, is_demo, timestamps)."""
        with app.app_context():
            result = PublicOrganizationService.get_organization(
                test_organization["slug"]
            )

        assert set(result) == {"name", "slug"}

    def test_unknown_slug_raises_not_found_with_error_code(self, app):
        """An unknown slug raises NotFoundError carrying organization.not_found."""
        with app.app_context(), pytest.raises(NotFoundError) as exc_info:
            PublicOrganizationService.get_organization("does-not-exist")

        assert exc_info.value.error_code == "organization.not_found"
