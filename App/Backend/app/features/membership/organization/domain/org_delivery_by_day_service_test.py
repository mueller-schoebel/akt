"""Tests for OrgDeliveryByDayService.get_delivery_by_day (#1098)."""

from datetime import UTC, date, datetime, timedelta

import pytest

from app.core.shared.db.org_engine import get_org_session
from app.features.membership.donator.domain.models import Donator
from app.features.membership.organization.domain.org_delivery_by_day_service import (
    OrgDeliveryByDayService,
)
from app.features.membership.organization.domain.org_progress_service import (
    OrgProgressService,
)
from app.features.tombola.draw.domain.draw_assignment_model import DrawAssignment
from app.features.tombola.draw.domain.draw_model import DrawResult
from app.features.tombola.item.domain.item_model import Item

ZERO = {"offen": 0, "verteilt": 0, "problem": 0}


@pytest.fixture
def org_session(app, test_organization):
    """An org-scoped session, closed on teardown even if an assertion fails."""
    with app.app_context():
        session = get_org_session(test_organization["id"])
        yield session
        session.close()


def _item(session, year, quantity=10):
    donator = Donator(name="Bäckerei Müller")
    session.add(donator)
    session.flush()
    item = Item(name="Adventskranz", quantity=quantity, donator_id=donator.id, year=year,
                unit_price=5)
    session.add(item)
    session.flush()
    return item


def _draw(session, year, rows, draw_at=None):
    """Persist a draw for ``year``; ``rows`` = (item, day, quantity, winning_number, status)."""
    draw_result = DrawResult(year=year, draw_at=draw_at or datetime.now(UTC))
    session.add(draw_result)
    session.flush()
    for item, day, quantity, winning_number, status in rows:
        session.add(
            DrawAssignment(
                draw_result_id=draw_result.id, item_id=item.id, draw_date=date(year, 12, day),
                quantity=quantity, winning_number=winning_number, status=status,
            )
        )
    session.commit()
    return draw_result


def _day(result, day):
    """The status counts of door ``day`` (without the ``day`` key)."""
    entry = result["days"][day - 1]
    assert entry["day"] == day
    return {key: value for key, value in entry.items() if key != "day"}


def test_empty_year_has_24_zero_days_and_no_draw(org_session):
    """Without a draw every door day is present with zero units."""
    result = OrgDeliveryByDayService.get_delivery_by_day(org_session, 2026)

    assert result["year"] == 2026
    assert result["has_draw"] is False
    assert result["unassigned_units"] == 0
    assert result["days"] == [{"day": day, **ZERO} for day in range(1, 25)]


def test_sums_units_per_day_and_status(org_session):
    """Units (quantity), not rows, per door day and status."""
    item = _item(org_session, 2026)
    _draw(org_session, 2026, [
        (item, 1, 3, 11, "offen"),
        (item, 1, 1, 12, "offen"),
        (item, 1, 2, 13, "problem"),
        (item, 24, 4, 14, "verteilt"),
    ])

    result = OrgDeliveryByDayService.get_delivery_by_day(org_session, 2026)

    assert result["has_draw"] is True
    assert _day(result, 1) == {"offen": 4, "verteilt": 0, "problem": 2}
    assert _day(result, 24) == {"offen": 0, "verteilt": 4, "problem": 0}
    assert _day(result, 12) == ZERO


def test_assignments_without_a_winner_are_not_in_the_status_buckets(org_session):
    """No-winner rows default to 'offen' but are no delivery: only unassigned_units counts them."""
    item = _item(org_session, 2026)
    _draw(org_session, 2026, [
        (item, 2, 2, None, "offen"),
        (item, 2, 1, 0, "verteilt"),  # the draw stores 0 when no number is left
        (item, 2, 1, 7, "offen"),
    ])

    result = OrgDeliveryByDayService.get_delivery_by_day(org_session, 2026)

    assert _day(result, 2) == {"offen": 1, "verteilt": 0, "problem": 0}
    assert result["unassigned_units"] == 3


def test_only_the_latest_draw_of_the_year_counts(org_session):
    """A forced re-draw supersedes the earlier one; other years' draws are ignored."""
    item = _item(org_session, 2026)
    old_item = _item(org_session, 2025)
    earlier = datetime.now(UTC) - timedelta(hours=1)
    _draw(org_session, 2026, [(item, 3, 5, 1, "offen")], draw_at=earlier)
    _draw(org_session, 2026, [(item, 3, 2, 1, "verteilt")])
    _draw(org_session, 2025, [(old_item, 3, 9, 5, "problem")])

    result = OrgDeliveryByDayService.get_delivery_by_day(org_session, 2026)

    assert _day(result, 3) == {"offen": 0, "verteilt": 2, "problem": 0}
    assert _day(OrgDeliveryByDayService.get_delivery_by_day(org_session, 2025), 3) == {
        "offen": 0, "verteilt": 0, "problem": 9,
    }


def test_same_draw_time_uses_the_higher_id(org_session):
    """Two draws with identical draw_at: the later-inserted (higher id) wins."""
    item = _item(org_session, 2026)
    same_time = datetime.now(UTC)
    _draw(org_session, 2026, [(item, 4, 1, 1, "offen")], draw_at=same_time)
    _draw(org_session, 2026, [(item, 4, 1, 1, "problem")], draw_at=same_time)

    result = OrgDeliveryByDayService.get_delivery_by_day(org_session, 2026)

    assert _day(result, 4) == {"offen": 0, "verteilt": 0, "problem": 1}


def test_totals_match_the_kpi_row(org_session):
    """Summed buckets equal drawn_units, verteilt equals delivered_units, as in /progress."""
    item = _item(org_session, 2026)
    _draw(org_session, 2026, [
        (item, 1, 3, 11, "verteilt"),
        (item, 6, 2, 12, "offen"),
        (item, 9, 1, 13, "problem"),
        (item, 9, 2, None, "offen"),
    ])

    by_day = OrgDeliveryByDayService.get_delivery_by_day(org_session, 2026)
    progress = OrgProgressService.get_progress(org_session, 2026)

    total = sum(d["offen"] + d["verteilt"] + d["problem"] for d in by_day["days"])
    assert total == progress["drawn_units"] == 6
    assert sum(d["verteilt"] for d in by_day["days"]) == progress["delivered_units"]
    assert by_day["unassigned_units"] == progress["unassigned_units"] == 2
