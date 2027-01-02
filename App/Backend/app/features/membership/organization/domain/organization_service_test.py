"""Tests for OrganizationService.create_organization."""

import uuid
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import pytest
from sqlalchemy import text

from app import db
from app.core.shared.db.org_engine import get_org_engine
from app.core.shared.exceptions import (
    AlreadyExistsError,
    NotFoundError,
    ValidationError,
)
from app.features.membership.auth.domain.token_blacklist_model import TokenBlacklist
from app.features.membership.auth.domain.user_model import User
from app.features.membership.organization.domain.app_setting_model import AppSetting
from app.features.membership.organization.domain.org_feature_flag import (
    XLSX_IMPORT_FLAG,
    OrgFeatureFlag,
)
from app.features.membership.organization.domain.org_test_utils import cleanup_org
from app.features.membership.organization.domain.organization_deletion_service import (
    OrganizationDeletionService,
)
from app.features.membership.organization.domain.organization_model import (
    Organization,
)
from app.features.membership.organization.domain.organization_service import (
    OrganizationService,
)


class TestCreateOrganization:
    """Test cases for OrganizationService.create_organization."""

    def test_creates_organization_row(self, app):
        """Test that create_organization creates a persisted Organization."""
        with app.app_context():
            org, admin = OrganizationService.create_organization(
                name="Test Verein e.V.",
                slug="test-verein",
                admin_username="admin",
                admin_email="admin@test-verein.example.com",
                admin_password="AdminPass123!",
            )

            assert org.id is not None
            assert org.name == "Test Verein e.V."
            assert db.session.get(Organization, org.id) is not None

            self._cleanup(org)

    def test_creates_first_admin_user_in_new_org(self, app):
        """Test that the first admin user is created and scoped to the new org."""
        with app.app_context():
            org, admin = OrganizationService.create_organization(
                name="Test Verein e.V.",
                slug="test-verein",
                admin_username="admin",
                admin_email="admin@test-verein.example.com",
                admin_password="AdminPass123!",
            )

            assert admin.organization_id == org.id
            assert admin.role == "admin"
            assert admin.check_password("AdminPass123!")

            self._cleanup(org)

    def test_provisions_org_schema_with_business_tables(self, app):
        """Test that the new org's Postgres schema is created and migrated."""
        with app.app_context():
            org, _ = OrganizationService.create_organization(
                name="Test Verein e.V.",
                slug="test-verein",
                admin_username="admin",
                admin_email="admin@test-verein.example.com",
                admin_password="AdminPass123!",
            )

            engine = get_org_engine(org.id)
            with engine.connect() as conn:
                result = conn.execute(text("SELECT COUNT(*) FROM donators"))
                assert result.scalar() == 0  # Table exists and is empty

            self._cleanup(org)

    def test_duplicate_org_name_is_allowed(self, app):
        """Test that two organizations may share the same display name (name is not unique)."""
        with app.app_context():
            org1, _ = OrganizationService.create_organization(
                name="Same Name e.V.",
                slug="same-name-1",
                admin_username="admin1",
                admin_email="admin1@test.example.com",
                admin_password="AdminPass123!",
            )
            org2, _ = OrganizationService.create_organization(
                name="Same Name e.V.",
                slug="same-name-2",
                admin_username="admin2",
                admin_email="admin2@test.example.com",
                admin_password="AdminPass123!",
            )

            assert org1.id != org2.id

            self._cleanup(org1)
            self._cleanup(org2)

    def test_duplicate_slug_raises_already_exists(self, app):
        """Test that creating an organization with a taken slug is rejected, not crashed."""
        with app.app_context():
            org, _ = OrganizationService.create_organization(
                name="First Verein e.V.",
                slug="shared-slug",
                admin_username="admin1",
                admin_email="admin1@test.example.com",
                admin_password="AdminPass123!",
            )

            with pytest.raises(AlreadyExistsError) as exc_info:
                OrganizationService.create_organization(
                    name="Second Verein e.V.",
                    slug="shared-slug",
                    admin_username="admin2",
                    admin_email="admin2@test.example.com",
                    admin_password="AdminPass123!",
                )
            assert exc_info.value.error_code == "organization.slug_exists"

            self._cleanup(org)

    def test_rolls_back_organization_row_if_admin_creation_fails(self, app):
        """Test that a failure creating the first admin rolls back the whole operation.

        Mocks ``apply_org_migrations`` — schema provisioning now runs BEFORE
        admin creation, so without this mock it would run for real (and
        succeed) before the too-short-username validation error, leaking a
        real, fully-migrated ``org_<uuid>`` Postgres schema on every test
        run since the exception happens before ``create_organization``
        returns an ``org`` for ``_cleanup()`` to drop. This test's purpose is
        to exercise the admin-creation-fails path specifically, not real
        schema provisioning (that path is covered by
        ``test_rolls_back_organization_row_if_schema_provisioning_fails``
        and ``test_provisions_org_schema_with_business_tables``).
        """
        with (
            app.app_context(),
            patch(
                "app.features.membership.organization.domain.organization_service.apply_org_migrations"
            ),
            pytest.raises(ValidationError),
        ):
            OrganizationService.create_organization(
                name="Should Not Persist e.V.",
                slug="should-not-persist",
                admin_username="a",  # Too short — UserService.create_user rejects this
                admin_email="admin@test.example.com",
                admin_password="AdminPass123!",
            )

        with app.app_context():
            assert (
                Organization.query.filter_by(name="Should Not Persist e.V.").first()
                is None
            )

    def test_rolls_back_organization_row_if_schema_provisioning_fails(self, app):
        """Test that a failure provisioning the schema rolls back the org row too.

        Schema provisioning runs BEFORE the admin user is created precisely
        so a failure here can never leave a usable-looking Organization+User
        pair behind with no schema backing it (``apply_org_migrations`` uses
        a separate Engine/connection from ``db.session``, so it never
        commits the flushed Organization row itself). This covers the
        ordering gap that ``test_rolls_back_organization_row_if_admin_creation_fails``
        does not: that test only exercises the admin-creation-fails path,
        which never touched schema provisioning at all under the old
        ordering.
        """
        with (
            app.app_context(),
            patch(
                "app.features.membership.organization.domain.organization_service.apply_org_migrations",
                side_effect=RuntimeError("simulated schema provisioning failure"),
            ),
            pytest.raises(RuntimeError),
        ):
            OrganizationService.create_organization(
                name="Should Not Persist Either e.V.",
                slug="should-not-persist-either",
                admin_username="admin",
                admin_email="admin@schema-fail.example.com",
                admin_password="AdminPass123!",
            )

        with app.app_context():
            assert (
                Organization.query.filter_by(
                    name="Should Not Persist Either e.V."
                ).first()
                is None
            )
            # The admin user must never have been created either — schema
            # provisioning now runs strictly before UserService.create_user.
            assert (
                User.query.filter_by(email="admin@schema-fail.example.com").first() is None
            )

    _cleanup = staticmethod(cleanup_org)


