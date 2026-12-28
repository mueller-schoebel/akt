"""Tests for WinningNumberService.reassign_winning_number (no route calls it, #965)."""

import pytest
from flask import g

from app.core.shared.db.org_engine import get_org_session
from app.core.shared.exceptions import ValidationError
from app.features.membership.customer.domain.models import Customer, WinningNumber
from app.features.membership.customer.domain.winning_number_service import (
    WinningNumberService,
)

YEAR = 2024


@pytest.fixture
def org_request(app, test_organization):
    """A request context whose org session the service resolves via ``g``."""
    with app.app_context(), app.test_request_context("/"):
        g.org_session = get_org_session(test_organization["id"])
        yield g.org_session
        g.org_session.close()


def _seed(session):
    """Create two customers and a number of YEAR owned by the first; return the second's id."""
    owner = Customer(first_name="Anna", last_name="Alt")
    other = Customer(first_name="Bernd", last_name="Neu")
    session.add_all([owner, other])
    session.flush()
    session.add(WinningNumber(customer_id=owner.id, number=55, year=YEAR))
    session.commit()
    return owner.id, other.id


def _owner_of_55(session):
    return session.query(WinningNumber).filter_by(number=55, year=YEAR).one().customer_id


def test_reassign_to_other_customer_locked_after_draw(org_request, mark_year_drawn):
    """A drawn winner's number cannot move to another customer."""
    owner_id, other_id = _seed(org_request)
    mark_year_drawn(YEAR)

    with pytest.raises(ValidationError) as exc_info:
        WinningNumberService.reassign_winning_number(55, YEAR, other_id)

    assert exc_info.value.error_code == "winning_number.locked_after_draw"
    org_request.rollback()
    assert _owner_of_55(org_request) == owner_id


def test_unassign_locked_after_draw(org_request, mark_year_drawn):
    """Unassigning (deleting) a number of a drawn year is locked too."""
    owner_id, _ = _seed(org_request)
    mark_year_drawn(YEAR)

    with pytest.raises(ValidationError) as exc_info:
        WinningNumberService.reassign_winning_number(55, YEAR, None)

    assert exc_info.value.error_code == "winning_number.locked_after_draw"
    assert _owner_of_55(org_request) == owner_id


def test_reassign_other_year_drawn_still_allowed(org_request, mark_year_drawn):
    """The lock is per year: a draw in another year leaves the reassignment open."""
    _, other_id = _seed(org_request)
    mark_year_drawn(YEAR - 1)

    WinningNumberService.reassign_winning_number(55, YEAR, other_id)

    assert _owner_of_55(org_request) == other_id
