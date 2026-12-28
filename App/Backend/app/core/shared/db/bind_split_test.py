"""Tests proving business models are on a separate SQLAlchemy bind/metadata."""

from app import db
from app.features.membership.auth.domain.user_model import User
from app.features.tombola.item.domain.item_model import Item


class TestBindSplit:
    """Test cases proving the org bind separates business models from shared-schema models."""

    def test_business_model_uses_org_bind(self, app):
        """Test that a business model is assigned to the org bind."""
        with app.app_context():
            assert Item.__bind_key__ == "org"

    def test_shared_model_uses_default_bind(self, app):
        """Test that a shared-schema model has no bind_key override (default bind)."""
        with app.app_context():
            assert getattr(User, "__bind_key__", None) is None

    def test_org_metadata_contains_only_business_tables(self, app):
        """Test that db.metadatas['org'] contains exactly the business tables.

        Includes the 10 tables named in the AT-149 Plan B Task 1 brief, plus
        ``delivery_methods`` (omitted from that brief's model list, but
        year-scoped like the rest and so on the same org bind/metadata), plus
        ``demo_calendar_override`` (HAP-26, the per-org demo calendar-clock
        override), plus ``notification_log`` (HAP-28, marks a calendar day
        as already push-notified).
        """
        with app.app_context():
            org_tables = set(db.metadatas["org"].tables.keys())

            expected = {
                "items",
                "item_block_assignments",
                "blocks",
                "customer",
                "winning_number",
                "donators",
                "draw_result",
                "draw_assignments",
                "year_metadata",
                "delivery_methods",
                "demo_calendar_override",
                "notification_log",
            }

            assert org_tables == expected

    def test_default_metadata_excludes_business_tables(self, app):
        """Test that the default (shared-schema) metadata does not contain business tables."""
        with app.app_context():
            default_tables = set(db.metadatas[None].tables.keys())

            assert "items" not in default_tables
            assert "user" in default_tables
            assert "organizations" in default_tables
