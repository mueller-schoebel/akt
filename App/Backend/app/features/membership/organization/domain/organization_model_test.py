"""Tests for the Organization model."""

from datetime import UTC, datetime

import pytest
from sqlalchemy.exc import IntegrityError

from app import db
from app.features.membership.organization.domain.organization_model import (
    Organization,
)


class TestOrganizationModel:
    """Test cases for Organization model."""

    def test_create_organization(self, app):
        """Test creating a new organization."""
        with app.app_context():
            org = Organization(name="Test Verein e.V.", slug="test-verein")
            db.session.add(org)
            db.session.commit()

            assert org.id is not None
            assert org.name == "Test Verein e.V."
            assert org.created_at is not None

    def test_schema_name_derived_from_id(self, app):
        """Test that schema_name is derived from the organization's UUID."""
        with app.app_context():
            org = Organization(name="Test Verein e.V.", slug="test-verein")
            db.session.add(org)
            db.session.commit()

            assert org.schema_name == f"org_{str(org.id).replace('-', '_')}"
            assert "-" not in org.schema_name

    def test_get_or_create_default_creates_when_empty(self, app):
        """Test get_or_create_default creates a default org when none exists."""
        with app.app_context():
            assert Organization.query.count() == 0

            org = Organization.get_or_create_default()

            assert org.id is not None
            assert org.name == "Default Organization"
            assert Organization.query.count() == 1
            # HAP-49: this seeded org backs the E2E/local-dev flows
            # (app_e2e.py, seed_default_admin) and must work out of the
            # box, not need a manual Super-Admin PWA opt-in.
            assert org.pwa_enabled is True

    def test_get_or_create_default_reuses_existing(self, app):
        """Test get_or_create_default reuses an existing org instead of duplicating."""
        with app.app_context():
            first = Organization.get_or_create_default()
            second = Organization.get_or_create_default()

            assert first.id == second.id
            assert Organization.query.count() == 1

    def test_to_dict(self, app):
        """Test organization serialization to dictionary."""
        with app.app_context():
            org = Organization(name="Test Verein e.V.", slug="test-verein")
            db.session.add(org)
            db.session.commit()

            data = org.to_dict()

            assert data["id"] == str(org.id)
            assert data["name"] == "Test Verein e.V."
            assert data["slug"] == "test-verein"
            assert "created_at" in data

    def test_to_dict_created_at_is_utc_aware(self, app):
        """Test that to_dict()'s created_at ISO string carries a UTC offset.

        created_at is stored as a naive DateTime column but always holds a
        UTC value; Postgres round-trips it without tzinfo. Without an
        explicit UTC offset, a JS `new Date(...)` on the frontend would
        misparse the string as local time (a real bug found during AT-152's
        review — see Organization.to_dict()'s docstring).
        """
        with app.app_context():
            org = Organization(name="Test Verein e.V.", slug="test-verein-tz")
            db.session.add(org)
            db.session.commit()

            data = org.to_dict()

            assert data["created_at"].endswith("+00:00") or data[
                "created_at"
            ].endswith("Z")

    def test_repr(self, app):
        """Test organization string representation."""
        with app.app_context():
            org = Organization(name="Test Verein e.V.", slug="test-verein")

            assert "Test Verein e.V." in repr(org)

    def test_slug_is_required(self, app):
        """Test that creating an organization without a slug fails."""
        from sqlalchemy.exc import IntegrityError

        with app.app_context():
            org = Organization(name="Test Verein e.V.")
            db.session.add(org)

            with pytest.raises(IntegrityError):
                db.session.commit()

    def test_slug_must_be_unique(self, app):
        """Test that two organizations cannot share the same slug."""
        from sqlalchemy.exc import IntegrityError

        with app.app_context():
            org1 = Organization(name="Verein A", slug="shared-slug")
            db.session.add(org1)
            db.session.commit()

            org2 = Organization(name="Verein B", slug="shared-slug")
            db.session.add(org2)

            with pytest.raises(IntegrityError):
                db.session.commit()

    def test_get_or_create_default_sets_slug(self, app):
        """Test that the default organization gets a stable, known slug."""
        with app.app_context():
            org = Organization.get_or_create_default()

            assert org.slug == "default"


