"""Tests for the org-retention hard-delete job."""

from datetime import UTC, datetime, timedelta

from app import db
from app.core.shared.jobs.org_retention import run_hard_delete_expired_organizations
from app.features.membership.auth.domain.user_model import User
from app.features.membership.organization.domain.organization_model import (
    Organization,
)
from app.features.membership.organization.domain.organization_service import (
    OrganizationService,
)


class TestRunHardDeleteExpiredOrganizations:
    """Test cases for the hard-delete job."""

    def test_hard_deletes_organizations_past_the_retention_window(self, app):
        """Create + soft-delete an org, backdate deleted_at to 31 days ago, run the job, assert the org is gone."""
        with app.app_context():
            # Create an organization
            org, _ = OrganizationService.create_organization(
                name="Test Org to Delete",
                slug="test-org-delete",
                admin_username="admin",
                admin_email="admin@test.example.com",
                admin_password="TestPass123!",
            )
            org_id = org.id

            # Soft-delete it and backdate to 31 days ago
            org.deleted_at = datetime.now(UTC) - timedelta(days=31)
            db.session.commit()

            # Verify it exists before the job runs
            org_from_db = db.session.get(Organization, org_id)
            assert org_from_db is not None
            assert org_from_db.deleted_at is not None

            # Run the job
            run_hard_delete_expired_organizations(app)

            # Refresh the session to clear any cached objects
            db.session.expire_all()

            # Verify it's now gone
            org_from_db = db.session.get(Organization, org_id)
            assert org_from_db is None

            # Verify users are also gone
            users = User.query.filter_by(organization_id=org_id).all()
            assert len(users) == 0

    def test_leaves_organizations_within_the_window_untouched(self, app):
        """Soft-delete an org 5 days ago; assert it still exists after the job runs."""
        with app.app_context():
            # Create an organization
            org, _ = OrganizationService.create_organization(
                name="Test Org Within Window",
                slug="test-org-within-window",
                admin_username="admin",
                admin_email="admin@test.example.com",
                admin_password="TestPass123!",
            )
            org_id = org.id

            # Soft-delete it and backdate to 5 days ago (within 30-day window)
            org.deleted_at = datetime.now(UTC) - timedelta(days=5)
            db.session.commit()

            # Run the job
            run_hard_delete_expired_organizations(app)

            # Verify it still exists
            org_from_db = db.session.get(Organization, org_id)
            assert org_from_db is not None
            assert org_from_db.deleted_at is not None

            # Cleanup
            from app.features.membership.organization.domain.org_test_utils import (
                cleanup_org,
            )
            cleanup_org(org_from_db)

    def test_leaves_active_organizations_untouched(self, app):
        """An org with deleted_at=None must never be touched."""
        with app.app_context():
            # Create an organization (active, no deletion)
            org, _ = OrganizationService.create_organization(
                name="Test Active Org",
                slug="test-active-org",
                admin_username="admin",
                admin_email="admin@test.example.com",
                admin_password="TestPass123!",
            )
            org_id = org.id

            # Verify it's active (deleted_at is None)
            org_from_db = db.session.get(Organization, org_id)
            assert org_from_db.deleted_at is None

            # Run the job
            run_hard_delete_expired_organizations(app)

            # Verify it still exists and is still active
            org_from_db = db.session.get(Organization, org_id)
            assert org_from_db is not None
            assert org_from_db.deleted_at is None

            # Cleanup
            from app.features.membership.organization.domain.org_test_utils import (
                cleanup_org,
            )
            cleanup_org(org_from_db)
