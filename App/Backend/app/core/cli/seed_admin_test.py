"""Tests for scripts/seed.py's admin-seeding helper (AT-62).

``seed_admin()`` must never fall back to a credential hardcoded in source —
it has to come from the ``ADMIN_PASSWORD`` environment variable, mirroring
how ``app_init_helpers.seed_default_admin`` already behaves.
"""

import pytest
from click import ClickException

from app import db
from app.features.membership.organization.domain.organization_model import (
    Organization,
)
from scripts.seed import seed_admin


def test_seed_admin_requires_admin_password_env_var(app, monkeypatch, test_organization):
    """Refuses to create the admin user if ADMIN_PASSWORD isn't set."""
    monkeypatch.delenv("ADMIN_PASSWORD", raising=False)

    with app.app_context(), pytest.raises(ClickException, match="ADMIN_PASSWORD"):
        organization = db.session.get(Organization, test_organization["id"])
        seed_admin(organization)


def test_seed_admin_uses_admin_password_env_var(app, monkeypatch, test_organization):
    """Creates the admin user with the password from ADMIN_PASSWORD, not a hardcoded one."""
    monkeypatch.setenv("ADMIN_PASSWORD", "Test-Only-Pw123!")

    with app.app_context():
        organization = db.session.get(Organization, test_organization["id"])
        admin = seed_admin(organization)

        assert admin.check_password("Test-Only-Pw123!")
        assert not admin.check_password("Other-Pw456!")
