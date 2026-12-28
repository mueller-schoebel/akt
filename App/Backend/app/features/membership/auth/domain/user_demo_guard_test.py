"""Tests for reject_if_demo_org (AT-152).

Over HTTP an org-admin token of a demo org is already refused by the
principal lookup, so the inner guard is exercised directly here.
"""

import pytest

from app import db
from app.core.shared.exceptions import PermissionError
from app.features.membership.auth.domain.user_demo_guard import reject_if_demo_org
from app.features.membership.organization.domain.organization_model import Organization


def test_demo_org_is_rejected_with_error_code(app, test_organization):
    with app.app_context():
        db.session.get(Organization, test_organization["id"]).is_demo = True
        db.session.commit()

        with pytest.raises(PermissionError) as excinfo:
            reject_if_demo_org(test_organization["id"])

    assert excinfo.value.error_code == "user.demo_org_restricted"


def test_regular_org_passes(app, test_organization):
    with app.app_context():
        reject_if_demo_org(test_organization["id"])


def test_unknown_org_passes(app):
    import uuid

    with app.app_context():
        reject_if_demo_org(uuid.uuid4())