class TestListOrganizations:
    """Test cases for OrganizationService.list_organizations."""

    def test_returns_all_organizations_including_soft_deleted(self, app):
        """Test that list_organizations returns both active and soft-deleted orgs."""
        with app.app_context():
            # Create two organizations
            org1, _ = OrganizationService.create_organization(
                name="Active Org",
                slug="active-org",
                admin_username="admin1",
                admin_email="admin1@test.example.com",
                admin_password="AdminPass123!",
            )
            org2, _ = OrganizationService.create_organization(
                name="Deleted Org",
                slug="deleted-org",
                admin_username="admin2",
                admin_email="admin2@test.example.com",
                admin_password="AdminPass123!",
            )

            # Soft-delete one organization
            org2.deleted_at = datetime.now(UTC)
            db.session.commit()

            # List all organizations
            orgs = OrganizationService.list_organizations()

            # Should contain both orgs
            org_ids = {org.id for org in orgs}
            assert org1.id in org_ids
            assert org2.id in org_ids

            # Cleanup
            TestCreateOrganization._cleanup(org1)
            TestCreateOrganization._cleanup(org2)

    def test_returns_organizations_newest_first(self, app):
        """Test that list_organizations returns organizations ordered by created_at descending."""
        with app.app_context():
            org1, _ = OrganizationService.create_organization(
                name="Org 1",
                slug="org-1",
                admin_username="admin1",
                admin_email="admin1@test.example.com",
                admin_password="AdminPass123!",
            )
            org2, _ = OrganizationService.create_organization(
                name="Org 2",
                slug="org-2",
                admin_username="admin2",
                admin_email="admin2@test.example.com",
                admin_password="AdminPass123!",
            )

            orgs = OrganizationService.list_organizations()

            # org2 (created later) should come before org1 in the list
            org1_idx = None
            org2_idx = None
            for i, org in enumerate(orgs):
                if org.id == org1.id:
                    org1_idx = i
                if org.id == org2.id:
                    org2_idx = i

            assert org1_idx is not None and org2_idx is not None
            assert org2_idx < org1_idx, "org2 (created later) should come before org1"

            # Cleanup
            TestCreateOrganization._cleanup(org1)
            TestCreateOrganization._cleanup(org2)


