"""Portal-account handling of the retention run (#861).

Covers the shared-schema side: org link, customer account, push
subscriptions, across one and several organizations, plus recovery of an
interrupted run.
"""

from datetime import UTC, date, datetime
from unittest.mock import patch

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
from app.features.membership.customer_account.domain.models import (
    CustomerAccount,
    CustomerAccountOrgLink,
)
from app.features.membership.customer_account.domain.push_subscription_model import (
    PushSubscription,
)
from app.features.membership.donator.domain.models import Donator
from app.features.membership.organization.domain import (
    retention_execution,
    retention_portal,
)
from app.features.membership.organization.domain.organization_model import Organization
from app.features.membership.organization.domain.retention_candidates import (
    ANONYMIZED_PLACEHOLDER,
)
from app.features.membership.organization.domain.retention_service import (
    RetentionService,
)
from app.features.tombola.draw.domain.draw_assignment_model import DrawAssignment
from app.features.tombola.draw.domain.draw_model import DrawResult
from app.features.tombola.item.domain.item_model import Item

TODAY = date(2027, 6, 1)
OLD = datetime(2015, 1, 1, tzinfo=UTC).replace(tzinfo=None)


@pytest.fixture
def org_id(app, test_organization):
    """The test organization's id inside an app context."""
    with app.app_context():
        yield test_organization["id"]


@pytest.fixture
def second_org_id(org_id):
    """A second organization with its own provisioned schema."""
    org = Organization(name="Zweiter Verein", slug="zweiter-verein", pwa_enabled=True)
    db.session.add(org)
    db.session.commit()
    apply_org_migrations(org.id)
    yield org.id
    schema = f"org_{str(org.id).replace('-', '_')}"
    with get_org_engine(org.id).connect() as conn:
        conn.execute(text(f"DROP SCHEMA IF EXISTS {schema} CASCADE"))
        conn.commit()
    dispose_org_engine(org.id)


def _account(email="kunde@example.org"):
    """A portal account with one push subscription."""
    account = CustomerAccount()
    account.email, account.first_name, account.last_name = email, "Erika", "Muster"
    account.set_password("geheim-12345")
    db.session.add(account)
    db.session.flush()
    db.session.add(
        PushSubscription(
            customer_account_id=account.id,
            endpoint=f"https://push.example/{email}",
            p256dh="key",
            auth="auth",
            user_agent="Firefox",
        )
    )
    db.session.commit()
    return account.id


def _linked_customer(org, account_id, updated_at=OLD, link=True):
    """A customer of `org` linked to the account (plus the org link row)."""
    session = get_org_session(org)
    customer = Customer(
        first_name="Erika",
        last_name="Muster",
        email="kunde@example.org",
        portal_account_id=account_id,
        updated_at=updated_at,
    )
    session.add(customer)
    session.commit()
    cid = customer.id
    session.close()
    if link:
        db.session.add(
            CustomerAccountOrgLink(customer_account_id=account_id, organization_id=org)
        )
        db.session.commit()
    return cid


def _customer(org, cid):
    session = get_org_session(org)
    try:
        customer = session.get(Customer, cid)
        assert customer is not None
        return customer.first_name, customer.portal_account_id
    finally:
        session.close()


def _links(account_id):
    return {
        link.organization_id
        for link in CustomerAccountOrgLink.query.filter_by(
            customer_account_id=account_id
        )
    }


def _push_count(account_id):
    return PushSubscription.query.filter_by(customer_account_id=account_id).count()


class TestSingleOrgAccount:
    """An account used only by the anonymized organization."""

    def test_execute_deletes_link_account_and_push(self, org_id):
        """Link, account and push subscriptions are gone; customer is unlinked."""
        account_id = _account()
        cid = _linked_customer(org_id, account_id)

        result = RetentionService.run_for_org(org_id, execute=True, today=TODAY)

        assert (result.portal_links_removed, result.portal_accounts_deleted) == (1, 1)
        assert db.session.get(CustomerAccount, account_id) is None
        assert _links(account_id) == set() and _push_count(account_id) == 0
        assert _customer(org_id, cid) == (ANONYMIZED_PLACEHOLDER, None)

    def test_account_without_any_link_is_deleted(self, org_id):
        """No org link at all (e.g. contact self-service) also counts as orphaned."""
        account_id = _account()
        _linked_customer(org_id, account_id, link=False)

        result = RetentionService.run_for_org(org_id, execute=True, today=TODAY)

        assert (result.portal_links_removed, result.portal_accounts_deleted) == (0, 1)
        assert db.session.get(CustomerAccount, account_id) is None

    def test_dry_run_leaves_portal_tables_alone(self, org_id):
        """Without --execute nothing changes, but the would-be counts are reported."""
        account_id = _account()
        cid = _linked_customer(org_id, account_id)

        result = RetentionService.run_for_org(org_id, today=TODAY)

        assert (result.customers, result.portal_links_removed) == (1, 1)
        assert result.portal_accounts_deleted == 1
        assert db.session.get(CustomerAccount, account_id) is not None
        assert _links(account_id) == {org_id} and _push_count(account_id) == 1
        assert _customer(org_id, cid) == ("Erika", account_id)


