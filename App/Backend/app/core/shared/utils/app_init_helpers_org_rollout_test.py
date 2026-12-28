"""Tests for the startup org-schema migration rollout loop."""

from unittest.mock import patch

from app import db
from app.core.shared.utils.app_init_helpers import migrate_all_org_schemas
from app.features.membership.organization.domain.organization_model import (
    Organization,
)


class TestMigrateAllOrgSchemas:
    """Test cases for migrate_all_org_schemas."""

    def test_calls_apply_org_migrations_for_every_organization(self, app):
        """Test that every existing Organization gets its schema migrated on startup."""
        with app.app_context():
            org1 = Organization(name="Org One", slug="org-one")
            org2 = Organization(name="Org Two", slug="org-two")
            db.session.add_all([org1, org2])
            db.session.commit()

            with patch(
                "app.core.shared.utils.app_init_helpers.apply_org_migrations"
            ) as mock_apply:
                migrate_all_org_schemas()

                called_org_ids = {call.args[0] for call in mock_apply.call_args_list}
                assert called_org_ids == {org1.id, org2.id}

    def test_does_nothing_when_no_organizations_exist(self, app):
        """Test that the rollout loop is a no-op when there are no organizations."""
        with (
            app.app_context(),
            patch(
                "app.core.shared.utils.app_init_helpers.apply_org_migrations"
            ) as mock_apply,
        ):
            migrate_all_org_schemas()

            mock_apply.assert_not_called()
