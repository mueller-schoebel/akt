"""Tests for seed_demo_data against a real, freshly-provisioned org schema.

Exercises the extracted, org-session-aware sample-data seeding (AT-152 Task
3) end-to-end: a real Organization is created via
``OrganizationService.create_organization``, its dedicated schema is fresh
and empty, and ``seed_demo_data`` is called against a real
``get_org_session`` bound to that schema — not a mock.
"""

from sqlalchemy import text

from app import db
from app.core.shared.db.org_engine import (
    dispose_org_engine,
    get_org_engine,
    get_org_session,
)
from app.features.membership.auth.domain.user_model import User
from app.features.membership.customer.domain.models import Customer, WinningNumber
from app.features.membership.donator.domain.models import Donator
from app.features.membership.organization.domain.demo_seed_data import seed_demo_data
from app.features.membership.organization.domain.organization_service import (
    OrganizationService,
)
from app.features.tombola.draw.domain.draw_assignment_model import DrawAssignment
from app.features.tombola.draw.domain.draw_model import DrawResult
from app.features.tombola.item.domain.block_model import Block
from app.features.tombola.item.domain.item_block_assignment_model import (
    ItemBlockAssignment,
)
from app.features.tombola.item.domain.item_model import Item
from app.features.tombola.year.domain.year_metadata_model import YearMetadata


class TestSeedDemoData:
    """Test cases for seed_demo_data(session, year)."""

    def test_seeds_expected_counts(self, app):
        """Seeding a fresh org schema produces the exact documented counts."""
        with app.app_context():
            org, _admin = OrganizationService.create_organization(
                name="Seed Data Test Org",
                slug="seed-data-test-org",
                admin_username="admin",
                admin_email="admin@seed-data-test.example.com",
                admin_password="AdminPass123!",
            )

            with app.test_request_context("/"):
                org_session = get_org_session(org.id)
                try:
                    seed_demo_data(org_session, 2025)

                    assert org_session.query(YearMetadata).count() == 1
                    assert org_session.query(Donator).count() == 10
                    assert org_session.query(Item).count() == 20
                    assert org_session.query(Block).count() == 3
                    assert org_session.query(Customer).count() == 30
                    # NOTE: scripts/seed.py's original hardcoded
                    # numbers_per_customer distribution sums to 96, not the
                    # 100 its own comments/console output claim — a
                    # pre-existing off-by-4 inconsistency in the sample data
                    # that predates this extraction (verified by summing the
                    # untouched list). Preserved as-is per this task's
                    # explicit instruction not to regenerate/trim content;
                    # asserting the real, preserved count here rather than
                    # the aspirational "100" documented elsewhere.
                    assert org_session.query(WinningNumber).count() == 96
                finally:
                    org_session.close()

            self._cleanup(org)

    def test_referential_integrity_holds(self, app):
        """Items reference real donators, block assignments reference real items/blocks, winning numbers reference real customers."""
        with app.app_context():
            org, _admin = OrganizationService.create_organization(
                name="Seed Integrity Test Org",
                slug="seed-integrity-test-org",
                admin_username="admin",
                admin_email="admin@seed-integrity-test.example.com",
                admin_password="AdminPass123!",
            )

            with app.test_request_context("/"):
                org_session = get_org_session(org.id)
                try:
                    seed_demo_data(org_session, 2025)

                    donator_ids = {d.id for d in org_session.query(Donator).all()}
                    items = org_session.query(Item).all()
                    item_ids = {i.id for i in items}
                    blocks = org_session.query(Block).all()
                    block_ids = {b.id for b in blocks}
                    assignments = org_session.query(ItemBlockAssignment).all()
                    customers = org_session.query(Customer).all()
                    customer_ids = {c.id for c in customers}
                    winning_numbers = org_session.query(WinningNumber).all()

                    assert len(items) > 0
                    for item in items:
                        assert item.donator_id in donator_ids

                    assert len(assignments) > 0
                    for assignment in assignments:
                        assert assignment.item_id in item_ids
                        assert assignment.block_id in block_ids

                    assert len(winning_numbers) > 0
                    for winning_number in winning_numbers:
                        assert winning_number.customer_id in customer_ids
                finally:
                    org_session.close()

            self._cleanup(org)

    def test_seeds_a_completed_draw(self, app):
        """The demo org shows draw results out of the box, not just pre-draw items/customers (AT-177)."""
        with app.app_context():
            org, _admin = OrganizationService.create_organization(
                name="Seed Draw Test Org",
                slug="seed-draw-test-org",
                admin_username="admin",
                admin_email="admin@seed-draw-test.example.com",
                admin_password="AdminPass123!",
            )

            with app.test_request_context("/"):
                org_session = get_org_session(org.id)
                try:
                    seed_demo_data(org_session, 2025)

                    draw_result = org_session.query(DrawResult).one()
                    assert draw_result.year == 2025
                    assert draw_result.total_items == 20
                    assert draw_result.total_assigned > 0

                    assignments = org_session.query(DrawAssignment).all()
                    assert len(assignments) == draw_result.total_assigned
                    item_ids = {i.id for i in org_session.query(Item).all()}
                    for assignment in assignments:
                        assert assignment.draw_result_id == draw_result.id
                        assert assignment.item_id in item_ids
                finally:
                    org_session.close()

            self._cleanup(org)

    def test_uses_the_provided_year(self, app):
        """The year passed to seed_demo_data is reflected in items/winning numbers/year metadata."""
        with app.app_context():
            org, _admin = OrganizationService.create_organization(
                name="Seed Year Test Org",
                slug="seed-year-test-org",
                admin_username="admin",
                admin_email="admin@seed-year-test.example.com",
                admin_password="AdminPass123!",
            )

            with app.test_request_context("/"):
                org_session = get_org_session(org.id)
                try:
                    seed_demo_data(org_session, 2030)

                    year_metadata = org_session.query(YearMetadata).first()
                    assert year_metadata.year == 2030

                    items = org_session.query(Item).all()
                    assert all(item.year == 2030 for item in items)

                    winning_numbers = org_session.query(WinningNumber).all()
                    assert all(wn.year == 2030 for wn in winning_numbers)
                finally:
                    org_session.close()

            self._cleanup(org)

    @staticmethod
    def _cleanup(org):
        """Drop a test org's schema, dispose its engine, and delete its row."""
        schema_name = org.schema_name
        engine = get_org_engine(org.id)
        with engine.connect() as conn:
            conn.execute(text(f"DROP SCHEMA IF EXISTS {schema_name} CASCADE"))
            conn.commit()
        dispose_org_engine(org.id)
        User.query.filter_by(organization_id=org.id).delete()
        db.session.delete(org)
        db.session.commit()