class TestMultiOrgAccount:
    """An account that also belongs to another organization."""

    @pytest.mark.parametrize(("execute", "logged"), [(False, 0), (True, 1)])
    def test_kept_account_is_logged_only_by_an_executed_run(
        self, org_id, second_org_id, execute, logged
    ):
        """A dry run reports counts only, no account id."""
        account_id = _account()
        _linked_customer(org_id, account_id)
        _linked_customer(second_org_id, account_id, link=False)

        with patch.object(retention_portal.audit_logger, "info") as info:
            result = RetentionService.run_for_org(org_id, execute=execute, today=TODAY)

        assert result.portal_accounts_deleted == 0
        kept = [c for c in info.call_args_list if "account kept" in c.args[0]]
        assert len(kept) == logged

    def test_dry_run_count_of_accounts_is_a_lower_bound(self, org_id, second_org_id):
        """Due in both organizations: each dry run sees the other one, the real run deletes."""
        account_id = _account()
        _linked_customer(org_id, account_id)
        _linked_customer(second_org_id, account_id)

        preview = RetentionService.run_all(today=TODAY)
        executed = RetentionService.run_all(execute=True, today=TODAY)

        assert sum(r.portal_accounts_deleted for r in preview) == 0
        assert sum(r.portal_accounts_deleted for r in executed) == 1
        assert [sum(r.portal_links_removed for r in runs) for runs in (preview, executed)] == [2, 2]
        assert db.session.get(CustomerAccount, account_id) is None

    def test_only_own_link_removed_account_kept(self, org_id, second_org_id):
        """Org A's link goes; the account, its push subscriptions and org B stay."""
        account_id = _account()
        cid_a = _linked_customer(org_id, account_id)
        cid_b = _linked_customer(second_org_id, account_id)

        result = RetentionService.run_for_org(org_id, execute=True, today=TODAY)

        assert (result.portal_links_removed, result.portal_accounts_deleted) == (1, 0)
        account = db.session.get(CustomerAccount, account_id)
        assert account is not None and account.email == "kunde@example.org"
        assert _links(account_id) == {second_org_id} and _push_count(account_id) == 1
        assert _customer(org_id, cid_a) == (ANONYMIZED_PLACEHOLDER, None)
        # Org-schema isolation: org B's customer is untouched.
        assert _customer(second_org_id, cid_b) == ("Erika", account_id)

    def test_last_org_run_deletes_account(self, org_id, second_org_id):
        """When org B anonymizes too, the now orphaned account is deleted."""
        account_id = _account()
        _linked_customer(org_id, account_id)
        _linked_customer(second_org_id, account_id)

        RetentionService.run_for_org(org_id, execute=True, today=TODAY)
        result = RetentionService.run_for_org(second_org_id, execute=True, today=TODAY)

        assert (result.portal_links_removed, result.portal_accounts_deleted) == (1, 1)
        assert db.session.get(CustomerAccount, account_id) is None
        assert _push_count(account_id) == 0

    def test_self_service_customer_in_other_org_keeps_account(
        self, org_id, second_org_id
    ):
        """No link row in org B, but a customer there points to the account."""
        account_id = _account()
        _linked_customer(org_id, account_id)
        cid_b = _linked_customer(
            second_org_id, account_id, updated_at=datetime(2027, 5, 1), link=False
        )

        result = RetentionService.run_for_org(org_id, execute=True, today=TODAY)

        assert (result.portal_links_removed, result.portal_accounts_deleted) == (1, 0)
        assert db.session.get(CustomerAccount, account_id) is not None
        assert _push_count(account_id) == 1
        assert _customer(second_org_id, cid_b) == ("Erika", account_id)

    def test_uncheckable_org_schema_keeps_account(self, org_id):
        """Schema not checkable: account, link and portal id stay; the next run finishes (#84)."""
        broken = Organization(name="Ohne Schema", slug="ohne-schema")
        db.session.add(broken)
        db.session.commit()
        account_id = _account()
        cid = _linked_customer(org_id, account_id)
        try:
            result = RetentionService.run_for_org(org_id, execute=True, today=TODAY)
        finally:
            dispose_org_engine(broken.id)

        assert (result.portal_links_removed, result.portal_accounts_deleted) == (0, 0)
        assert db.session.get(CustomerAccount, account_id) is not None
        assert _links(account_id) == {org_id}
        assert _customer(org_id, cid) == (ANONYMIZED_PLACEHOLDER, account_id)

        db.session.delete(broken)
        db.session.commit()
        again = RetentionService.run_for_org(org_id, execute=True, today=TODAY)

        assert (again.portal_links_removed, again.portal_accounts_deleted) == (1, 1)
        assert _customer(org_id, cid) == (ANONYMIZED_PLACEHOLDER, None)


