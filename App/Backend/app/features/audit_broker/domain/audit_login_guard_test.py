"""Password logins into audit accounts are refused (AT-310 review finding 1)."""

import pytest

from app import db
from app.features.audit_broker.domain.audit_personas import (
    CUSTOMER_PERSONA,
    SUPER_ADMIN_PERSONA,
    is_audit_login_identity,
    is_reserved_audit_slug,
)
from app.features.audit_broker.domain.audit_provisioning import provision_audit_accounts
from app.features.audit_broker.domain.audit_test_utils import cleanup_audit_orgs
from app.features.membership.auth.domain.user_model import User
from app.features.membership.customer_account.domain.models import CustomerAccount
from app.features.membership.super_admin.domain.super_admin_model import SuperAdmin

KNOWN = "Known-Password-123!"


@pytest.fixture
def known_passwords(app):
    """Provisioned audit accounts whose passwords an attacker has set to KNOWN."""
    provision_audit_accounts(seed=False)
    for account in [*User.query.all(), *SuperAdmin.query.all(), *CustomerAccount.query.all()]:
        account.set_password(KNOWN)
    db.session.commit()
    yield
    cleanup_audit_orgs()


@pytest.mark.parametrize(
    "payload",
    [
        {"username": "audit-organisator", "password": KNOWN, "org_slug": "audit-org-a"},
        {"username": "audit-helfer", "password": KNOWN, "org_slug": "audit-org-b"},
        {"username": SUPER_ADMIN_PERSONA.username, "password": KNOWN},
        {"username": SUPER_ADMIN_PERSONA.email.upper(), "password": KNOWN},
    ],
)
def test_staff_password_login_is_refused(client, known_passwords, payload):
    resp = client.post("/api/auth/login", json=payload)
    assert resp.status_code == 401 and resp.get_json()["error_code"] == "auth.invalid_credentials"


def test_customer_password_login_is_refused(client, known_passwords):
    resp = client.post(
        "/api/public/customer-portal/account/login",
        json={"email": CUSTOMER_PERSONA.email, "password": KNOWN},
    )
    assert resp.status_code == 401
    assert resp.get_json()["error_code"] == "customer_account.invalid_credentials"


def test_renamed_customer_audit_account_is_still_refused(client, known_passwords):
    """Rename case: the e-mail is no longer an audit identity, but the account still is (#1002 review)."""
    account = CustomerAccount.query.filter_by(email=CUSTOMER_PERSONA.email).one()
    account.email = "renamed-audit@example.com"
    db.session.commit()

    resp = client.post(
        "/api/public/customer-portal/account/login",
        json={"email": "renamed-audit@example.com", "password": KNOWN},
    )
    assert resp.status_code == 401
    assert resp.get_json()["error_code"] == "customer_account.invalid_credentials"


def test_other_logins_still_work(client, admin_user, test_organization):
    resp = client.post(
        "/api/auth/login",
        json={"username": admin_user["username"], "password": "AdminPass123!", "org_slug": test_organization["slug"]},
    )
    assert resp.status_code == 200


def test_identity_rules():
    assert is_reserved_audit_slug("Audit-Org-C") and not is_reserved_audit_slug("auditorium")
    assert is_audit_login_identity("anyone", "audit-anything")
    assert not is_audit_login_identity("audit-superadmin", "real-org")
    assert is_audit_login_identity(CUSTOMER_PERSONA.email, customer=True)
    assert not is_audit_login_identity("someone@example.com", customer=True)


def test_reserved_slugs_cannot_be_created_or_reported_free(app):
    from app.core.shared.exceptions import ValidationError
    from app.features.membership.organization.domain.organization_service import (
        OrganizationService,
    )

    assert OrganizationService.is_slug_available("audit-org-x") is False
    with pytest.raises(ValidationError) as exc:
        OrganizationService.create_organization("X", "audit-org-x", "a", "a@x.example.com", "Pw-12345678!")
    assert exc.value.error_code == "organization.slug_reserved"


# --- Resolved-principal check (AT-310 re-review finding 2) ------------------
# Renaming an audit account must not turn it into a password-login account.


def test_renamed_audit_super_admin_cannot_log_in(client, known_passwords):
    admin = SuperAdmin.query.filter_by(username=SUPER_ADMIN_PERSONA.username).one()
    admin.username, admin.email = "renamed-admin", "renamed-admin@example.com"
    db.session.commit()
    for name in ("renamed-admin", "renamed-admin@example.com"):
        resp = client.post("/api/auth/login", json={"username": name, "password": KNOWN})
        assert resp.status_code == 401 and resp.get_json()["error_code"] == "auth.invalid_credentials"


def test_user_in_renamed_audit_org_cannot_log_in(client, known_passwords):
    from app.features.membership.organization.domain.organization_model import (
        Organization,
    )

    org = Organization.query.filter_by(slug="audit-org-a").one()
    org.slug = "renamed-org"
    db.session.commit()
    try:
        resp = client.post(
            "/api/auth/login",
            json={"username": "audit-organisator", "password": KNOWN, "org_slug": "renamed-org"},
        )
        assert resp.status_code == 401 and resp.get_json()["error_code"] == "auth.invalid_credentials"
    finally:
        org.slug = "audit-org-a"
        db.session.commit()


def test_renamed_audit_customer_cannot_log_in(client, known_passwords):
    account = CustomerAccount.query.filter_by(email=CUSTOMER_PERSONA.email).one()
    account.email = "renamed-kunde@example.com"
    db.session.commit()
    resp = client.post(
        "/api/public/customer-portal/account/login",
        json={"email": "renamed-kunde@example.com", "password": KNOWN},
    )
    assert resp.status_code == 401
    assert resp.get_json()["error_code"] == "customer_account.invalid_credentials"
