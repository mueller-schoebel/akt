"""Winning number service for business logic related to customer winning numbers."""

from typing import Literal, cast

from flask_sqlalchemy.pagination import SelectPagination
from sqlalchemy import String, false, select
from sqlalchemy import cast as sql_cast
from sqlalchemy.orm import selectinload

from app.core.shared.db.org_context import get_current_org_session
from app.core.shared.exceptions import NotFoundError
from app.core.shared.utils.sorting import SortableFields, apply_sort
from app.features.membership.customer.domain.models import Customer, WinningNumber
from app.features.membership.customer.domain.winning_number_assignment import (
    assign_number,
    assignment_transaction,
    release_number,
)
from app.features.membership.customer.domain.winning_number_lock import (
    raise_if_adding_locked,
    raise_if_number_locked,
)

WinningNumberStatus = Literal["all", "assigned", "unassigned"]

WINNING_NUMBER_SORTABLE_FIELDS: SortableFields = {
    "number": WinningNumber.number,
    "created_at": WinningNumber.created_at,
}


class WinningNumberService:
    """Service class for winning number operations."""

    @staticmethod
    def get_paginated(
        year: int,
        page: int = 1,
        per_page: int = 50,
        search: str | None = None,
        status: WinningNumberStatus = "all",
        sort_by: str | None = None,
        sort_order: str | None = None,
    ) -> tuple[list[WinningNumber], int]:
        """List a year's tickets, blank and assigned, for the admin ticket view.

        Args:
            year: The tombola year.
            page: 1-based page number.
            per_page: Page size.
            search: Digits matched as a prefix of the ticket number; any
                non-numeric search matches nothing.
            status: `"assigned"` (linked to a customer), `"unassigned"`
                (blank ticket), or `"all"`.
            sort_by: A key of `WINNING_NUMBER_SORTABLE_FIELDS`; defaults to number.
            sort_order: `"asc"` or `"desc"`.

        Returns:
            The page's winning numbers (customers eager-loaded) and the total count.
        """
        stmt = (
            select(WinningNumber)
            .where(WinningNumber.year == year)
            .options(selectinload(WinningNumber.customer))
        )

        if search and search.strip():
            term = search.strip()
            stmt = stmt.where(
                sql_cast(WinningNumber.number, String).like(f"{term}%")
                if term.isdigit()
                else false()
            )

        if status == "assigned":
            stmt = stmt.where(WinningNumber.customer_id.is_not(None))
        elif status == "unassigned":
            stmt = stmt.where(WinningNumber.customer_id.is_(None))

        stmt = apply_sort(
            stmt, WINNING_NUMBER_SORTABLE_FIELDS, sort_by, sort_order, default=WinningNumber.number
        )

        pagination = SelectPagination(
            select=stmt,
            session=get_current_org_session(),
            page=page,
            per_page=per_page,
            error_out=False,
        )
        return cast("list[WinningNumber]", pagination.items), pagination.total or 0

    @staticmethod
    def get_by_id(winning_number_id: int) -> WinningNumber:
        """Fetch one winning number by ID.

        Args:
            winning_number_id: The winning number's primary key.

        Returns:
            The winning number.

        Raises:
            NotFoundError: If it doesn't exist (`error_code="winning_number.not_found"`).
        """
        winning_number = get_current_org_session().get(WinningNumber, winning_number_id)
        if not winning_number:
            raise NotFoundError(
                "Winning number not found",
                error_code="winning_number.not_found",
            )
        return cast(WinningNumber, winning_number)

    @staticmethod
    def add_winning_number(customer_id: int, number: int, year: int) -> WinningNumber:
        """Add a winning number to a customer, taking over a blank ticket (#234).

        Refused for an already assigned number and for a year with a draw (#965).
        """
        session = get_current_org_session()
        customer = session.get(Customer, customer_id)
        if not customer:
            raise NotFoundError("Customer not found", error_code="customer.not_found")

        raise_if_adding_locked(year)
        with assignment_transaction(session):
            winning_number = assign_number(session, customer, number, year)
        return winning_number

    @staticmethod
    def remove_winning_number(winning_number_id: int) -> bool:
        """Remove a winning number from a customer.

        A generated ticket becomes blank again, any other number is deleted
        (see ``release_number``).
        """
        session = get_current_org_session()
        winning_number = session.get(WinningNumber, winning_number_id)
        if not winning_number:
            raise NotFoundError("Winning number not found", error_code="winning_number.not_found")

        raise_if_number_locked(winning_number.year)
        winning_number = session.get(
            WinningNumber, winning_number_id, with_for_update=True, populate_existing=True
        )
        if not winning_number:
            raise NotFoundError("Winning number not found", error_code="winning_number.not_found")
        release_number(session, winning_number)
        session.commit()
        return True

    @staticmethod
    def get_winning_numbers_by_year(year: int) -> list[WinningNumber]:
        """Get all winning numbers for a specific year."""
        return cast(
            list[WinningNumber],
            get_current_org_session()
            .query(WinningNumber)
            .filter_by(year=year)
            .order_by(WinningNumber.number)
            .all(),
        )

    @staticmethod
    def get_customer_by_winning_number(number: int, year: int) -> Customer | None:
        """Get customer by winning number and year."""
        winning_number = (
            get_current_org_session()
            .query(WinningNumber)
            .filter_by(number=number, year=year)
            .first()
        )
        return winning_number.customer if winning_number else None

    @staticmethod
    def reassign_winning_number(
        number: int, year: int, new_customer_id: int | None
    ) -> WinningNumber:
        """Reassign a winning number to a different customer or unassign it."""
        session = get_current_org_session()
        winning_number = cast(
            WinningNumber | None,
            session.query(WinningNumber).filter_by(number=number, year=year).first(),
        )
        if not winning_number:
            raise NotFoundError("Winning number not found", error_code="winning_number.not_found")

        if new_customer_id is not None:
            # A drawn winner's number must keep its customer (#965).
            raise_if_number_locked(year, "reassigned")
            new_customer = session.get(Customer, new_customer_id)
            if not new_customer:
                raise NotFoundError("Customer not found", error_code="customer.not_found")
            winning_number.customer_id = new_customer_id
        else:
            raise_if_number_locked(year)
            session.delete(winning_number)
            session.commit()
            return winning_number

        session.commit()
        return winning_number
