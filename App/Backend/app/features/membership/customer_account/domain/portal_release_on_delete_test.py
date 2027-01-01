"""Admin hard delete (#156) and whole-account deletion (#159) leave no portal remains."""

import logging
import uuid
from contextlib import contextmanager
from datetime import UTC, datetime

import pytest
from sqlalchemy import event, text

from app import db
from app.core.shared.db.org_engine import (
    dispose_org_engine,
    get_org_engine,
    get_org_session,
)
from app.core.shared.db.org_migrations import apply_org_migrations
from app.core.shared.exceptions import LockTimeoutError, RetryLaterError
from app.features.membership.customer.domain.customer_deletion import (
    delete_or_anonymize_customer,
)
from app.features.membership.customer.domain.models import Customer, WinningNumber
from app.features.membership.customer_account.domain.account_lock import ensure_org_link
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

EMAIL = "release156@example.com"
OPEN_YEAR = 2025


def _drop_schema(org_id):
    schema = f"org_{str(org_id).replace('-', '_')}"
    with get_org_engine(org_id).connect() as conn:
        conn.execute(text(f"DROP SCHEMA IF EXISTS {schema} CASCADE"))
        conn.commit()
    dispose_org_engine(org_id)


@pytest.fixture
def org_id(app, test_organization):
    """The test organization's id, inside an app context."""
    with app.app_context():
        yield test_organization["id"]


@pytest.fixture
def unreadable_org(org_id):
    """A second organization whose schema does not exist yet."""
    org = Organization(name="Zweiter Verein", slug="zweiter-verein-156")
    db.session.add(org)
    db.session.commit()
    second_id = org.id
    yield second_id
    _drop_schema(second_id)


@pytest.fixture
def second_org(unreadable_org):
    """A second organization with a provisioned schema."""
    apply_org_migrations(unreadable_org)
    return unreadable_org


@pytest.fixture
def account_id(org_id):
    """A login with a push subscription."""
    new_id = CustomerAccountService.register(email=EMAIL, password="SecurePass123!").id
    db.session.add(
        PushSubscription(
            customer_account_id=new_id,
            endpoint="https://push.example.com/156",
            p256dh="key",
            auth="auth",
        )
    )
    db.session.commit()
    return new_id


@contextmanager
def _org(org_id):
    session = get_org_session(org_id)
    try:
        yield session
    finally:
        session.close()


def _join(org_id, account_id, *, link=True) -> int:
    """A customer with one undrawn number, optionally with an org link."""
    with _org(org_id) as session:
        customer = Customer(first_name="Erika", last_name="Muster", portal_account_id=account_id)
        session.add(customer)
        session.flush()
        customer_id = customer.id
        session.add(WinningNumber(customer_id=customer_id, number=5 + customer_id, year=OPEN_YEAR))
        session.commit()
    if link:
        ensure_org_link(account_id, org_id)
        db.session.commit()
    return customer_id


def _admin_delete(org_id, customer_id):
    with _org(org_id) as session:
        return delete_or_anonymize_customer(session, org_id, customer_id)


def _portal_state(account_id) -> tuple[int, int, int]:
    """Number of logins, org links and push subscriptions."""
    db.session.rollback()
    return (
        CustomerAccount.query.filter_by(id=account_id).count(),
        CustomerAccountOrgLink.query.filter_by(customer_account_id=account_id).count(),
        PushSubscription.query.filter_by(customer_account_id=account_id).count(),
    )


def _customer_state(org_id, customer_id):
    """(portal id, count of numbers) of a customer, None if deleted."""
    with _org(org_id) as session:
        customer = session.get(Customer, customer_id)
        if customer is None:
            return None
        numbers = session.query(WinningNumber).filter_by(customer_id=customer_id).count()
        return customer.portal_account_id, numbers


@contextmanager
def _login_in_use(app, account_id):
    """Another request holds the login; waits are short."""
    before = app.config.get("DB_LOCK_TIMEOUT_MS")
    app.config["DB_LOCK_TIMEOUT_MS"] = 100
    try:
        with db.engine.connect() as conn:
            conn.execute(
                text("SELECT id FROM customer_account WHERE id = :id FOR KEY SHARE"),
                {"id": account_id},
            )
            yield
    finally:
        app.config["DB_LOCK_TIMEOUT_MS"] = before