class TestSoftDeleteOrganization:
    """Test cases for OrganizationDeletionService.soft_delete_organization."""

    def test_sets_deleted_at(self, app):
        """Test that soft_delete_organization sets deleted_at."""
        with app.app_context():
            org, _ = OrganizationService.create_organization(
                name="Test Org",
                slug="test-soft-delete",
                admin_username="admin",
                admin_email="admin@test.example.com",
                admin_password="AdminPass123!",
            )

            deleted_org = OrganizationDeletionService.soft_delete_organization(org.id)

            assert deleted_org.deleted_at is not None

            # Verify the database was updated
            org_from_db = db.session.get(Organization, org.id)
            assert org_from_db.deleted_at is not None

            # Cleanup
            TestCreateOrganization._cleanup(org)

    def test_rejects_already_deleted_organization(self, app):
        """Test that soft-deleting an already-deleted org raises ValidationError."""
        with app.app_context():
            org, _ = OrganizationService.create_organization(
                name="Test Org",
                slug="test-already-deleted",
                admin_username="admin",
                admin_email="admin@test.example.com",
                admin_password="AdminPass123!",
            )

            # First deletion succeeds
            OrganizationDeletionService.soft_delete_organization(org.id)

            # Second deletion should fail
            with pytest.raises(ValidationError) as exc_info:
                OrganizationDeletionService.soft_delete_organization(org.id)

            assert exc_info.value.error_code == "organization.already_deleted"

            # Cleanup
            TestCreateOrganization._cleanup(org)

    def test_raises_not_found_for_unknown_id(self, app):
        """Test that soft-deleting an unknown org raises NotFoundError."""
        with app.app_context():
            import uuid
            unknown_id = uuid.uuid4()

            with pytest.raises(NotFoundError) as exc_info:
                OrganizationDeletionService.soft_delete_organization(unknown_id)

            assert exc_info.value.error_code == "organization.not_found"


class TestRestoreOrganization:
    """Test cases for OrganizationDeletionService.restore_organization."""

    def test_clears_deleted_at(self, app):
        """Test that restore_organization clears deleted_at."""
        with app.app_context():
            org, _ = OrganizationService.create_organization(
                name="Test Org",
                slug="test-restore",
                admin_username="admin",
                admin_email="admin@test.example.com",
                admin_password="AdminPass123!",
            )

            # Soft-delete
            OrganizationDeletionService.soft_delete_organization(org.id)
            org_from_db = db.session.get(Organization, org.id)
            assert org_from_db.deleted_at is not None

            # Restore
            restored_org = OrganizationDeletionService.restore_organization(org.id)
            assert restored_org.deleted_at is None

            # Verify the database was updated
            org_from_db = db.session.get(Organization, org.id)
            assert org_from_db.deleted_at is None

            # Cleanup
            TestCreateOrganization._cleanup(org)

    def test_rejects_organization_that_is_not_deleted(self, app):
        """Test that restoring an active org raises ValidationError."""
        with app.app_context():
            org, _ = OrganizationService.create_organization(
                name="Test Org",
                slug="test-not-deleted",
                admin_username="admin",
                admin_email="admin@test.example.com",
                admin_password="AdminPass123!",
            )

            with pytest.raises(ValidationError) as exc_info:
                OrganizationDeletionService.restore_organization(org.id)

            assert exc_info.value.error_code == "organization.not_deleted"

            # Cleanup
            TestCreateOrganization._cleanup(org)

    def test_rejects_restore_past_30_day_window(self, app):
        """Test that restoring past the 30-day window raises ValidationError."""
        with app.app_context():
            org, _ = OrganizationService.create_organization(
                name="Test Org",
                slug="test-window-expired",
                admin_username="admin",
                admin_email="admin@test.example.com",
                admin_password="AdminPass123!",
            )

            # Soft-delete and backdate
            org.deleted_at = datetime.now(UTC) - timedelta(days=31)
            db.session.commit()

            with pytest.raises(ValidationError) as exc_info:
                OrganizationDeletionService.restore_organization(org.id)

            assert exc_info.value.error_code == "organization.restore_window_expired"

            # Cleanup
            TestCreateOrganization._cleanup(org)

    def test_raises_not_found_for_unknown_id(self, app):
        """Test that restoring an unknown org raises NotFoundError."""
        with app.app_context():
            import uuid
            unknown_id = uuid.uuid4()

            with pytest.raises(NotFoundError) as exc_info:
                OrganizationDeletionService.restore_organization(unknown_id)

            assert exc_info.value.error_code == "organization.not_found"

    def test_respects_configured_retention_days(self, app):
        """A shorter org_retention_days setting shrinks the restore window (AT-216)."""
        with app.app_context():
            AppSetting.set_int("org_retention_days", 5)
            org, _ = OrganizationService.create_organization(
                name="Test Org",
                slug="test-configured-window",
                admin_username="admin",
                admin_email="admin@test.example.com",
                admin_password="AdminPass123!",
            )

            # Soft-delete and backdate past the configured 5-day window,
            # but well within the old hardcoded 30-day default.
            org.deleted_at = datetime.now(UTC) - timedelta(days=6)
            db.session.commit()

            try:
                with pytest.raises(ValidationError) as exc_info:
                    OrganizationDeletionService.restore_organization(org.id)

                assert exc_info.value.error_code == "organization.restore_window_expired"
            finally:
                TestCreateOrganization._cleanup(org)
                AppSetting.set_int("org_retention_days", 30)