class TestOrganizationSoftDelete:
    """Test cases for Organization.deleted_at."""

    def test_deleted_at_defaults_to_none(self, app):
        """Test that a freshly created organization is not soft-deleted."""
        with app.app_context():
            org = Organization(name="Test", slug="test-soft-delete-default")
            db.session.add(org)
            db.session.commit()

            assert org.deleted_at is None

            db.session.delete(org)
            db.session.commit()

    def test_to_dict_includes_deleted_at(self, app):
        """Test that to_dict() exposes deleted_at (None when active)."""
        with app.app_context():
            org = Organization(name="Test", slug="test-soft-delete-to-dict")
            db.session.add(org)
            db.session.commit()

            assert "deleted_at" in org.to_dict()
            assert org.to_dict()["deleted_at"] is None

            db.session.delete(org)
            db.session.commit()


class TestOrganizationIsDemo:
    """Test cases for Organization.is_demo."""

    def test_is_demo_defaults_to_false(self, app):
        """Test that a freshly created organization is not a demo org by default."""
        with app.app_context():
            org = Organization(name="Test", slug="test-is-demo-default")
            db.session.add(org)
            db.session.commit()

            assert org.is_demo is False

            db.session.delete(org)
            db.session.commit()

    def test_to_dict_includes_is_demo(self, app):
        """Test that to_dict() exposes is_demo."""
        with app.app_context():
            org = Organization(name="Test", slug="test-is-demo-to-dict")
            db.session.add(org)
            db.session.commit()

            assert org.to_dict()["is_demo"] is False

            db.session.delete(org)
            db.session.commit()


class TestOrganizationPwaEnabled:
    """Test cases for Organization.pwa_enabled (HAP-49)."""

    def test_pwa_enabled_defaults_to_false(self, app):
        """Test that a freshly created organization has the PWA disabled by default (opt-in rollout)."""
        with app.app_context():
            org = Organization(name="Test", slug="test-pwa-enabled-default")
            db.session.add(org)
            db.session.commit()

            assert org.pwa_enabled is False

            db.session.delete(org)
            db.session.commit()

    def test_to_dict_includes_pwa_enabled(self, app):
        """Test that to_dict() exposes pwa_enabled."""
        with app.app_context():
            org = Organization(name="Test", slug="test-pwa-enabled-to-dict")
            db.session.add(org)
            db.session.commit()

            assert org.to_dict()["pwa_enabled"] is False

            db.session.delete(org)
            db.session.commit()


class TestOrganizationCurrency:
    """Test cases for Organization.currency."""

    def test_defaults_to_eur(self, app):
        """A newly created Organization defaults to EUR."""
        with app.app_context():
            org = Organization(name="Test Org", slug="test-org-currency-default")
            db.session.add(org)
            db.session.commit()
            try:
                assert org.currency == "EUR"
                assert org.to_dict()["currency"] == "EUR"
            finally:
                db.session.delete(org)
                db.session.commit()


class TestOnlyOneActiveDemoOrgPartialUniqueIndex:
    """Concrete proof that the partial unique index enforces a singleton demo org.

    Backs §2 of ``Docs/documentation/specs/platform/demo-org.md``: at most one
    *active* (``deleted_at IS NULL``) demo organization may exist at a
    time. This is enforced at the database level via
    ``ix_one_active_demo_org`` (a partial unique index on ``is_demo``
    filtered to ``is_demo = true AND deleted_at IS NULL``), not just in
    application logic — these tests exercise that constraint against a
    real Postgres database rather than trusting the SQL is correct.
    """

    def test_partial_unique_index_enforces_singleton_demo_org(self, app):
        """Full proof: a second active demo org fails; soft-deleting the
        first frees the slot for a third to be created successfully.
        """
        with app.app_context():
            first = Organization(name="Demo 1", slug="test-demo-idx-first", is_demo=True)
            db.session.add(first)
            db.session.commit()

            # A second concurrent active demo org must fail at commit time —
            # the partial unique index rejects it, not application logic.
            second = Organization(
                name="Demo 2", slug="test-demo-idx-second", is_demo=True
            )
            db.session.add(second)
            with pytest.raises(IntegrityError):
                db.session.commit()
            db.session.rollback()

            # Soft-deleting the first demo org frees the singleton slot
            # immediately (the index is scoped to deleted_at IS NULL).
            first.deleted_at = datetime.now(UTC)
            db.session.commit()

            third = Organization(
                name="Demo 3", slug="test-demo-idx-third", is_demo=True
            )
            db.session.add(third)
            db.session.commit()

            assert third.id is not None
            assert third.is_demo is True

            db.session.delete(first)
            db.session.delete(third)
            db.session.commit()
