"""An anonymized customer still carrying its portal id is never used again (#84)."""

from datetime import date

import pytest

from app import db
from app.core.shared.db.org_engine import dispose_org_engine, get_org_session
from app.core.shared.exceptions import RetryLaterError
from app.features.customer_portal.domain.contact_self_service import (
    ContactSelfServiceService,
)
from app.features.membership.customer.domain.customer_deletion import (
    delete_or_anonymize_customer,
)
from app.features.membership.customer.domain.models import Customer, WinningNumber
from app.features.membership.customer_account.domain.claim_service import (
    WinningNumberClaimService,
)
from app.features.membership.customer_account.domain.customer_account_deletion_service import (
    CustomerAccountDeletionService,
)
from app.features.membership.customer_account.domain.models import (
    CustomerAccount,
    CustomerAccountOrgLink,
)
from app.features.membership.customer_account.domain.services import (
    CustomerAccountService,
)
from app.features.membership.organization.domain.organization_model import Organization
from app.features.membership.organization.domain.retention_candidates import (
    ANONYMIZED_PLACEHOLDER,
)
from app.features.membership.organization.domain.retention_service import (
    RetentionService,
)
from app.features.tombola.draw.domain.draw_model import DrawResult

DRAWN, OPEN = 2024, 2025
SECRET = "11111111-2222-3333-4444-555555555555"


def _claim(org, account_id):
    session = get_org_session(org["id"])
    session.add(WinningNumber(number=8, year=OPEN, claim_secret=SECRET))
    session.commit()
    session.close()
    WinningNumberClaimService.claim_winning_number(account_id, org["slug"], SECRET, 8)


def _contact(org, account_id):
    ContactSelfServiceService.propose_contact(
        account_id, org["slug"], "Erika", "Muster", "Weg 1", "Ort", "12345"
    )


def _self_deletion(org, account_id, _customer_id):
    CustomerAccountDeletionService.delete_org_data(account_id, org["slug"])


def _admin_deletion(org, _account_id, customer_id):
    session = get_org_session(org["id"])
    try:
        delete_or_anonymize_customer(session, org["id"], customer_id)
    finally:
        session.close()


@pytest.fixture
def pending(request, app, test_organization):
    """Login and customer id after an anonymization answered ``release_pending``."""
    with app.app_context():
        account_id = CustomerAccountService.register(
            email="reuse84@example.com", password="SecurePass123!"
        ).id
        session = get_org_session(test_organization["id"])
        customer = Customer(first_name="Erika", last_name="Muster", portal_account_id=account_id)
        session.add(customer)
        session.flush()
        session.add(DrawResult(year=DRAWN))
        session.add(WinningNumber(customer_id=customer.id, number=5, year=DRAWN))
        customer_id = customer.id
        session.commit()
        session.close()
        broken = Organization(name="Ohne Schema", slug="ohne-schema-84")
        db.session.add_all(
            [
                broken,
                CustomerAccountOrgLink(
                    customer_account_id=account_id, organization_id=test_organization["id"]
                ),
            ]
        )
        db.session.commit()
        broken_id = broken.id
        with pytest.raises(RetryLaterError):
            request.param(test_organization, account_id, customer_id)
        db.session.delete(db.session.get(Organization, broken_id))
        db.session.commit()
        dispose_org_engine(broken_id)
        yield account_id, customer_id


@pytest.mark.parametrize("use", [_claim, _contact], ids=["claim", "contact"])
@pytest.mark.parametrize("pending", [_self_deletion, _admin_deletion], ids=["self", "admin"], indirect=True)
def test_new_use_gets_a_new_customer_and_survives_retention(test_organization, pending, use):
    """The anonymized row stays untouched; the retention run keeps the login in use."""
    account_id, old_id = pending
    org_id = test_organization["id"]

    use(test_organization, account_id)
    RetentionService.run_for_org(org_id, execute=True, today=date(2027, 6, 1))

    session = get_org_session(org_id)
    try:
        old = session.get(Customer, old_id)
        assert (old.first_name, old.portal_account_id) == (ANONYMIZED_PLACEHOLDER, None)
        assert old.pending_contact_change is None
        assert [n.number for n in session.query(WinningNumber).filter_by(customer_id=old_id)] == [5]
        new = session.query(Customer).filter_by(portal_account_id=account_id).one()
        assert new.id != old_id
        numbers = [n.number for n in session.query(WinningNumber).filter_by(customer_id=new.id)]
        assert numbers == ([8] if use is _claim else [])
        assert (new.pending_contact_change is None) == (use is _claim)
    finally:
        session.close()
    assert CustomerAccount.query.filter_by(id=account_id).count() == 1
    links = CustomerAccountOrgLink.query.filter_by(customer_account_id=account_id)
    assert [link.organization_id for link in links] == [org_id]