class TestDeleteOrganization:
    """Test cases for OrganizationDeletionService.delete_organization (the Super Admin's manual delete)."""

    def test_soft_deletes_a_regular_organization(self, app):
        """A regular org's manual delete still soft-deletes (30-day restore window)."""
        with app.app_context():
            org, _ = OrganizationService.create_organization(
                name="Test Org",
                slug="test-delete-regular",
                admin_username="admin",
                admin_email="admin@test.example.com",
                admin_password="AdminPass123!",
            )

            result = OrganizationDeletionService.delete_organization(org.id)

            assert result["deleted_at"] is not None
            org_from_db = db.session.get(Organization, org.id)
            assert org_from_db is not None
            assert org_from_db.deleted_at is not None

            TestCreateOrganization._cleanup(org)

    def test_hard_deletes_the_demo_org_immediately(self, app):
        """The demo org is hard-deleted immediately, not soft-deleted first.

        Manual Super-Admin deletion of the demo org must behave exactly
        like the 24h auto-expiry job (app/core/shared/jobs/demo_org_expiry.py)
        — there is nothing in disposable demo data worth a 30-day review
        window, and a soft-deleted demo org would keep occupying the
        singleton slot's partial-unique-index scope check in a confusing
        half-state.
        """
        with app.app_context():
            org, admin = OrganizationService.create_organization(
                name="Demo Organisation",
                slug="test-delete-demo",
                admin_username="demo-admin",
                admin_email="demo-admin@test.example.com",
                admin_password="AdminPass123!",
            )
            org.is_demo = True
            db.session.commit()
            org_id = org.id
            schema_name = org.schema_name

            result = OrganizationDeletionService.delete_organization(org_id)

            # Snapshot reflects the pre-delete state, not a soft-delete.
            assert result["name"] == "Demo Organisation"
            assert result["is_demo"] is True

            # The organization, its schema, and its admin user are all
            # genuinely gone — not merely soft-deleted.
            assert db.session.get(Organization, org_id) is None
            assert User.query.filter_by(organization_id=org_id).count() == 0

            engine = get_org_engine(org_id)
            with engine.connect() as conn:
                remaining = conn.execute(
                    text("SELECT COUNT(*) FROM information_schema.schemata WHERE schema_name = :schema"),
                    {"schema": schema_name},
                ).scalar()
                assert remaining == 0

    def test_raises_not_found_for_unknown_id(self, app):
        """Test that deleting an unknown org raises NotFoundError."""
        with app.app_context():
            import uuid
            unknown_id = uuid.uuid4()

            with pytest.raises(NotFoundError) as exc_info:
                OrganizationDeletionService.delete_organization(unknown_id)

            assert exc_info.value.error_code == "organization.not_found"


