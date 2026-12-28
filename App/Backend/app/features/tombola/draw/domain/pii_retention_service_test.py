"""Tests for PiiRetentionService (DSGVO-17-01)."""

from datetime import UTC, date, datetime, timedelta

from app.core.shared.db.org_engine import get_org_session
from app.features.membership.customer.domain.models import Customer
from app.features.membership.donator.domain.models import Donator
from app.features.tombola.draw.domain.draw_assignment_model import DrawAssignment
from app.features.tombola.draw.domain.draw_model import DrawResult
from app.features.tombola.draw.domain.pii_retention_service import PiiRetentionService
from app.features.tombola.item.domain.item_model import Item


def _seed_assignment(org_id, draw_at, address_snapshot=None):
    """Seed a DrawResult (with a given draw_at) + one DrawAssignment on it."""
    session = get_org_session(org_id)
    donator = Donator(name="Bäckerei Müller")
    session.add(donator)
    session.flush()
    item = Item(name="Adventskranz", quantity=1, donator_id=donator.id, year=2026, unit_price=25)
    session.add(item)
    draw_result = DrawResult(year=2026, draw_at=draw_at)
    session.add(draw_result)
    session.flush()

    assignment = DrawAssignment(
        draw_result_id=draw_result.id,
        item_id=item.id,
        draw_date=date(2026, 12, 3),
        status="verteilt",
        address_snapshot=address_snapshot,
    )
    session.add(assignment)
    session.commit()
    assignment_id = assignment.id
    session.close()
    return assignment_id