class TestAdminHardDelete:
    """``delete_or_anonymize_customer`` for a customer without a drawn year (#156)."""

    @pytest.mark.parametrize("link", [True, False], ids=["link", "no-link"])
    def test_releases_link_and_login(self, org_id, account_id, link):
        """Last organization: customer, link, login and push subscription go."""
        customer_id = _join(org_id, account_id, link=link)

        assert _admin_delete(org_id, customer_id) == "deleted"

        assert _customer_state(org_id, customer_id) is None
        assert _portal_state(account_id) == (0, 0, 0)

    @pytest.mark.parametrize("link", [True, False], ids=["link", "no-link"])
    def test_keeps_a_login_used_elsewhere(self, org_id, second_org, account_id, link):
        """Another organization's customer keeps the login, with or without link row."""
        customer_id = _join(org_id, account_id)
        other_id = _join(second_org, account_id, link=link)

        assert _admin_delete(org_id, customer_id) == "deleted"

        assert _portal_state(account_id) == (1, int(link), 1)
        assert _customer_state(second_org, other_id) == (account_id, 1)

    def test_unreadable_schema_changes_nothing_and_is_retryable(
        self, org_id, unreadable_org, account_id
    ):
        """The customer row stays, since only it lets the admin repeat the delete."""
        customer_id = _join(org_id, account_id)

        with pytest.raises(RetryLaterError) as exc_info:
            _admin_delete(org_id, customer_id)

        assert exc_info.value.error_code == "customer_account.release_pending"
        assert _customer_state(org_id, customer_id) == (account_id, 1)
        assert _portal_state(account_id) == (1, 1, 1)

        apply_org_migrations(unreadable_org)
        assert _admin_delete(org_id, customer_id) == "deleted"
        assert _customer_state(org_id, customer_id) is None
        assert _portal_state(account_id) == (0, 0, 0)

    def test_failed_customer_commit_is_retryable(self, org_id, account_id):
        """The release is committed first; a repeated delete removes the customer."""
        customer_id = _join(org_id, account_id)

        def fail(_session):
            raise RuntimeError("down")

        with _org(org_id) as session:
            event.listen(session, "before_commit", fail)
            with pytest.raises(RuntimeError):
                delete_or_anonymize_customer(session, org_id, customer_id)

        assert _customer_state(org_id, customer_id) == (account_id, 1)
        assert _admin_delete(org_id, customer_id) == "deleted"
        assert _customer_state(org_id, customer_id) is None
        assert _portal_state(account_id) == (0, 0, 0)

    def test_login_in_use_is_a_bounded_conflict(self, app, org_id, account_id):
        """A claim holding the login makes the delete fail without any change."""
        customer_id = _join(org_id, account_id)

        with _login_in_use(app, account_id), pytest.raises(LockTimeoutError) as exc_info:
            _admin_delete(org_id, customer_id)

        assert exc_info.value.error_code == "customer_account.busy"
        assert _customer_state(org_id, customer_id) == (account_id, 1)
        assert _portal_state(account_id) == (1, 1, 1)

    def test_customer_without_login_needs_no_other_schema(self, org_id, unreadable_org):
        """No portal id: deleted although another schema cannot be read."""
        customer_id = _join(org_id, None, link=False)

        assert _admin_delete(org_id, customer_id) == "deleted"
        assert _customer_state(org_id, customer_id) is None

    def test_audit_entry_has_no_personal_data(self, org_id, account_id, caplog):
        """The audit line names ids only."""
        customer_id = _join(org_id, account_id)

        with caplog.at_level(logging.INFO, logger="retention.audit"):
            _admin_delete(org_id, customer_id)

        records = [r for r in caplog.records if r.name == "retention.audit"]
        assert [r.deleted_account_ids for r in records] == [[str(account_id)]]
        assert records[0].customer_id == customer_id
        logged = " ".join(str(vars(r)) for r in records)
        for personal in (EMAIL, "Erika", "Muster"):
            assert personal not in logged


class TestDeleteWholeAccount:
    """``delete_account`` unlinks customers in every organization (#159)."""

    @pytest.mark.parametrize("soft_deleted", [False, True], ids=["active", "soft-deleted"])
    def test_unlinks_customer_without_link_row(
        self, org_id, second_org, account_id, soft_deleted
    ):
        """No customer keeps a dead portal id, not even in a restorable organization."""
        linked = _join(org_id, account_id)
        unlinked = _join(second_org, account_id, link=False)
        if soft_deleted:
            db.session.get(Organization, second_org).deleted_at = datetime.now(UTC)
            db.session.commit()

        CustomerAccountDeletionService.delete_account(account_id)

        assert _customer_state(org_id, linked) == (None, 1)
        assert _customer_state(second_org, unlinked) == (None, 1)
        assert _portal_state(account_id) == (0, 0, 0)

    def test_unreadable_schema_changes_nothing_and_is_retryable(
        self, org_id, unreadable_org, account_id
    ):
        """Unknown customers may exist there: nothing changes until it can be read."""
        customer_id = _join(org_id, account_id)

        with pytest.raises(RetryLaterError) as exc_info:
            CustomerAccountDeletionService.delete_account(account_id)

        assert exc_info.value.error_code == "customer_account.deletion_pending"
        assert _customer_state(org_id, customer_id) == (account_id, 1)
        assert _portal_state(account_id) == (1, 1, 1)

        apply_org_migrations(unreadable_org)
        CustomerAccountDeletionService.delete_account(account_id)
        assert _customer_state(org_id, customer_id) == (None, 1)
        assert _portal_state(account_id) == (0, 0, 0)

    def test_other_logins_stay_linked(self, org_id, account_id):
        """Only the calling login's customer is unlinked."""
        _join(org_id, account_id)
        stranger = uuid.uuid4()
        other = _join(org_id, stranger, link=False)

        CustomerAccountDeletionService.delete_account(account_id)

        assert _customer_state(org_id, other) == (stranger, 1)

    def test_login_is_free_again_after_a_failure(self, org_id, unreadable_org, account_id):
        """The exclusive lock does not outlive the failed call."""
        with pytest.raises(RetryLaterError):
            CustomerAccountDeletionService.delete_account(account_id)

        with db.engine.connect() as conn:
            statement = text("SELECT id FROM customer_account WHERE id = :id FOR UPDATE NOWAIT")
            assert conn.execute(statement, {"id": account_id}).scalar() == account_id