class TestHardDeleteOrganization:
    """Test cases for OrganizationDeletionService.hard_delete_organization."""

    def test_drops_schema_and_deletes_organization_and_users(self, app):
        """Test that hard_delete_organization drops the schema and deletes rows."""
        with app.app_context():
            org, _ = OrganizationService.create_organization(
                name="Test Org",
                slug="test-hard-delete",
                admin_username="admin",
                admin_email="admin@test.example.com",
                admin_password="AdminPass123!",
            )

            org_id = org.id
            schema_name = org.schema_name
            OrgFeatureFlag.set_override(XLSX_IMPORT_FLAG, org_id, True)

            # Verify schema exists before deletion
            engine = get_org_engine(org_id)
            with engine.connect() as conn:
                result = conn.execute(
                    text("SELECT COUNT(*) FROM information_schema.schemata WHERE schema_name = :schema"),
                    {"schema": schema_name}
                ).scalar()
                assert result > 0  # Schema exists

            # Hard-delete
            OrganizationDeletionService.hard_delete_organization(org_id)

            # Verify organization is gone
            assert db.session.get(Organization, org_id) is None

            # app_settings has no foreign key: the override must be deleted explicitly
            assert OrgFeatureFlag.overrides(XLSX_IMPORT_FLAG) == {}

            # Verify users are gone
            users = User.query.filter_by(organization_id=org_id).all()
            assert len(users) == 0

            # Verify schema is gone
            engine = get_org_engine(org_id)
            with engine.connect() as conn:
                result = conn.execute(
                    text("SELECT COUNT(*) FROM information_schema.schemata WHERE schema_name = :schema"),
                    {"schema": schema_name}
                ).scalar()
                assert result == 0  # Schema is gone

    @staticmethod
    def _schema_exists(org_id, schema_name):
        engine = get_org_engine(org_id)
        with engine.connect() as conn:
            return (
                conn.execute(
                    text(
                        "SELECT COUNT(*) FROM information_schema.schemata "
                        "WHERE schema_name = :schema"
                    ),
                    {"schema": schema_name},
                ).scalar()
                > 0
            )

    @staticmethod
    def _revoke(user_id, token_type):
        db.session.add(
            TokenBlacklist(
                jti=str(uuid.uuid4()),
                token_type=token_type,
                user_id=user_id,
                expires_at=datetime.now(UTC) + timedelta(hours=1),
            )
        )

    def test_deletes_organization_whose_users_have_revoked_tokens(self, app):
        """Revoked tokens reference the user; they must not block the hard delete.

        Regression: a demo admin who ever logged out (or was revoked) left a
        ``token_blacklist`` row behind, ``User`` deletion then raised a
        ForeignKeyViolation *after* the schema was already dropped, leaving a
        schema-less organization shell that was reused forever. Also checks
        the schema is really gone and that another organization is untouched.
        """
        with app.app_context():
            org, admin = OrganizationService.create_organization(
                name="Test Org",
                slug="test-hard-delete-tokens",
                admin_username="admin",
                admin_email="admin@test.example.com",
                admin_password="AdminPass123!",
            )
            other, other_admin = OrganizationService.create_organization(
                name="Other Org",
                slug="test-hard-delete-other",
                admin_username="other-admin",
                admin_email="other@test.example.com",
                admin_password="AdminPass123!",
            )
            org_id, schema_name, admin_id = org.id, org.schema_name, admin.id
            other_id, other_schema, other_admin_id = (
                other.id,
                other.schema_name,
                other_admin.id,
            )
            self._revoke(admin_id, "access")
            self._revoke(admin_id, "refresh")
            self._revoke(other_admin_id, "access")
            db.session.commit()

            OrganizationDeletionService.hard_delete_organization(org_id)

            assert db.session.get(Organization, org_id) is None
            assert User.query.filter_by(organization_id=org_id).count() == 0
            assert TokenBlacklist.query.filter_by(user_id=admin_id).count() == 0
            assert not self._schema_exists(org_id, schema_name)
            # the other organization, its user and its token are untouched
            assert db.session.get(Organization, other_id) is not None
            assert User.query.filter_by(organization_id=other_id).count() == 1
            assert TokenBlacklist.query.filter_by(user_id=other_admin_id).count() == 1
            assert self._schema_exists(other_id, other_schema)

            cleanup_org(db.session.get(Organization, other_id))

    def test_failed_schema_drop_keeps_organization_and_second_run_completes(self, app):
        """A failing DROP SCHEMA must not orphan the schema or the organization.

        The organization row is deleted last, so the expiry/retention jobs still
        find it and the repeat run finishes the deletion.
        """
        with app.app_context():
            org, admin = OrganizationService.create_organization(
                name="Test Org",
                slug="test-hard-delete-drop-fails",
                admin_username="admin",
                admin_email="admin@test.example.com",
                admin_password="AdminPass123!",
            )
            org_id, schema_name = org.id, org.schema_name

            with (
                patch(
                    "app.features.membership.organization.domain."
                    "organization_deletion_service.get_org_engine",
                    side_effect=RuntimeError("database unavailable"),
                ),
                pytest.raises(RuntimeError),
            ):
                OrganizationDeletionService.hard_delete_organization(org_id)

            # nothing was lost: the organization is still findable, the schema intact
            assert db.session.get(Organization, org_id) is not None
            assert self._schema_exists(org_id, schema_name)

            OrganizationDeletionService.hard_delete_organization(org_id)

            assert db.session.get(Organization, org_id) is None
            assert not self._schema_exists(org_id, schema_name)

    @staticmethod
    def _org_with_logo(app, monkeypatch, tmp_path, slug):
        """Create an organization with one stored logo; return (org, logo folder)."""
        monkeypatch.setattr(app, "instance_path", str(tmp_path))
        org, _ = OrganizationService.create_organization(
            name="Test Org",
            slug=slug,
            admin_username="admin",
            admin_email="admin@test.example.com",
            admin_password="AdminPass123!",
        )
        folder = tmp_path / "uploads" / "donator_logos" / f"org_{org.id}"
        folder.mkdir(parents=True)
        (folder / "1.png").write_bytes(b"\x89PNG")
        return org, folder

    def test_removes_logo_folder(self, app, monkeypatch, tmp_path):
        """The organization's logo folder is removed with it."""
        with app.app_context():
            org, folder = self._org_with_logo(app, monkeypatch, tmp_path, "test-delete-logos")

            OrganizationDeletionService.hard_delete_organization(org.id)

            assert not folder.exists()

    def test_failed_logo_removal_keeps_organization_and_second_run_completes(
        self, app, monkeypatch, tmp_path
    ):
        """If the files cannot be removed, organization and schema stay for the next run."""
        with app.app_context():
            org, folder = self._org_with_logo(app, monkeypatch, tmp_path, "test-logos-fail")
            org_id, schema_name = org.id, org.schema_name

            with (
                patch(
                    "app.features.membership.donator.domain.logo_cleanup.shutil.rmtree",
                    side_effect=PermissionError("read-only disk"),
                ),
                pytest.raises(PermissionError),
            ):
                OrganizationDeletionService.hard_delete_organization(org_id)

            assert db.session.get(Organization, org_id) is not None
            assert self._schema_exists(org_id, schema_name)

            OrganizationDeletionService.hard_delete_organization(org_id)

            assert db.session.get(Organization, org_id) is None
            assert not folder.exists()

    def test_is_idempotent_if_already_hard_deleted(self, app):
        """Test that calling hard_delete twice is a silent no-op."""
        with app.app_context():
            org, _ = OrganizationService.create_organization(
                name="Test Org",
                slug="test-idempotent",
                admin_username="admin",
                admin_email="admin@test.example.com",
                admin_password="AdminPass123!",
            )

            org_id = org.id

            # First deletion
            OrganizationDeletionService.hard_delete_organization(org_id)
            assert db.session.get(Organization, org_id) is None

            # Second deletion should not raise
            OrganizationDeletionService.hard_delete_organization(org_id)

            # Still gone
            assert db.session.get(Organization, org_id) is None


