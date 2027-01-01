"""Tests for RetentionService (AT-208)."""

from datetime import UTC, date, datetime

import pytest
from sqlalchemy import delete

from app import db
from app.core.shared.db.org_engine import get_org_session
from app.features.membership.customer.domain.models import Customer, WinningNumber
from app.features.membership.donator.domain.models import Donator
from app.features.membership.organization.domain.organization_model import Organization
from app.features.membership.organization.domain.retention_candidates import (
    ANONYMIZED_PLACEHOLDER,
)
from app.features.membership.organization.domain.retention_service import (
    RetentionService,
)
from app.features.tombola.draw.domain.draw_assignment_model import DrawAssignment
from app.features.tombola.draw.domain.draw_model import DrawResult
from app.features.tombola.draw.domain.draw_supersession import mark_superseded
from app.features.tombola.item.domain.item_model import Item

TODAY = date(2027, 6, 1)  # 36 months after 2023 season end = 2026-12-31: expired
OLD = datetime(2023, 12, 1, tzinfo=UTC).replace(tzinfo=None)


def _customer(session, year, status=None, name="Erika", updated_at=OLD):
    """Seed a customer with one winning number (and optionally an assignment)."""
    customer = Customer(
        first_name=name,
        last_name="Muster",
        email="e@example.org",
        street="Weg 1",
        notes="Allergie",
        portal_account_id=None,
        updated_at=updated_at,
    )
    session.add(customer)
    session.flush()
    number = WinningNumber(
        customer_id=customer.id,
        number=7,
        year=year,
        claim_secret_encrypted="x",
        claim_secret_lookup_hash=f"h{customer.id}{year}",
    )
    session.add(number)
    if status:
        donator = Donator(name="Spender")
        session.add(donator)
        session.flush()
        item = Item(
            name="Preis", quantity=1, donator_id=donator.id, year=year, unit_price=5
        )
        draw = DrawResult(year=year, draw_at=OLD)
        session.add_all([item, draw])
        session.flush()
        session.add(
            DrawAssignment(
                draw_result_id=draw.id,
                item_id=item.id,
                draw_date=date(year, 12, 3),
                winning_number=7,
                status=status,
                address_snapshot={"street": "Weg 1"},
                notes="Klingel defekt",
            )
        )
    session.flush()
    return customer.id


@pytest.fixture
def org_id(app, test_organization):
    """The test organization's id inside an app context."""
    with app.app_context():
        yield test_organization["id"]


def _set(org_id, **fields):
    """Set retention overrides on the organization."""
    org = db.session.get(Organization, org_id)
    for key, value in fields.items():
        setattr(org, key, value)
    db.session.commit()


