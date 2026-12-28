"""Self-deletion also deletes a login no organization uses any more (#84)."""

import logging
import uuid

import pytest
from sqlalchemy import text

from app import db
from app.core.shared.db.org_engine import (
    dispose_org_engine,
    get_org_engine,
    get_org_session,
)
from app.core.shared.db.org_migrations import apply_org_migrations
from app.features.membership.customer.domain.models import Customer, WinningNumber
from app.features.membership.customer_account.domain.customer_account_deletion_service import (
    CustomerAccountDeletionService,
)
from app.features.membership.customer_account.domain.models import (
    CustomerAccount,
    CustomerAccountOrgLink,
)
from app.features.membership.customer_account.domain.push_subscription_model import (
    PushSubscription,
)
from app.features.membership.customer_account.domain.services import (
    CustomerAccountService,
)
from app.features.membership.organization.domain.organization_model import Organization
from app.features.tombola.draw.domain.draw_model import DrawResult

DRAWN = 2024
EMAIL = "orphan84@example.com"


@pytest.fixture
def second_org(app, test_organization):
    """A second organization with its own provisioned schema."""
    with app.app_context():
        org = Organization(name="Zweiter Verein", slug="zweiter-verein-84", pwa_enabled=True)
        db.session.add(org)
        db.session.commit()
        apply_org_migrations(org.id)
        yield {"id": org.id, "slug": org.slug}
        schema = f"org_{str(org.id).replace('-', '_')}"
        with get_org_engine(org.id).connect() as conn:
            conn.execute(text(f"DROP SCHEMA IF EXISTS {schema} CASCADE"))
            conn.commit()
        dispose_org_engine(org.id)


def _register() -> uuid.UUID:
    """A login with a push subscription."""
    account_id = CustomerAccountService.register(email=EMAIL, password="SecurePass123!").id
    db.session.add(
        PushSubscription(
            customer_account_id=account_id,
            endpoint="https://push.example.com/84",
            p256dh="key",
            auth="auth",
        )
    )
    db.session.commit()
    return account_id


def _join(org, account_id, *, drawn=False, link=True) -> int:
    """A customer of the login in ``org``, optionally with a drawn-year number or no link row."""
    session = get_org_session(org["id"])
    try:
        customer = Customer(first_name="Erika", last_name="Muster", portal_account_id=account_id)
        session.add(customer)
        session.flush()
        if drawn:
            session.add_all(
                [
                    DrawResult(year=DRAWN),
                    WinningNumber(customer_id=customer.id, number=5, year=DRAWN),
                ]
            )
        customer_id = customer.id
        session.commit()
    finally:
        session.close()
    if link:
        db.session.add(
            CustomerAccountOrgLink(customer_account_id=account_id, organization_id=org["id"])
        )
        db.session.commit()
    return customer_id


def _exists(account_id) -> bool:
    return CustomerAccount.query.filter_by(id=account_id).count() == 1


def _push_count(account_id) -> int:
    return PushSubscription.query.filter_by(customer_account_id=account_id).count()


@pytest.mark.parametrize("drawn", [False, True], ids=["deleted", "anonymized"])
def test_last_organization_deletes_the_login(app, test_organization, drawn):
    """No other organization: login and push subscriptions go in both branches."""
    with app.app_context():
        account_id = _register()
        _join(test_organization, account_id, drawn=drawn)

        result = CustomerAccountDeletionService.delete_org_data(
            account_id, test_organization["slug"]
        )

        assert result == {"deleted": not drawn, "anonymized": drawn, "account_deleted": True}
        assert not _exists(account_id)
        assert _push_count(account_id) == 0


def test_login_goes_only_with_its_last_organization(app, test_organization, second_org):
    """Two organizations: kept after the first self-deletion, gone after the second."""
    with app.app_context():
        account_id = _register()
        _join(test_organization, account_id, drawn=True)
        _join(second_org, account_id)

        first = CustomerAccountDeletionService.delete_org_data(
            account_id, test_organization["slug"]
        )

        assert first["account_deleted"] is False
        assert _exists(account_id)
        assert _push_count(account_id) == 1

        second = CustomerAccountDeletionService.delete_org_data(account_id, second_org["slug"])

        assert second["account_deleted"] is True
        assert not _exists(account_id)


def test_customer_elsewhere_without_link_row_keeps_the_login(app, test_organization, second_org):
    """Contact self-service creates customers without a link row; they count too."""
    with app.app_context():
        account_id = _register()
        _join(test_organization, account_id)
        _join(second_org, account_id, link=False)

        result = CustomerAccountDeletionService.delete_org_data(
            account_id, test_organization["slug"]
        )

        assert result == {"deleted": True, "anonymized": False, "account_deleted": False}
        assert _exists(account_id)


def test_customer_here_without_link_row_deletes_the_login(app, test_organization):
    """The erased customer had no link row: the login is orphaned all the same."""
    with app.app_context():
        account_id = _register()
        _join(test_organization, account_id, link=False)

        result = CustomerAccountDeletionService.delete_org_data(
            account_id, test_organization["slug"]
        )

        assert result["account_deleted"] is True
        assert not _exists(account_id)


def test_nothing_here_keeps_a_login_used_elsewhere(app, test_organization, second_org):
    """No data in the called organization: another one's login is not touched."""
    with app.app_context():
        account_id = _register()
        _join(second_org, account_id)

        result = CustomerAccountDeletionService.delete_org_data(
            account_id, test_organization["slug"]
        )

        assert result == {"deleted": False, "anonymized": False, "account_deleted": False}
        assert _exists(account_id)
        assert CustomerAccountOrgLink.query.filter_by(customer_account_id=account_id).count() == 1


@pytest.mark.parametrize("drawn", [False, True], ids=["deleted", "anonymized"])
def test_audit_entry_has_no_personal_data(app, test_organization, caplog, drawn):
    """The audit line names ids only, never name or email."""
    with app.app_context(), caplog.at_level(logging.INFO, logger="retention.audit"):
        account_id = _register()
        customer_id = _join(test_organization, account_id, drawn=drawn)

        CustomerAccountDeletionService.delete_org_data(account_id, test_organization["slug"])

    records = [r for r in caplog.records if r.name == "retention.audit"]
    released = [r for r in records if hasattr(r, "deleted_account_ids")]
    assert [r.deleted_account_ids for r in released] == [[str(account_id)]]
    assert released[0].customer_id == customer_id
    assert released[0].portal_links_removed == 1
    logged = " ".join(str(vars(r)) for r in records)
    for personal in (EMAIL, "Erika", "Muster"):
        assert personal not in logged