class TestFindOrganizationsPendingHardDelete:
    """Test cases for OrganizationDeletionService.find_organizations_pending_hard_delete."""

    def test_finds_organizations_past_30_days(self, app):
        """Test that find_organizations_pending_hard_delete returns orgs past the window."""
        with app.app_context():
            # Create an org and soft-delete it 31 days ago
            org, _ = OrganizationService.create_organization(
                name="Test Org",
                slug="test-pending-delete",
                admin_username="admin",
                admin_email="admin@test.example.com",
                admin_password="AdminPass123!",
            )

            org.deleted_at = datetime.now(UTC) - timedelta(days=31)
            db.session.commit()

            pending = OrganizationDeletionService.find_organizations_pending_hard_delete()

            org_ids = {org.id for org in pending}
            assert org.id in org_ids

            # Cleanup
            TestCreateOrganization._cleanup(org)

    def test_excludes_organizations_within_window(self, app):
        """Test that recent soft-deletes are not included."""
        with app.app_context():
            # Create an org and soft-delete it 5 days ago
            org, _ = OrganizationService.create_organization(
                name="Test Org",
                slug="test-within-window",
                admin_username="admin",
                admin_email="admin@test.example.com",
                admin_password="AdminPass123!",
            )

            org.deleted_at = datetime.now(UTC) - timedelta(days=5)
            db.session.commit()

            pending = OrganizationDeletionService.find_organizations_pending_hard_delete()

            org_ids = {org.id for org in pending}
            assert org.id not in org_ids

            # Cleanup
            TestCreateOrganization._cleanup(org)

    def test_excludes_active_organizations(self, app):
        """Test that active orgs are never included."""
        with app.app_context():
            org, _ = OrganizationService.create_organization(
                name="Test Org",
                slug="test-active-org",
                admin_username="admin",
                admin_email="admin@test.example.com",
                admin_password="AdminPass123!",
            )

            pending = OrganizationDeletionService.find_organizations_pending_hard_delete()

            org_ids = {org.id for org in pending}
            assert org.id not in org_ids

    def test_respects_configured_retention_days(self, app):
        """A shorter org_retention_days setting surfaces orgs sooner (AT-216)."""
        with app.app_context():
            AppSetting.set_int("org_retention_days", 5)
            org, _ = OrganizationService.create_organization(
                name="Test Org",
                slug="test-configured-pending",
                admin_username="admin",
                admin_email="admin@test.example.com",
                admin_password="AdminPass123!",
            )

            # Backdated 6 days — past the configured 5-day window, but well
            # within the old hardcoded 30-day default.
            org.deleted_at = datetime.now(UTC) - timedelta(days=6)
            db.session.commit()

            try:
                pending = OrganizationDeletionService.find_organizations_pending_hard_delete()
                org_ids = {org.id for org in pending}
                assert org.id in org_ids
            finally:
                TestCreateOrganization._cleanup(org)
                AppSetting.set_int("org_retention_days", 30)

            # Cleanup
            TestCreateOrganization._cleanup(org)


