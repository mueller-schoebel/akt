"""Tests for the demo-org auto-expiry job."""

from datetime import UTC, datetime, timedelta

from app import db
from app.core.shared.jobs.demo_org_expiry import run_expire_demo_org
from app.features.membership.auth.domain.user_model import User
from app.features.membership.organization.domain.app_setting_model import AppSetting
from app.features.membership.organization.domain.organization_model import (
    Organization,
)
from app.features.membership.organization.domain.organization_service import (
    OrganizationService,
)


class TestRunExpireDemoOrg:
    """Test cases for the 1h demo-org expiry job."""

    def test_hard_deletes_demo_org_past_1h_lifetime(self, app):
        """Create a demo org, backdate created_at to 2 hours ago, run the job, assert it's gone."""
        with app.app_context():
            # Create an organization
            org, _ = OrganizationService.create_organization(
                name="Test Demo Org to Expire",
                slug="test-demo-expire",
                admin_username="admin",
                admin_email="admin@test.example.com",
                admin_password="TestPass123!",
            )
            org_id = org.id

            # Mark it as demo and backdate created_at to 2 hours ago
            org.is_demo = True
            org.created_at = datetime.now(UTC) - timedelta(hours=2)
            db.session.commit()

            # Verify it exists before the job runs
            org_from_db = db.session.get(Organization, org_id)
            assert org_from_db is not None
            assert org_from_db.is_demo is True
            assert org_from_db.deleted_at is None

            # Run the job
            run_expire_demo_org(app)

            # Refresh the session to clear any cached objects
            db.session.expire_all()

            # Verify it's now gone
            org_from_db = db.session.get(Organization, org_id)
            assert org_from_db is None

            # Verify users are also gone
            users = User.query.filter_by(organization_id=org_id).all()
            assert len(users) == 0

    def test_leaves_demo_org_within_1h_untouched(self, app):
        """Create a demo org 20 minutes ago; assert it still exists after the job runs."""
        with app.app_context():
            # Create an organization
            org, _ = OrganizationService.create_organization(
                name="Test Demo Org Within Window",
                slug="test-demo-within-window",
                admin_username="admin",
                admin_email="admin@test.example.com",
                admin_password="TestPass123!",
            )
            org_id = org.id

            # Mark it as demo and backdate created_at to 20 minutes ago (within 1h window)
            org.is_demo = True
            org.created_at = datetime.now(UTC) - timedelta(minutes=20)
            db.session.commit()

            # Run the job
            run_expire_demo_org(app)

            # Verify it still exists
            org_from_db = db.session.get(Organization, org_id)
            assert org_from_db is not None
            assert org_from_db.is_demo is True
            assert org_from_db.deleted_at is None

            # Cleanup
            from app.features.membership.organization.domain.org_test_utils import (
                cleanup_org,
            )

            cleanup_org(org_from_db)

    def test_leaves_manually_soft_deleted_demo_org_untouched(self, app):
        """A demo org that is BOTH >1h old AND has deleted_at set must be left completely untouched.

        This is the critical test proving the two-paths-never-conflict claim from the spec:
        a manually soft-deleted demo org (Super-Admin deletion, AT-151's existing path)
        is invisible to this job and handled entirely by AT-151's separate org_retention job.
        """
        with app.app_context():
            # Create an organization
            org, _ = OrganizationService.create_organization(
                name="Test Soft-Deleted Demo Org",
                slug="test-soft-deleted-demo",
                admin_username="admin",
                admin_email="admin@test.example.com",
                admin_password="TestPass123!",
            )
            org_id = org.id

            # Mark it as demo, backdate created_at to 2 hours ago, and soft-delete it
            org.is_demo = True
            org.created_at = datetime.now(UTC) - timedelta(hours=2)
            org.deleted_at = datetime.now(UTC) - timedelta(minutes=10)
            db.session.commit()

            # Verify the initial state
            org_from_db = db.session.get(Organization, org_id)
            assert org_from_db is not None
            assert org_from_db.is_demo is True
            assert org_from_db.deleted_at is not None

            # Run the job
            run_expire_demo_org(app)

            # Refresh the session to clear any cached objects
            db.session.expire_all()

            # Verify the org still exists (untouched by this job)
            org_from_db = db.session.get(Organization, org_id)
            assert org_from_db is not None
            assert org_from_db.is_demo is True
            assert org_from_db.deleted_at is not None

            # Verify the schema still exists (not dropped)
            # Query the information_schema to check if the schema exists
            from sqlalchemy import text

            result = db.session.execute(
                text(
                    "SELECT COUNT(*) FROM information_schema.schemata WHERE schema_name = :schema_name"
                ),
                {"schema_name": org_from_db.schema_name},
            ).scalar()
            assert result == 1, f"Schema {org_from_db.schema_name} should still exist"

            # Cleanup (this org will be cleaned up by AT-151's org_retention job in real usage)
            from app.features.membership.organization.domain.org_test_utils import (
                cleanup_org,
            )

            cleanup_org(org_from_db)

    def test_leaves_non_demo_org_untouched(self, app):
        """A non-demo org that is old is never touched by this job."""
        with app.app_context():
            # Create an organization
            org, _ = OrganizationService.create_organization(
                name="Test Non-Demo Old Org",
                slug="test-non-demo-old",
                admin_username="admin",
                admin_email="admin@test.example.com",
                admin_password="TestPass123!",
            )
            org_id = org.id

            # Do NOT mark it as demo, but backdate created_at to 30 days ago
            # (simulating an old non-demo org that has nothing to do with the demo expiry job)
            org.is_demo = False
            org.created_at = datetime.now(UTC) - timedelta(days=30)
            db.session.commit()

            # Verify it's not a demo org
            org_from_db = db.session.get(Organization, org_id)
            assert org_from_db is not None
            assert org_from_db.is_demo is False
            assert org_from_db.deleted_at is None

            # Run the job
            run_expire_demo_org(app)

            # Verify it still exists
            org_from_db = db.session.get(Organization, org_id)
            assert org_from_db is not None
            assert org_from_db.is_demo is False
            assert org_from_db.deleted_at is None

            # Cleanup
            from app.features.membership.organization.domain.org_test_utils import (
                cleanup_org,
            )

            cleanup_org(org_from_db)


