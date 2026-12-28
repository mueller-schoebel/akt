"""Tests for provisioning and rotating the audit accounts (AT-310)."""

import pytest

from app import db
from app.features.audit_broker.domain.audit_personas import (
    AUDIT_ORG_SLUGS,
    CUSTOMER_PERSONA,
    SUPER_ADMIN_PERSONA,
)
from app.features.audit_broker.domain.audit_provisioning import (
    provision_audit_accounts,
    rotate_audit_passwords,
)
from app.features.audit_broker.domain.audit_test_utils import cleanup_audit_orgs
from app.features.membership.auth.domain.user_model import User
from app.features.membership.auth.domain.user_permission_model import UserPermission
from app.features.membership.customer_account.domain.models import (
    CustomerAccount,
    CustomerAccountOrgLink,
)
from app.features.membership.organization.domain.organization_model import Organization
from app.features.membership.super_admin.domain.super_admin_model import SuperAdmin


@pytest.fixture
def provisioned(app):
    """Provision without demo seeding (fast); drop the audit org schemas afterwards."""
    result = provision_audit_accounts(seed=False)
    yield result
    cleanup_audit_orgs()


def _users(slug):
    org = Organization.query.filter_by(slug=slug).one()
    return {u.username: u for u in User.query.filter_by(organization_id=org.id)}


def test_creates_two_audit_orgs_with_pwa_enabled(provisioned):
    assert sorted(provisioned.orgs_created) == sorted(AUDIT_ORG_SLUGS)
    orgs = Organization.query.filter(Organization.slug.in_(AUDIT_ORG_SLUGS)).all()
    assert len(orgs) == 2 and all(o.pwa_enabled and not o.is_demo for o in orgs)


def test_each_org_gets_organisator_admin_and_helfer_with_minimal_rights(provisioned):
    for slug in AUDIT_ORG_SLUGS:
        users = _users(slug)
        assert set(users) == {"audit-organisator", "audit-helfer"}
        assert users["audit-organisator"].role == "admin"
        helper = users["audit-helfer"]
        assert helper.role == "user" and helper.is_active
        grants = {p.feature for p in UserPermission.query.filter_by(user_id=helper.id)}
        assert grants == {"customers"}


def test_super_admin_and_customer_exist_and_customer_is_linked_to_org_a_only(provisioned):
    assert SuperAdmin.query.filter_by(username=SUPER_ADMIN_PERSONA.username).count() == 1
    account = CustomerAccount.query.filter_by(email=CUSTOMER_PERSONA.email).one()
    assert account.notify_on_win is False
    links = CustomerAccountOrgLink.query.filter_by(customer_account_id=account.id).all()
    org_a = Organization.query.filter_by(slug="audit-org-a").one()
    assert [link.organization_id for link in links] == [org_a.id]


def test_provision_is_idempotent_and_reactivates(provisioned):
    helper = _users("audit-org-a")["audit-helfer"]
    helper.is_active = False
    helper.role = "admin"
    db.session.commit()
    again = provision_audit_accounts(seed=False)
    assert again.orgs_created == [] and sorted(again.orgs_existing) == sorted(AUDIT_ORG_SLUGS)
    helper = _users("audit-org-a")["audit-helfer"]
    assert helper.is_active and helper.role == "user"
    assert CustomerAccountOrgLink.query.count() == 1
    assert SuperAdmin.query.filter_by(username=SUPER_ADMIN_PERSONA.username).count() == 1


def test_passwords_are_random_and_change_on_rotate(provisioned):
    before = {u.id: u.password_hash for u in User.query.all()}
    super_before = SuperAdmin.query.one().password_hash
    assert rotate_audit_passwords() == 2 * len(AUDIT_ORG_SLUGS) + 2
    assert all(before[u.id] != u.password_hash for u in User.query.all())
    assert SuperAdmin.query.one().password_hash != super_before


def test_provision_seeds_new_orgs_with_demo_data(app):
    from app.core.shared.db.org_engine import get_org_session
    from app.features.membership.customer.domain.models import Customer

    try:
        provision_audit_accounts(seed=True)
        org = Organization.query.filter_by(slug="audit-org-a").one()
        session = get_org_session(org.id)
        try:
            assert session.query(Customer).count() > 0
        finally:
            session.close()
    finally:
        cleanup_audit_orgs()


def test_foreign_org_with_audit_slug_is_never_taken_over(app):
    from app.core.shared.exceptions import ValidationError

    db.session.add(Organization(name="Foreign", slug="audit-org-a"))
    db.session.commit()
    with pytest.raises(ValidationError) as exc:
        provision_audit_accounts(seed=False)
    assert exc.value.error_code == "audit.org_unusable"


def test_rotate_neutralises_non_persona_users_in_audit_orgs(provisioned):
    org = Organization.query.filter_by(slug="audit-org-a").one()
    intruder = User(organization_id=org.id, username="backdoor", email="b@audit.example.org")
    intruder.set_password("Known-Password-1!")
    db.session.add(intruder)
    db.session.commit()
    rotate_audit_passwords()
    intruder = User.query.filter_by(username="backdoor").one()
    assert intruder.is_active is False
    assert not intruder.check_password("Known-Password-1!")


def test_persona_usernames_are_already_normalised():
    """Personas bypass UserService.create_user, so their names must pass its rules unchanged (PR #1009 review)."""
    from app.core.shared.utils.user_validation import validate_username
    from app.features.audit_broker.domain.audit_personas import USER_PERSONAS

    for persona in USER_PERSONAS:
        assert validate_username(persona.username) == persona.username