class TestIsSlugAvailable:
    """Test cases for OrganizationService.is_slug_available."""

    def test_available_slug_returns_true(self, app):
        """Test that a never-used slug is reported as available."""
        with app.app_context():
            assert OrganizationService.is_slug_available("totally-unused-slug") is True

    def test_taken_slug_returns_false(self, app):
        """Test that an existing organization's slug is reported as unavailable."""
        with app.app_context():
            org, _ = OrganizationService.create_organization(
                name="Test Verein e.V.",
                slug="taken-slug",
                admin_username="admin",
                admin_email="admin@test.example.com",
                admin_password="AdminPass123!",
            )

            assert OrganizationService.is_slug_available("taken-slug") is False

            TestCreateOrganization._cleanup(org)


class TestSetCurrency:
    """Test cases for OrganizationService.set_currency."""

    def test_sets_a_valid_currency(self, app):
        """A recognized ISO 4217 code is accepted and normalized to uppercase."""
        with app.app_context():
            org = Organization(name="Test Org", slug="test-org-set-currency")
            db.session.add(org)
            db.session.commit()
            try:
                updated = OrganizationService.set_currency(org.id, "chf")
                assert updated.currency == "CHF"
            finally:
                db.session.delete(org)
                db.session.commit()

    def test_rejects_an_unknown_currency_code(self, app):
        """An unrecognized code raises ValidationError with the right error_code."""
        with app.app_context():
            org = Organization(name="Test Org", slug="test-org-bad-currency")
            db.session.add(org)
            db.session.commit()
            try:
                with pytest.raises(ValidationError) as exc_info:
                    OrganizationService.set_currency(org.id, "XXX_NOT_REAL")
                assert exc_info.value.error_code == "organization.invalid_currency"
            finally:
                db.session.delete(org)
                db.session.commit()

    def test_raises_not_found_for_missing_organization(self, app):
        """A nonexistent organization_id raises NotFoundError."""
        with app.app_context():
            with pytest.raises(NotFoundError) as exc_info:
                OrganizationService.set_currency(uuid.uuid4(), "EUR")
            assert exc_info.value.error_code == "organization.not_found"
