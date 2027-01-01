"""The aggregate counts must match the candidate search of the retention run."""

from datetime import UTC, date, datetime

import pytest

from app.core.shared.db.org_engine import get_org_session
from app.features.membership.customer.domain.models import Customer, WinningNumber
from app.features.membership.donator.domain.models import Donator
from app.features.membership.organization.domain.retention_candidates import (
    ANONYMIZED_PLACEHOLDER,
    find_candidates,
)
from app.features.membership.organization.domain.retention_counts import count_due
from app.features.tombola.draw.domain.draw_assignment_model import DrawAssignment
from app.features.tombola.draw.domain.draw_model import DrawResult
from app.features.tombola.item.domain.item_model import Item

TODAY = date(2027, 6, 1)


def _at(year, month=1, day=1):
    """Naive UTC timestamp."""
    return datetime(year, month, day, 23, 59, tzinfo=UTC).replace(tzinfo=None)


@pytest.fixture
def session(app, test_organization):
    """Organization with people on both sides of every rule."""
    with app.app_context():
        session = get_org_session(test_organization["id"])
        names = ["changed", "seasons", "open", "none", ANONYMIZED_PLACEHOLDER]
        people = {
            name: Customer(first_name=name, last_name="M", updated_at=_at(2022)) for name in names
        }
        people["changed"].updated_at = _at(2025, 6, 1)
        donors = [
            Donator(name="alt", updated_at=_at(2019)),
            Donator(name="Preis", updated_at=_at(2019)),
            Donator(name=ANONYMIZED_PLACEHOLDER, updated_at=_at(2019)),
        ]
        session.add_all([*people.values(), *donors])
        session.flush()
        numbers = [("changed", 1, 2021), ("seasons", 2, 2021), ("seasons", 3, 2023), ("open", 4, 2022)]
        for name, number, year in numbers:
            session.add(
                WinningNumber(
                    customer_id=people[name].id,
                    number=number,
                    year=year,
                    claim_secret_encrypted="x",
                    claim_secret_lookup_hash=f"h{number}",
                )
            )
        item = Item(name="P", quantity=1, donator_id=donors[1].id, year=2022, unit_price=5)
        draw = DrawResult(year=2022, draw_at=_at(2022, 12))
        session.add_all([item, draw])
        session.flush()
        session.add(
            DrawAssignment(
                draw_result_id=draw.id,
                item_id=item.id,
                draw_date=date(2022, 12, 3),
                winning_number=4,
                status="offen",
            )
        )
        session.commit()
        yield session
        session.close()


@pytest.mark.parametrize("months", [0, 12, 24, 36, 41, 42, 53, 60, 72, 101, 120])
def test_matches_the_candidate_search(session, months):
    """Same numbers for every period."""
    found = find_candidates(session, months, months, TODAY)
    assert count_due(session, months, months, TODAY) == (
        len(found.customer_ids),
        len(found.donator_ids),
        found.customers_blocked_open_prize,
    )


def test_fixture_covers_all_groups(session):
    """Guards the comparison above against comparing only zeros."""
    assert count_due(session, 12, 12, TODAY) == (3, 2, 1)
