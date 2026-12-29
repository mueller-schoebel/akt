"""Claim and contact self-service hold the login against a concurrent deletion (#84)."""

import uuid

import pytest
from sqlalchemy import event, text
from sqlalchemy.exc import IntegrityError, OperationalError

from app import db
from app.core.shared.db.org_engine import get_org_session
from app.core.shared.exceptions import LockTimeoutError, NotFoundError
from app.features.customer_portal.domain.contact_self_service import (
    ContactSelfServiceService,
)
from app.features.membership.customer.domain.models import Customer, WinningNumber
from app.features.membership.customer_account.domain.account_lock import ensure_org_link
from app.features.membership.customer_account.domain.claim_service import (
    WinningNumberClaimService,
)
from app.features.membership.customer_account.domain.customer_account_deletion_service import (
    CustomerAccountDeletionService,
)
from app.features.membership.customer_account.domain.services import (
    CustomerAccountService,
)

SECRET = "11111111-2222-3333-4444-555555555555"
FOR_UPDATE = text("SELECT id FROM customer_account WHERE id = :id FOR UPDATE NOWAIT")


def _claim(org, account_id):
    session = get_org_session(org["id"])
    session.add(WinningNumber(number=7, year=2026, claim_secret=SECRET))
    session.commit()
    session.close()
    WinningNumberClaimService.claim_winning_number(account_id, org["slug"], SECRET, 7)


def _contact(org, account_id):
    ContactSelfServiceService.propose_contact(
        account_id, org["slug"], "Erika", "Muster", "Weg 1", "Ort", "12345"
    )


def _customers(org) -> int:
    session = get_org_session(org["id"])
    try:
        return session.query(Customer).count()
    finally:
        session.close()


@pytest.fixture(params=[_claim, _contact], ids=["claim", "contact"])
def join(request, app):
    """One way a login gets a customer in an organization."""
    with app.app_context():
        yield request.param


@pytest.fixture
def account_id(join):
    """A registered login."""
    return CustomerAccountService.register(
        email="lock84@example.com", password="SecurePass123!"
    ).id


def test_login_is_locked_while_the_customer_is_created(join, account_id, test_organization):
    """A deletion cannot lock the login while the new customer is uncommitted."""
    blocked = []

    def try_to_lock(*_args):
        with db.engine.connect() as conn:
            try:
                conn.execute(FOR_UPDATE, {"id": account_id})
            except OperationalError:
                blocked.append(True)
            else:
                blocked.append(False)

    event.listen(Customer, "after_insert", try_to_lock)
    try:
        join(test_organization, account_id)
    finally:
        event.remove(Customer, "after_insert", try_to_lock)

    assert blocked == [True]
    with db.engine.connect() as conn:  # released afterwards
        assert conn.execute(FOR_UPDATE, {"id": account_id}).scalar() is not None


def test_deleted_login_gets_no_customer(join, test_organization):
    """A token outliving its login creates nothing."""
    with pytest.raises(NotFoundError) as exc_info:
        join(test_organization, uuid.uuid4())

    assert exc_info.value.error_code == "customer_account.not_found"
    assert _customers(test_organization) == 0


def test_login_being_deleted_is_a_retryable_conflict(app, join, account_id, test_organization):
    """The wait for a running deletion is bounded."""
    before = app.config.get("DB_LOCK_TIMEOUT_MS")
    app.config["DB_LOCK_TIMEOUT_MS"] = 100
    try:
        with db.engine.connect() as conn:
            conn.execute(FOR_UPDATE, {"id": account_id})
            with pytest.raises(LockTimeoutError) as exc_info:
                join(test_organization, account_id)
    finally:
        app.config["DB_LOCK_TIMEOUT_MS"] = before

    assert exc_info.value.error_code == "customer_account.busy"
    assert _customers(test_organization) == 0


def test_deleting_the_whole_account_waits_for_its_users(app):
    """``delete_account`` takes the same lock (#159)."""
    with app.app_context():
        account_id = CustomerAccountService.register(
            email="whole84@example.com", password="SecurePass123!"
        ).id
        before = app.config.get("DB_LOCK_TIMEOUT_MS")
        app.config["DB_LOCK_TIMEOUT_MS"] = 100
        try:
            with db.engine.connect() as conn:
                conn.execute(
                    text("SELECT id FROM customer_account WHERE id = :id FOR KEY SHARE"),
                    {"id": account_id},
                )
                with pytest.raises(LockTimeoutError):
                    CustomerAccountDeletionService.delete_account(account_id)
        finally:
            app.config["DB_LOCK_TIMEOUT_MS"] = before
            db.session.rollback()

        CustomerAccountDeletionService.delete_account(account_id)


def test_missing_login_is_not_taken_for_a_duplicate_link(app, test_organization):
    """Only an existing link is ignored; a foreign-key violation is an error."""
    with app.app_context():
        with pytest.raises(IntegrityError):
            ensure_org_link(uuid.uuid4(), test_organization["id"])
        db.session.rollback()