class TestRecovery:
    """Idempotency and healing of an interrupted run."""

    def test_second_run_changes_nothing(self, org_id):
        """A repeated run finds no customers and touches no portal rows."""
        account_id = _account()
        _linked_customer(org_id, account_id)
        RetentionService.run_for_org(org_id, execute=True, today=TODAY)

        again = RetentionService.run_for_org(org_id, execute=True, today=TODAY)

        assert (
            again.customers,
            again.portal_links_removed,
            again.portal_accounts_deleted,
        ) == (
            0,
            0,
            0,
        )

    def test_interrupted_run_is_finished_next_time(self, org_id, monkeypatch):
        """If the shared-schema step fails, the next run releases the account."""
        account_id = _account()
        cid = _linked_customer(org_id, account_id)

        def boom(*_args, **_kwargs):
            raise RuntimeError("shared schema down")

        monkeypatch.setattr(
            "app.features.membership.organization.domain.retention_execution."
            "release_portal_accounts",
            boom,
        )
        with (
            patch.object(retention_execution.audit_logger, "info") as info,
            pytest.raises(RuntimeError),
        ):
            RetentionService.run_for_org(org_id, execute=True, today=TODAY)
        assert _customer(org_id, cid) == (ANONYMIZED_PLACEHOLDER, account_id)
        # The log names the anonymized customer, but reports no complete run.
        [event] = info.call_args_list
        assert event.args[0] == "retention applied"
        assert event.kwargs["extra"]["customer_ids"] == [cid]
        monkeypatch.undo()

        with patch.object(retention_execution.audit_logger, "info") as info:
            result = RetentionService.run_for_org(org_id, execute=True, today=TODAY)

        assert [c.args[0] for c in info.call_args_list] == ["retention applied", "retention run completed"]
        assert result.customers == 0 and result.portal_accounts_deleted == 1
        assert db.session.get(CustomerAccount, account_id) is None
        assert _customer(org_id, cid) == (ANONYMIZED_PLACEHOLDER, None)

    def test_interruption_between_portal_and_unlink(self, org_id, monkeypatch):
        """Portal committed, last step failed: the next run only unlinks."""
        account_id = _account()
        cid = _linked_customer(org_id, account_id)

        def boom(*_args, **_kwargs):
            raise RuntimeError("org schema down")

        monkeypatch.setattr(
            "app.features.membership.organization.domain.retention_execution."
            "unlink_portal_accounts",
            boom,
        )
        with pytest.raises(RuntimeError):
            RetentionService.run_for_org(org_id, execute=True, today=TODAY)
        assert db.session.get(CustomerAccount, account_id) is None
        assert _customer(org_id, cid) == (ANONYMIZED_PLACEHOLDER, account_id)
        monkeypatch.undo()

        result = RetentionService.run_for_org(org_id, execute=True, today=TODAY)

        assert (result.portal_links_removed, result.portal_accounts_deleted) == (0, 0)
        assert _customer(org_id, cid) == (ANONYMIZED_PLACEHOLDER, None)

    def test_customer_spared_by_open_prize_keeps_portal(self, org_id):
        """An expired customer with an open prize keeps link and account."""
        account_id = _account()
        cid = _linked_customer(org_id, account_id)
        session = get_org_session(org_id)
        session.add(WinningNumber(customer_id=cid, number=9, year=2015))
        donator = Donator(name="Spender")
        session.add(donator)
        session.flush()
        item = Item(
            name="Preis", quantity=1, donator_id=donator.id, year=2015, unit_price=1
        )
        draw = DrawResult(year=2015, draw_at=OLD)
        session.add_all([item, draw])
        session.flush()
        session.add(
            DrawAssignment(
                draw_result_id=draw.id,
                item_id=item.id,
                draw_date=date(2015, 12, 3),
                winning_number=9,
                status="offen",
            )
        )
        session.commit()
        session.close()

        result = RetentionService.run_for_org(org_id, execute=True, today=TODAY)

        assert result.customers_blocked_open_prize == 1
        assert (result.portal_links_removed, result.portal_accounts_deleted) == (0, 0)
        assert _links(account_id) == {org_id}
        assert _customer(org_id, cid) == ("Erika", account_id)