class TestRunForOrg:
    """Dry run, execute, exceptions."""

    def test_dry_run_counts_and_changes_nothing(self, org_id):
        """Default mode reports candidates but leaves the data intact."""
        session = get_org_session(org_id)
        cid = _customer(session, 2023)
        session.commit()
        result = RetentionService.run_for_org(org_id, today=TODAY)
        assert (result.customers, result.executed) == (1, False)
        session.expire_all()
        assert session.get(Customer, cid).first_name == "Erika"
        session.close()

    def test_execute_anonymizes_and_keeps_numbers(self, org_id):
        """PII is replaced, ids and winning numbers stay, links are cleared."""
        session = get_org_session(org_id)
        cid = _customer(session, 2023, status="verteilt")
        session.commit()
        result = RetentionService.run_for_org(org_id, execute=True, today=TODAY)
        assert result.customers == 1
        session.expire_all()
        customer = session.get(Customer, cid)
        assert customer.first_name == customer.last_name == ANONYMIZED_PLACEHOLDER
        assert (
            customer.email is None
            and customer.street is None
            and customer.notes is None
        )
        assert session.query(WinningNumber).filter_by(customer_id=cid).count() == 1
        assignment = session.query(DrawAssignment).one()
        assert assignment.address_snapshot is None and assignment.notes is None
        session.close()

    def test_second_run_is_idempotent(self, org_id):
        """Already anonymized rows are not counted again."""
        session = get_org_session(org_id)
        _customer(session, 2023)
        session.commit()
        RetentionService.run_for_org(org_id, execute=True, today=TODAY)
        again = RetentionService.run_for_org(org_id, execute=True, today=TODAY)
        assert again.customers == 0
        session.close()

    def test_recent_season_is_kept(self, org_id):
        """A customer of the last season is not touched."""
        session = get_org_session(org_id)
        _customer(session, 2026, updated_at=datetime(2026, 12, 5))
        session.commit()
        assert RetentionService.run_for_org(org_id, today=TODAY).customers == 0
        session.close()

    def test_open_prize_blocks_anonymization(self, org_id):
        """A customer with an undelivered prize is spared and counted."""
        session = get_org_session(org_id)
        cid = _customer(session, 2023, status="offen")
        session.commit()
        result = RetentionService.run_for_org(org_id, execute=True, today=TODAY)
        assert (result.customers, result.customers_blocked_open_prize) == (0, 1)
        session.expire_all()
        assert session.get(Customer, cid).first_name == "Erika"
        session.close()

    def test_unlimited_and_override_respected(self, org_id):
        """0 disables anonymization for that group; donors use their own value."""
        session = get_org_session(org_id)
        _customer(session, 2023)
        donator = Donator(name="Alt GmbH", updated_at=OLD)
        session.add(donator)
        session.flush()
        session.add(
            Item(name="P", quantity=1, donator_id=donator.id, year=2019, unit_price=1)
        )
        session.commit()
        _set(org_id, customer_retention_months=0, donor_retention_months=24)
        result = RetentionService.run_for_org(org_id, execute=True, today=TODAY)
        assert (result.customers, result.donators) == (0, 1)
        session.expire_all()
        assert session.get(Donator, donator.id).name == ANONYMIZED_PLACEHOLDER
        session.close()


class TestSupersededDraws:
    """Open prizes of a superseded draw."""

    def test_do_not_block_anonymization_and_are_scrubbed(self, org_id):
        """The customer expires; the history row stays without personal data."""
        session = get_org_session(org_id)
        cid = _customer(session, 2023, status="offen")
        mark_superseded(session, 2023)
        session.commit()

        result = RetentionService.run_for_org(org_id, execute=True, today=TODAY)

        assert (result.customers, result.customers_blocked_open_prize) == (1, 0)
        session.expire_all()
        assert session.get(Customer, cid).first_name == ANONYMIZED_PLACEHOLDER
        row = session.query(DrawAssignment).one()
        assert (row.address_snapshot, row.notes) == (None, None)
        session.close()


class TestRunAll:
    """Organization selection."""

    def test_skips_soft_deleted_and_demo_orgs(self, org_id):
        """Neither soft-deleted nor demo organizations are processed."""
        assert [r.organization_id for r in RetentionService.run_all(today=TODAY)] == [
            org_id
        ]
        _set(org_id, deleted_at=datetime.now(UTC).replace(tzinfo=None))
        assert RetentionService.run_all(today=TODAY) == []
        _set(org_id, deleted_at=None, is_demo=True)
        assert RetentionService.run_all(today=TODAY) == []

    def test_failing_org_is_reported_in_failed_list(self, org_id, monkeypatch):
        """A raising organization is recorded in `failed` and does not propagate."""

        def boom(*_args, **_kwargs):
            raise RuntimeError("boom")

        monkeypatch.setattr(RetentionService, "run_for_org", staticmethod(boom))
        failed = []
        assert RetentionService.run_all(today=TODAY, failed=failed) == []
        assert failed == [org_id]

    def test_org_deleted_during_the_run_does_not_stop_it(self, org_id, monkeypatch):
        """An organization that disappears between selection and its turn is only reported."""
        db.session.add(Organization(name="Weg", slug="weg"))
        db.session.commit()
        gone = Organization.query.filter_by(slug="weg").one().id
        original = RetentionService.run_for_org
        seen = []

        def delete_other_first(organization_id, execute=False, today=None):
            if not seen:
                with db.engine.begin() as other_process:
                    other_process.execute(delete(Organization).where(Organization.id == gone))
                db.session.rollback()
            seen.append(organization_id)
            return original(organization_id, execute, today)

        monkeypatch.setattr(RetentionService, "run_for_org", staticmethod(delete_other_first))
        failed = []
        results = RetentionService.run_all(today=TODAY, failed=failed)
        assert [r.organization_id for r in results] == [org_id]
        assert failed == [gone]