class TestRunExpireDemoOrgConfigurableLifetime:
    """Test cases for the AT-215 configurable ``demo_org_lifetime_minutes`` setting."""

    def test_respects_configured_shorter_lifetime(self, app):
        """A demo org past a configured 10-minute lifetime is expired, even though it's under the 60-minute default."""
        with app.app_context():
            AppSetting.set_int("demo_org_lifetime_minutes", 10)

            org, _ = OrganizationService.create_organization(
                name="Test Demo Org Short Lifetime",
                slug="test-demo-short-lifetime",
                admin_username="admin",
                admin_email="admin@test.example.com",
                admin_password="TestPass123!",
            )
            org_id = org.id
            org.is_demo = True
            org.created_at = datetime.now(UTC) - timedelta(minutes=20)
            db.session.commit()

            try:
                run_expire_demo_org(app)
                db.session.expire_all()

                assert db.session.get(Organization, org_id) is None
            finally:
                db.session.query(AppSetting).filter_by(
                    key="demo_org_lifetime_minutes"
                ).delete()
                db.session.commit()

    def test_respects_configured_longer_lifetime(self, app):
        """A demo org under a configured 120-minute lifetime survives, even though it's past the 60-minute default."""
        with app.app_context():
            AppSetting.set_int("demo_org_lifetime_minutes", 120)

            org, _ = OrganizationService.create_organization(
                name="Test Demo Org Long Lifetime",
                slug="test-demo-long-lifetime",
                admin_username="admin",
                admin_email="admin@test.example.com",
                admin_password="TestPass123!",
            )
            org_id = org.id
            org.is_demo = True
            org.created_at = datetime.now(UTC) - timedelta(minutes=90)
            db.session.commit()

            try:
                run_expire_demo_org(app)
                db.session.expire_all()

                org_from_db = db.session.get(Organization, org_id)
                assert org_from_db is not None
            finally:
                db.session.query(AppSetting).filter_by(
                    key="demo_org_lifetime_minutes"
                ).delete()
                db.session.commit()

                from app.features.membership.organization.domain.org_test_utils import (
                    cleanup_org,
                )

                org_from_db = db.session.get(Organization, org_id)
                if org_from_db is not None:
                    cleanup_org(org_from_db)
