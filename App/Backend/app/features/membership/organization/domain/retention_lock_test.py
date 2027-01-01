"""The retention run checks its candidates again under a lock before it writes."""

from datetime import UTC, date, datetime

import pytest
from sqlalchemy import select
from sqlalchemy.exc import OperationalError

from app.core.shared.db.org_engine import get_org_session
from app.core.shared.exceptions import LockTimeoutError
from app.features.membership.customer.domain.models import Customer, WinningNumber
from app.features.membership.donator.domain.models import Donator
from app.features.membership.organization.domain import (
    retention_lock,
    retention_service,
)
from app.features.membership.organization.domain.retention_candidates import (
    ANONYMIZED_PLACEHOLDER,
    find_candidates,
)
from app.features.membership.organization.domain.retention_service import (
    RetentionService,
)
from app.features.tombola.draw.domain.draw_assignment_model import DrawAssignment
from app.features.tombola.draw.domain.draw_model import DrawResult
from app.features.tombola.item.domain.item_model import Item
from app.features.tombola.year.domain.year_metadata_model import YearMetadata

TODAY = date(2030, 6, 1)
OLD = datetime(2015, 1, 1, tzinfo=UTC).replace(tzinfo=None)
RECENT = datetime(2030, 5, 1, tzinfo=UTC).replace(tzinfo=None)


@pytest.fixture
def org_id(test_organization):
    """An organization with one due customer (prize handed over) and one due donor."""
    session = get_org_session(test_organization["id"])
    customer = Customer(first_name="Erika", last_name="Muster", updated_at=OLD)
    donator = Donator(name="Spender", updated_at=OLD)
    draw = DrawResult(year=2022, draw_at=OLD)
    session.add_all([customer, donator, draw, YearMetadata(year=2022, highest_ticket_number=100)])
    session.flush()
    item = Item(name="Preis", quantity=1, donator_id=donator.id, year=2022, unit_price=5)
    session.add_all([item, WinningNumber(customer_id=customer.id, number=7, year=2022)])
    session.flush()
    session.add(
        DrawAssignment(
            draw_result_id=draw.id, item_id=item.id, draw_date=date(2022, 12, 3), winning_number=7, status="verteilt"
        )
    )
    session.commit()
    session.close()
    return test_organization["id"]


def _edit_people(session):
    session.query(Customer).one().updated_at = RECENT
    session.query(Donator).one().updated_at = RECENT


def _new_season(session):
    session.add(WinningNumber(customer_id=session.query(Customer).one().id, number=8, year=2029))
    session.add(Item(name="Neu", quantity=1, donator_id=session.query(Donator).one().id, year=2029, unit_price=5))


def _reopen_prize(session):
    session.query(DrawAssignment).one().status = "problem"
    session.query(Donator).one().updated_at = RECENT


@pytest.mark.parametrize(("change", "blocked"), [(_edit_people, 0), (_new_season, 0), (_reopen_prize, 1)])
def test_change_after_the_search_spares_the_person(org_id, monkeypatch, change, blocked):
    """Another request commits between the first search and the write."""

    def search_then_change(*args, **kwargs):
        found = find_candidates(*args, **kwargs)
        assert (len(found.customer_ids), len(found.donator_ids)) == (1, 1)
        other = get_org_session(org_id)
        change(other)
        other.commit()
        other.close()
        return found

    monkeypatch.setattr(retention_service, "find_candidates", search_then_change)

    result = RetentionService.run_for_org(org_id, execute=True, today=TODAY)

    assert (result.customers, result.donators, result.customers_blocked_open_prize) == (0, 0, blocked)
    session = get_org_session(org_id)
    assert (session.query(Customer).one().first_name, session.query(Donator).one().name) == ("Erika", "Spender")
    session.close()


def test_rows_are_locked_during_the_second_check(org_id, monkeypatch):
    """Nobody can change them between that check and the write."""
    refused = []

    def probe_locks(*args, **kwargs):
        for model in (Customer, Donator, WinningNumber, DrawAssignment, YearMetadata):
            other = get_org_session(org_id)
            try:
                other.execute(select(model.id).with_for_update(nowait=True))
            except OperationalError:
                refused.append(model)
            finally:
                other.close()
        return find_candidates(*args, **kwargs)

    monkeypatch.setattr(retention_lock, "find_candidates", probe_locks)

    result = RetentionService.run_for_org(org_id, execute=True, today=TODAY)

    assert refused == [Customer, Donator, WinningNumber, DrawAssignment, YearMetadata]
    assert (result.customers, result.donators) == (1, 1)


def test_busy_row_fails_the_run_without_a_change(app, org_id, monkeypatch):
    """The wait is bounded; the next run tries again."""
    monkeypatch.setitem(app.config, "DB_LOCK_TIMEOUT_MS", 100)
    other = get_org_session(org_id)
    other.execute(select(Customer.id).with_for_update())

    with pytest.raises(LockTimeoutError):
        RetentionService.run_for_org(org_id, execute=True, today=TODAY)
    other.close()

    session = get_org_session(org_id)
    assert session.query(Customer).one().first_name == "Erika"
    session.close()
    RetentionService.run_for_org(org_id, execute=True, today=TODAY)
    session = get_org_session(org_id)
    assert session.query(Customer).one().first_name == ANONYMIZED_PLACEHOLDER
    session.close()
