"""Tests for ``flask apply-retention`` (AT-208)."""

from datetime import datetime

from app import db
from app.core.shared.db.org_engine import get_org_session
from app.features.membership.customer.domain.models import Customer
from app.features.membership.customer_account.domain.models import (
    CustomerAccount,
    CustomerAccountOrgLink,
)


def _old_customer(org_id):
    """Seed a customer with no winning numbers whose record is long untouched."""
    session = get_org_session(org_id)
    customer = Customer(
        first_name="Erika", last_name="Muster", updated_at=datetime(2015, 1, 1)
    )
    session.add(customer)
    session.commit()
    cid = customer.id
    session.close()
    return cid


def _first_name(org_id, cid):
    session = get_org_session(org_id)
    try:
        return session.get(Customer, cid).first_name
    finally:
        session.close()


class TestApplyRetentionCommand:
    """Dry run is the default; --execute is explicit."""

    def test_default_is_dry_run(self, app, test_organization):
        """Without flags nothing is changed."""
        cid = _old_customer(test_organization["id"])
        result = app.test_cli_runner().invoke(args=["apply-retention"])

        assert result.exit_code == 0
        assert "DRY RUN" in result.output
        assert "1 customer(s)" in result.output
        assert _first_name(test_organization["id"], cid) == "Erika"

    def test_execute_anonymizes(self, app, test_organization):
        """--execute anonymizes the expired customer."""
        cid = _old_customer(test_organization["id"])
        result = app.test_cli_runner().invoke(args=["apply-retention", "--execute"])

        assert result.exit_code == 0
        assert "EXECUTED" in result.output
        assert "0 portal account(s) deleted" in result.output
        assert _first_name(test_organization["id"], cid) == "[anonymisiert]"

    def test_portal_counts_are_printed(self, app, test_organization):
        """Dry run and --execute both report the portal link/account counts."""
        org_id = test_organization["id"]
        account = CustomerAccount()
        account.email = "kunde@example.org"
        account.set_password("geheim-12345")
        db.session.add(account)
        db.session.commit()
        db.session.add(
            CustomerAccountOrgLink(
                customer_account_id=account.id, organization_id=org_id
            )
        )
        db.session.commit()
        session = get_org_session(org_id)
        session.add(
            Customer(
                first_name="Erika",
                last_name="Muster",
                portal_account_id=account.id,
                updated_at=datetime(2015, 1, 1),
            )
        )
        session.commit()
        session.close()

        runner = app.test_cli_runner()
        dry = runner.invoke(args=["apply-retention"])
        executed = runner.invoke(args=["apply-retention", "--execute"])

        expected = "1 portal link(s) removed, 1 portal account(s) deleted"
        assert expected in dry.output and expected in executed.output

    def test_flags_are_mutually_exclusive(self, app):
        """--execute together with --dry-run is a usage error."""
        result = app.test_cli_runner().invoke(
            args=["apply-retention", "--execute", "--dry-run"]
        )
        assert result.exit_code != 0
