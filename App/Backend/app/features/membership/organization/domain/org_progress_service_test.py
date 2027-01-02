"""Tests for OrgProgressService.get_progress (#1097)."""

from datetime import UTC, date, datetime, timedelta

import pytest

from app.core.shared.db.org_engine import get_org_session
from app.features.membership.donator.domain.models import Donator
from app.features.membership.organization.domain.org_progress_service import (
    OrgProgressService,
)
from app.features.tombola.draw.domain.draw_assignment_model import DrawAssignment
from app.features.tombola.draw.domain.draw_model import DrawResult
from app.features.tombola.item.domain.item_model import Item


@pytest.fixture
def org_session(app, test_organization):
    """An org-scoped session, closed on teardown even if an assertion fails."""
    with app.app_context():
        session = get_org_session(test_organization["id"])
        yield session
        session.close()


def _item(session, year, quantity, unit_price):
    donator = Donator(name="Bäckerei Müller")
    session.add(donator)
    session.flush()
    item = Item(
        name="Adventskranz", quantity=quantity, donator_id=donator.id, year=year,
        unit_price=unit_price,
    )
    session.add(item)
    session.flush()
    return item


def _draw(session, year, rows, draw_at=None):
    """Persist a draw for ``year``; ``rows`` = (item, quantity, winning_number, status)."""
    draw_result = DrawResult(year=year, draw_at=draw_at or datetime.now(UTC))
    session.add(draw_result)
    session.flush()
    for item, quantity, winning_number, status in rows:
        session.add(
            DrawAssignment(
                draw_result_id=draw_result.id, item_id=item.id, draw_date=date(year, 12, 3),
                quantity=quantity, winning_number=winning_number, status=status,
            )
        )
    session.commit()
    return draw_result


def test_empty_year_has_zeros_and_no_rate(org_session):
    """No items, no draw: all counts are 0 and the rate is None (no division by zero)."""
    result = OrgProgressService.get_progress(org_session, 2026)

    assert result == {
        "year": 2026, "item_count": 0, "unit_count": 0, "total_value": 0.0,
        "has_draw": False, "drawn_units": 0, "unassigned_units": 0,
        "delivered_units": 0, "delivery_rate": None,
    }


def test_counts_items_units_and_value_of_the_year_only(org_session):
    """Items of other years are excluded; value is SUM(unit_price * quantity)."""
    _item(org_session, 2026, quantity=3, unit_price=10)
    _item(org_session, 2026, quantity=1, unit_price="2.50")
    _item(org_session, 2025, quantity=7, unit_price=100)
    org_session.commit()

    result = OrgProgressService.get_progress(org_session, 2026)

    assert (result["item_count"], result["unit_count"]) == (2, 4)
    assert result["total_value"] == pytest.approx(32.5)
    assert result["has_draw"] is False


def test_delivery_rate_counts_units_and_excludes_assignments_without_winner(org_session):
    """Rate = delivered units / units with a winner; no-winner rows stay out of the denominator."""
    item = _item(org_session, 2026, quantity=6, unit_price=5)
    _draw(org_session, 2026, [
        (item, 3, 11, "verteilt"),   # 3 units delivered
        (item, 1, 12, "offen"),
        (item, 1, None, "verteilt"),  # no winner: neither numerator nor denominator
        (item, 1, 0, "offen"),  # the draw stores 0 when no number is left
    ])

    result = OrgProgressService.get_progress(org_session, 2026)

    assert result["has_draw"] is True
    assert (result["drawn_units"], result["unassigned_units"]) == (4, 2)
    assert result["delivered_units"] == 3
    assert result["delivery_rate"] == pytest.approx(0.75)


def test_rate_is_none_when_no_unit_has_a_winner(org_session):
    """A draw where every assignment lacks a winner: denominator 0 -> None."""
    item = _item(org_session, 2026, quantity=2, unit_price=5)
    _draw(org_session, 2026, [(item, 2, None, "offen")])

    result = OrgProgressService.get_progress(org_session, 2026)

    assert result["has_draw"] is True
    assert (result["drawn_units"], result["unassigned_units"]) == (0, 2)
    assert result["delivery_rate"] is None


def test_uses_draw_result_year_and_only_the_latest_draw(org_session):
    """Other years' draws are ignored, and a forced re-draw supersedes the earlier one."""
    item = _item(org_session, 2026, quantity=2, unit_price=5)
    old_item = _item(org_session, 2025, quantity=9, unit_price=5)
    earlier = datetime.now(UTC) - timedelta(hours=1)
    _draw(org_session, 2026, [(item, 2, 1, "verteilt")], draw_at=earlier)
    _draw(org_session, 2026, [(item, 1, 1, "offen"), (item, 1, 2, "verteilt")])
    _draw(org_session, 2025, [(old_item, 9, 5, "verteilt")])

    result = OrgProgressService.get_progress(org_session, 2026)

    assert (result["drawn_units"], result["delivered_units"]) == (2, 1)
    assert result["delivery_rate"] == pytest.approx(0.5)
