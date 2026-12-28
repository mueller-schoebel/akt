"""Shared fixtures for the audit broker tests (AT-310)."""

import pytest

from app.core.cli.env_accounts_guard import TEST_DB_MARKER
from app.features.audit_broker.domain import audit_window
from app.features.audit_broker.domain.audit_provisioning import provision_audit_accounts
from app.features.audit_broker.domain.audit_test_utils import (
    cleanup_audit_orgs,
    patch_marker,
)

BROKER_KEY_HEADER = "X-Audit-Broker-Key"


@pytest.fixture
def broker(app, monkeypatch):
    """Marked test DB, provisioned audit accounts, installed key, window open incl. super admin."""
    patch_marker(monkeypatch, TEST_DB_MARKER)
    provision_audit_accounts(seed=False)
    key = audit_window.generate_broker_key()
    audit_window.open_window(60, allow_super_admin=True)
    yield key
    cleanup_audit_orgs()


@pytest.fixture
def get_token(client, broker):
    """Return a function fetching an audit access token for (persona, org_slug)."""

    def fetch(persona="organisator", org_slug="audit-org-a"):
        resp = client.post(
            "/api/audit/token",
            json={"persona": persona, "org_slug": org_slug},
            headers={BROKER_KEY_HEADER: broker},
        )
        assert resp.status_code == 200, resp.get_json()
        return resp.get_json()["access_token"]

    return fetch
