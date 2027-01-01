"""Tests for the shipping list: winner and address follow the draw's year and the admin view."""

from datetime import date

import pytest
from flask import g
from openpyxl import load_workbook

from app.core.shared.db.org_engine import get_org_session
from app.features.membership.customer.domain.models import Customer, WinningNumber
from app.features.membership.donator.domain.models import Donator
from app.features.tombola.draw.domain.draw_assignment_model import DrawAssignment
from app.features.tombola.draw.domain.draw_assignment_service import (
    DrawAssignmentService,
)
from app.features.tombola.draw.domain.draw_model import DrawResult
from app.features.tombola.export.domain.services import export_single_draw_to_excel
from app.features.tombola.item.domain.item_model import Item


@pytest.fixture
def org_session(app, test_organization):
    """Org-scoped session inside a request context, as the export route provides it."""
    with app.app_context(), app.test_request_context("/"):
        g.org_session = get_org_session(test_organization["id"])
        yield g.org_session


def _add_customer(session, first_name, street, city, postal_code, **numbers_by_year):
    """Add a customer; `numbers_by_year` maps `y<year>` to its winning number."""
    customer = Customer(
        first_name=first_name,
        last_name="Beispiel",
        email=f"{first_name.lower()}@example.org",
        street=street,
        city=city,
        postal_code=postal_code,
    )
    session.add(customer)
    session.flush()
    for year, number in numbers_by_year.items():
        session.add(WinningNumber(customer_id=customer.id, number=number, year=int(year[1:])))
    session.commit()
    return customer


def _add_assignment(session, year, number, **fields):
    """Add a draw for `year` with one assignment for `number`."""
    donator = Donator(name=f"Spender {year}", email=f"spender{year}@example.org")
    draw = DrawResult(year=year)
    session.add_all([donator, draw])
    session.flush()
    item = Item(
        name=f"Preis {year}",
        unit_price=10.0,
        quantity=1,
        year=year,
        raffle_start_day=1,
        raffle_end_day=24,
        donator_id=donator.id,
    )
    session.add(item)
    session.flush()
    assignment = DrawAssignment(
        draw_result_id=draw.id,
        item_id=item.id,
        winning_number=number,
        draw_date=date(year, 12, 1),
        quantity=1,
        **fields,
    )
    session.add(assignment)
    session.commit()
    return assignment


def _winner_and_address(year):
    """Export the shipping list of `year` and return (winner, address) of its only row."""
    workbook = load_workbook(export_single_draw_to_excel(year, "shipping").stream())
    rows = list(workbook["Versand"].iter_rows(min_row=2, values_only=True))
    assert len(rows) == 1
    return rows[0][3], rows[0][4]


def test_shipping_list_resolves_numbers_within_the_year(org_session, unique_winning_number):
    """A number used in two years resolves to the customer of the exported year."""
    number = unique_winning_number
    _add_customer(org_session, "Anna", "Altweg 1", "Altstadt", "11111", y2024=number)
    _add_customer(org_session, "Berta", "Neuweg 2", "Neustadt", "22222", y2025=number)
    _add_assignment(org_session, 2024, number)
    _add_assignment(org_session, 2025, number)

    assert _winner_and_address(2024) == ("Anna Beispiel", "Altweg 1, 11111 Altstadt")
    assert _winner_and_address(2025) == ("Berta Beispiel", "Neuweg 2, 22222 Neustadt")


def test_shipping_list_leaves_winner_empty_without_number_in_that_year(
    org_session, unique_winning_number
):
    """A number registered only for another year yields no winner and no address."""
    number = unique_winning_number
    _add_customer(org_session, "Anna", "Altweg 1", "Altstadt", "11111", y2024=number)
    _add_assignment(org_session, 2025, number)

    assert _winner_and_address(2025) == (None, None)


def test_shipping_list_uses_the_accepted_address(org_session, unique_winning_number):
    """An accepted address change appears in the list, as in the admin view."""
    customer = _add_customer(
        org_session, "Anna", "Altweg 1", "Altstadt", "11111", y2024=unique_winning_number
    )
    assignment = _add_assignment(
        org_session,
        2024,
        unique_winning_number,
        pending_change_request={
            "street": "Zielweg 3",
            "city": "Zielstadt",
            "postal_code": "33333",
        },
    )
    DrawAssignmentService.accept_pending_change(org_session, assignment.id)

    exported = _winner_and_address(2024)

    assert exported == ("Anna Beispiel", "Zielweg 3, 33333 Zielstadt")
    shown = assignment.to_dict()
    assert exported == (shown["customer_name"], shown["customer_address"])
    org_session.refresh(customer)
    assert customer.street == "Altweg 1"


@pytest.mark.parametrize("number", [0, None])
def test_units_without_a_winner_are_not_shipped(org_session, number):
    """The draw stores number 0 when no number is left (#217); there is nobody to ship to."""
    _add_assignment(org_session, 2025, number)

    export_file = export_single_draw_to_excel(2025, "shipping")

    rows = list(load_workbook(export_file.stream())["Versand"].iter_rows(min_row=2))
    assert rows == []
    assert export_file.record_count == 0


@pytest.mark.parametrize("number", [0, None])
def test_door_list_shows_units_without_a_winner_as_such(org_session, number):
    """The door list keeps the prize, but never shows 0 as a winning number (#217)."""
    _add_assignment(org_session, 2025, number)

    workbook = load_workbook(export_single_draw_to_excel(2025, "tuerchen").stream())

    rows = list(workbook.active.iter_rows(min_row=2, values_only=True))
    assert rows == [("2025-12-01", "Preis 2025", "Ohne Gewinner")]
