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
from app.core.shared.exceptions import RetryLaterError
from app.features.membership.customer.domain.customer_deletion import (
    delete_or_anonymize_customer,
)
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
from app.features.membership.organization.domain.retention_portal import (
    release_portal_accounts,
)
from app.features.tombola.draw.domain.draw_model import DrawResult

DRAWN = 2024
EMAIL = "orphan84@example.com"
RELEASE = (
    "app.features.membership.customer_account.domain."
    "portal_account_release.release_portal_accounts"
)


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


@pytest.fixture
def unreadable_org(app, test_organization):
    """An organization whose schema does not exist (yet); returns its id."""
    with app.app_context():
        org = Organization(name="Ohne Schema", slug="ohne-schema-84")
        db.session.add(org)
        db.session.commit()
        yield org.id
        dispose_org_engine(org.id)


def _links(account_id) -> int:
    return CustomerAccountOrgLink.query.filter_by(customer_account_id=account_id).count()


def _portal_id(org, customer_id):
    session = get_org_session(org["id"])
    try:
        customer = session.get(Customer, customer_id)
        return customer and customer.portal_account_id
    finally:
        session.close()


@pytest.mark.parametrize("link", [True, False], ids=["link", "no-link"])
@pytest.mark.parametrize("drawn", [False, True], ids=["deleted", "anonymized"])
def test_unreadable_schema_is_retryable(app, test_organization, unreadable_org, drawn, link):
    """Schema not checkable: retryable error, link kept; the retry deletes the login."""
    slug = test_organization["slug"]
    account_id = _register()
    customer_id = _join(test_organization, account_id, drawn=drawn, link=link)

    with pytest.raises(RetryLaterError) as exc_info:
        CustomerAccountDeletionService.delete_org_data(account_id, slug)

    assert exc_info.value.error_code == "customer_account.release_pending"
    assert _exists(account_id)
    assert _links(account_id) == 1
    assert _portal_id(test_organization, customer_id) == (account_id if drawn else None)

    apply_org_migrations(unreadable_org)
    try:
        result = CustomerAccountDeletionService.delete_org_data(account_id, slug)
    finally:
        with get_org_engine(unreadable_org).connect() as conn:
            schema = f"org_{str(unreadable_org).replace('-', '_')}"
            conn.execute(text(f"DROP SCHEMA IF EXISTS {schema} CASCADE"))
            conn.commit()

    assert result["account_deleted"] is True
    assert not _exists(account_id)
    assert _portal_id(test_organization, customer_id) is None


def test_admin_anonymization_keeps_the_link_if_unverifiable(
    app, test_organization, unreadable_org
):
    """The admin path shares the rule: error, link and portal id stay for a retry."""
    account_id = _register()
    customer_id = _join(test_organization, account_id, drawn=True)
    session = get_org_session(test_organization["id"])
    try:
        with pytest.raises(RetryLaterError):
            delete_or_anonymize_customer(session, test_organization["id"], customer_id)
    finally:
        session.close()

    assert _exists(account_id)
    assert _links(account_id) == 1
    assert _portal_id(test_organization, customer_id) == account_id


def test_new_customer_in_the_same_org_keeps_login_and_link(app, test_organization):
    """A customer created here after the erasure still needs the login (own schema check)."""
    with app.app_context():
        account_id = _register()
        _join(test_organization, account_id)

        released = release_portal_accounts(test_organization["id"], [account_id])
        db.session.commit()

        assert (released.links_removed, released.deleted_account_ids) == (0, [])
        assert _exists(account_id)
        assert _links(account_id) == 1


def test_release_runs_before_the_portal_id_is_cleared(app, test_organization, mocker):
    """Anonymize branch: a failed release leaves ``portal_account_id`` as retry anchor."""
    with app.app_context():
        account_id = _register()
        customer_id = _join(test_organization, account_id, drawn=True)
        mocker.patch(RELEASE, side_effect=RuntimeError("down"))

        with pytest.raises(RuntimeError):
            CustomerAccountDeletionService.delete_org_data(account_id, test_organization["slug"])

        assert _portal_id(test_organization, customer_id) == account_id


def test_already_deleted_account_is_reported_as_deleted(app, test_organization):
    """``account_deleted`` states whether the login still exists, not who deleted it."""
    with app.app_context():
        result = CustomerAccountDeletionService.delete_org_data(
            uuid.uuid4(), test_organization["slug"]
        )

        assert result == {"deleted": False, "anonymized": False, "account_deleted": True}