class TestPurgeOrg:
    """Test cases for PiiRetentionService.purge_org."""

    def test_clears_address_snapshot_past_retention(self, app, test_organization):
        """An address_snapshot on a draw older than 180 days is cleared."""
        with app.app_context():
            old_draw_at = datetime.now(UTC).replace(tzinfo=None) - timedelta(days=200)
            assignment_id = _seed_assignment(
                test_organization["id"],
                old_draw_at,
                address_snapshot={"street": "Teststr. 1", "city": "Berlin", "postal_code": "10115"},
            )

            result = PiiRetentionService.purge_org(test_organization["id"])

            assert result["address_snapshots_cleared"] == 1
            session = get_org_session(test_organization["id"])
            assignment = session.get(DrawAssignment, assignment_id)
            assert assignment.address_snapshot is None
            session.close()

    def test_keeps_address_snapshot_within_retention(self, app, test_organization):
        """An address_snapshot on a recent draw (within 180 days) is untouched."""
        with app.app_context():
            recent_draw_at = datetime.now(UTC).replace(tzinfo=None) - timedelta(days=30)
            assignment_id = _seed_assignment(
                test_organization["id"],
                recent_draw_at,
                address_snapshot={"street": "Teststr. 1", "city": "Berlin", "postal_code": "10115"},
            )

            result = PiiRetentionService.purge_org(test_organization["id"])

            assert result["address_snapshots_cleared"] == 0
            session = get_org_session(test_organization["id"])
            assignment = session.get(DrawAssignment, assignment_id)
            assert assignment.address_snapshot is not None
            session.close()

    def test_clears_stale_pending_contact_change(self, app, test_organization):
        """A pending_contact_change requested more than 180 days ago is cleared."""
        with app.app_context():
            session = get_org_session(test_organization["id"])
            old_requested_at = (datetime.now(UTC) - timedelta(days=181)).isoformat()
            customer = Customer(
                first_name="Erika",
                last_name="Muster",
                pending_contact_change={
                    "first_name": "Erika",
                    "last_name": "Neu",
                    "requested_at": old_requested_at,
                },
            )
            session.add(customer)
            session.commit()
            customer_id = customer.id
            session.close()

            result = PiiRetentionService.purge_org(test_organization["id"])

            assert result["pending_contact_changes_cleared"] == 1
            session = get_org_session(test_organization["id"])
            assert session.get(Customer, customer_id).pending_contact_change is None
            session.close()

    def test_clears_a_naive_requested_at_without_crashing(self, app, test_organization):
        """A requested_at written without a UTC offset must not crash the whole org's purge.

        `datetime.fromisoformat` on a naive string ("2026-01-01T00:00:00",
        no "+00:00") returns a naive datetime, which can't be compared to
        the tz-aware `cutoff` without a TypeError — this must be treated
        as UTC instead of blowing up the org's entire purge run.
        """
        with app.app_context():
            session = get_org_session(test_organization["id"])
            old_requested_at_naive = (
                datetime.now(UTC) - timedelta(days=181)
            ).replace(tzinfo=None).isoformat()
            customer = Customer(
                first_name="Erika",
                last_name="Muster",
                pending_contact_change={
                    "first_name": "Erika",
                    "last_name": "Neu",
                    "requested_at": old_requested_at_naive,
                },
            )
            session.add(customer)
            session.commit()
            customer_id = customer.id
            session.close()

            result = PiiRetentionService.purge_org(test_organization["id"])

            assert result["pending_contact_changes_cleared"] == 1
            session = get_org_session(test_organization["id"])
            assert session.get(Customer, customer_id).pending_contact_change is None
            session.close()

    def test_skips_a_malformed_requested_at_without_crashing(self, app, test_organization):
        """A malformed requested_at is skipped, not left to crash the whole org's purge."""
        with app.app_context():
            session = get_org_session(test_organization["id"])
            customer = Customer(
                first_name="Erika",
                last_name="Muster",
                pending_contact_change={
                    "first_name": "Erika",
                    "last_name": "Neu",
                    "requested_at": "not-a-real-date",
                },
            )
            session.add(customer)
            session.commit()
            customer_id = customer.id
            session.close()

            result = PiiRetentionService.purge_org(test_organization["id"])

            assert result["pending_contact_changes_cleared"] == 0
            session = get_org_session(test_organization["id"])
            assert session.get(Customer, customer_id).pending_contact_change is not None
            session.close()

    def test_skips_a_missing_requested_at_without_crashing(self, app, test_organization):
        """A pending_contact_change with no requested_at key at all is skipped, not aged out."""
        with app.app_context():
            session = get_org_session(test_organization["id"])
            customer = Customer(
                first_name="Erika",
                last_name="Muster",
                pending_contact_change={"first_name": "Erika", "last_name": "Neu"},
            )
            session.add(customer)
            session.commit()
            customer_id = customer.id
            session.close()

            result = PiiRetentionService.purge_org(test_organization["id"])

            assert result["pending_contact_changes_cleared"] == 0
            session = get_org_session(test_organization["id"])
            assert session.get(Customer, customer_id).pending_contact_change is not None
            session.close()

    def test_keeps_recent_pending_contact_change(self, app, test_organization):
        """A pending_contact_change requested recently is untouched."""
        with app.app_context():
            session = get_org_session(test_organization["id"])
            recent_requested_at = (datetime.now(UTC) - timedelta(days=5)).isoformat()
            customer = Customer(
                first_name="Erika",
                last_name="Muster",
                pending_contact_change={
                    "first_name": "Erika",
                    "last_name": "Neu",
                    "requested_at": recent_requested_at,
                },
            )
            session.add(customer)
            session.commit()
            customer_id = customer.id
            session.close()

            result = PiiRetentionService.purge_org(test_organization["id"])

            assert result["pending_contact_changes_cleared"] == 0
            session = get_org_session(test_organization["id"])
            assert session.get(Customer, customer_id).pending_contact_change is not None
            session.close()


class TestPurgeAllOrgs:
    """Test cases for PiiRetentionService.purge_all_orgs."""

    def test_sums_counters_across_orgs(self, app, test_organization):
        """purge_all_orgs aggregates purge_org's counters across every active org."""
        with app.app_context():
            old_draw_at = datetime.now(UTC).replace(tzinfo=None) - timedelta(days=200)
            _seed_assignment(
                test_organization["id"], old_draw_at, address_snapshot={"street": "X"}
            )

            totals = PiiRetentionService.purge_all_orgs()

            assert totals["address_snapshots_cleared"] >= 1
            assert totals["orgs_failed"] == 0

    def test_counts_failing_org_without_raising(self, app, test_organization, monkeypatch):
        """A raising purge_org is counted in orgs_failed and does not propagate."""
        with app.app_context():
            calls = []

            def flaky_purge_org(org_id):
                calls.append(org_id)
                if len(calls) == 1:
                    raise RuntimeError("boom")
                return {"address_snapshots_cleared": 0, "pending_contact_changes_cleared": 0}

            monkeypatch.setattr(PiiRetentionService, "purge_org", staticmethod(flaky_purge_org))

            totals = PiiRetentionService.purge_all_orgs()

            assert totals["orgs_failed"] == 1
            assert len(calls) == 1
