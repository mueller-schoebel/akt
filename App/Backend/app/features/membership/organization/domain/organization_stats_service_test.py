"""Tests for OrganizationStatsService — DSGVO-safe aggregate-only stats."""

from flask import g

from app import db
from app.core.shared.db.org_engine import get_org_session
from app.features.membership.auth.domain.user_model import User
from app.features.membership.customer.domain.services import CustomerService
from app.features.membership.donator.domain.services import DonatorService
from app.features.membership.organization.domain.organization_service import (
    OrganizationService,
)
from app.features.membership.organization.domain.organization_stats_service import (
    OrganizationStatsService,
)
from app.features.tombola.item.domain.item_service import ItemService


class TestGetStats:
    """Test cases for OrganizationStatsService.get_stats."""

    def test_returns_zero_counts_for_empty_new_org(self, app):
        """A freshly created org (via OrganizationService.create_organization) has 1 user (its admin), 0 items/donors/customers, 0.0 total value."""
        with app.app_context():
            org, admin = OrganizationService.create_organization(
                name="Empty Org",
                slug="empty-org",
                admin_username="admin",
                admin_email="admin@empty.example.com",
                admin_password="AdminPass123!",
            )

            stats = OrganizationStatsService.get_stats(org)

            # The org has exactly 1 user: the admin
            assert stats["user_count"] == 1
            # All other counts should be zero (org is empty)
            assert stats["item_count"] == 0
            assert stats["prize_units"] == 0
            assert stats["donor_count"] == 0
            assert stats["customer_count"] == 0
            assert stats["total_item_value"] == 0.0
            # No years in an empty org
            assert stats["years"] == []

            # Cleanup
            self._cleanup_org(org)

    def test_counts_reflect_real_data(self, app):
        """Create an org, seed a donator + 2 items + a customer directly into its schema (via get_org_session), assert get_stats() reflects the real counts and the correct summed item value."""
        with app.app_context():
            org, admin = OrganizationService.create_organization(
                name="Seeded Org",
                slug="seeded-org",
                admin_username="admin",
                admin_email="admin@seeded.example.com",
                admin_password="AdminPass123!",
            )

            # Write data directly into the org schema
            with app.test_request_context("/"):
                g.org_session = get_org_session(org.id)

                # Set current year for context
                year = 2026

                # Create a donator
                donator = DonatorService.create_donator(
                    name="Test Donator",
                    street="Test Street",
                    house_number="123",
                )

                # Create 2 items, both in year 2026
                ItemService.create_item(
                    name="Item 1",
                    quantity=2,
                    donator_id=donator.id,
                    year=year,
                    unit_price=10.50,
                    raffle_start_day=1,
                    raffle_end_day=24,
                    notes="First item",
                )

                ItemService.create_item(
                    name="Item 2",
                    quantity=3,
                    donator_id=donator.id,
                    year=year,
                    unit_price=20.00,
                    raffle_start_day=1,
                    raffle_end_day=24,
                    notes="Second item",
                )

                # Create a customer
                CustomerService.create_customer(
                    first_name="Test",
                    last_name="Customer",
                    email="customer@test.example.com",
                    phone="+1234567890",
                    street="Customer Street",
                    city="Test City",
                    postal_code="12345",
                    notes="Test customer",
                )

            # Now compute stats
            stats = OrganizationStatsService.get_stats(org)

            # User count: 1 admin + no other org-scoped users created
            assert stats["user_count"] == 1

            # Item counts
            assert stats["item_count"] == 2
            # Individual prizes: quantities 2 + 3
            assert stats["prize_units"] == 5
            assert stats["donor_count"] == 1
            assert stats["customer_count"] == 1

            # Total value: (10.50 * 2) + (20.00 * 3) = 21.0 + 60.0 = 81.0
            assert stats["total_item_value"] == 81.0

            # Years should contain 2026
            assert stats["years"] == [year]

            # Cleanup
            self._cleanup_org(org)

    def test_user_count_is_scoped_to_the_organization(self, app):
        """Create 2 orgs each with their own admin; assert org A's stats.user_count doesn't include org B's users."""
        with app.app_context():
            org_a, admin_a = OrganizationService.create_organization(
                name="Org A",
                slug="org-a",
                admin_username="admin-a",
                admin_email="admin-a@test.example.com",
                admin_password="AdminPass123!",
            )

            org_b, admin_b = OrganizationService.create_organization(
                name="Org B",
                slug="org-b",
                admin_username="admin-b",
                admin_email="admin-b@test.example.com",
                admin_password="AdminPass123!",
            )

            # Get stats for both orgs
            stats_a = OrganizationStatsService.get_stats(org_a)
            stats_b = OrganizationStatsService.get_stats(org_b)

            # Each org should have exactly 1 user (its own admin)
            assert stats_a["user_count"] == 1
            assert stats_b["user_count"] == 1

            # Verify no cross-contamination by checking org_a doesn't see org_b's admin
            org_a_users = User.query.filter_by(organization_id=org_a.id).all()
            org_b_users = User.query.filter_by(organization_id=org_b.id).all()
            assert len(org_a_users) == 1
            assert len(org_b_users) == 1
            assert org_a_users[0].id != org_b_users[0].id

            # Cleanup
            self._cleanup_org(org_a)
            self._cleanup_org(org_b)

    @staticmethod
    def _cleanup_org(org):
        """Drop a test org's schema, dispose its engine, and delete its row."""
        from sqlalchemy import text

        from app.core.shared.db.org_engine import dispose_org_engine, get_org_engine

        schema_name = org.schema_name
        engine = get_org_engine(org.id)
        with engine.connect() as conn:
            conn.execute(text(f"DROP SCHEMA IF EXISTS {schema_name} CASCADE"))
            conn.commit()
        dispose_org_engine(org.id)
        User.query.filter_by(organization_id=org.id).delete()
        db.session.delete(org)
        db.session.commit()
