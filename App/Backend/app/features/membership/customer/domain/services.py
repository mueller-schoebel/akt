"""Customer service for business logic related to customers."""

import uuid
from typing import cast

from flask_sqlalchemy.pagination import SelectPagination
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError

from app.core.shared.db.org_context import get_current_org_session
from app.core.shared.exceptions import AlreadyExistsError, NotFoundError
from app.core.shared.utils.like_escape import ilike_contains
from app.core.shared.utils.sorting import SortableFields, apply_sort
from app.features.membership.customer.domain.customer_deletion import (
    DeletionOutcome,
    delete_or_anonymize_customer,
)
from app.features.membership.customer.domain.models import Customer, WinningNumber
from app.features.membership.customer.domain.winning_number_lock import (
    raise_if_adding_locked,
)
from app.features.membership.customer.domain.winning_number_service import (
    WinningNumberService,
)

CUSTOMER_SORTABLE_FIELDS: SortableFields = {
    "name": (Customer.last_name, Customer.first_name),
    "city": Customer.city,
    "phone": Customer.phone,
    "email": Customer.email,
    "notes": Customer.notes,
}


class CustomerService:
    """Service class for customer-related operations."""

    @staticmethod
    def create_customer(
        first_name: str,
        last_name: str,
        email: str | None = None,
        phone: str | None = None,
        street: str | None = None,
        city: str | None = None,
        postal_code: str | None = None,
        notes: str | None = None,
        winning_numbers: list[dict] | None = None,
    ) -> Customer:
        """Create a new customer, optionally with winning numbers of years without a draw (#965)."""
        for year in sorted({wn_data["year"] for wn_data in winning_numbers or []}):
            raise_if_adding_locked(year)

        customer = Customer(
            first_name=first_name.strip(),
            last_name=last_name.strip(),
            email=email.strip() if email else None,
            phone=phone.strip() if phone else None,
            street=street.strip() if street else None,
            city=city.strip() if city else None,
            postal_code=postal_code.strip() if postal_code else None,
            notes=notes.strip() if notes else None,
        )

        session = get_current_org_session()
        session.add(customer)

        if winning_numbers:
            for wn_data in winning_numbers:
                winning_number = WinningNumber(
                    customer=customer, number=wn_data["number"], year=wn_data["year"]
                )
                session.add(winning_number)

        try:
            session.commit()
        except IntegrityError as e:
            session.rollback()
            if "uix_winning_number_year" in str(e):
                raise AlreadyExistsError(
                    "One or more winning numbers are already assigned for the given year",
                    error_code="winning_number.already_assigned",
                ) from e
            raise

        return customer

    @staticmethod
    def get_customer_by_id(customer_id: int) -> Customer | None:
        """Get customer by ID."""
        return get_current_org_session().get(Customer, customer_id)

    @staticmethod
    def get_all_customers(
        page: int = 1,
        per_page: int = 50,
        search: str | None = None,
        year: int | None = None,  # noqa: ARG004
        sort_by: str | None = None,
        sort_order: str | None = None,
    ) -> tuple[list[Customer], int]:
        """Get all customers with pagination, optional search and sort."""
        stmt = select(Customer)

        if search:
            stmt = stmt.where(
                or_(
                    ilike_contains(Customer.first_name, search),
                    ilike_contains(Customer.last_name, search),
                    ilike_contains(Customer.phone, search),
                    ilike_contains(Customer.email, search),
                    ilike_contains(Customer.notes, search),
                    ilike_contains(Customer.street, search),
                    ilike_contains(Customer.city, search),
                    ilike_contains(Customer.postal_code, search),
                )
            )

        stmt = apply_sort(
            stmt,
            CUSTOMER_SORTABLE_FIELDS,
            sort_by,
            sort_order,
            default=(Customer.last_name, Customer.first_name),
        )

        pagination = SelectPagination(
            select=stmt,
            session=get_current_org_session(),
            page=page,
            per_page=per_page,
            error_out=False,
        )

        return cast("list[Customer]", pagination.items), pagination.total or 0

    @staticmethod
    def update_customer(
        customer_id: int,
        first_name: str | None = None,
        last_name: str | None = None,
        email: str | None = None,
        phone: str | None = None,
        street: str | None = None,
        city: str | None = None,
        postal_code: str | None = None,
        notes: str | None = None,
    ) -> Customer:
        """Update customer information."""
        session = get_current_org_session()
        customer = session.get(Customer, customer_id)
        if not customer:
            raise NotFoundError(f"Customer with ID {customer_id} not found", error_code="customer.not_found")

        if first_name is not None:
            customer.first_name = first_name.strip()
        if last_name is not None:
            customer.last_name = last_name.strip()
        if email is not None:
            customer.email = email.strip() if email else None
        if phone is not None:
            customer.phone = phone.strip() if phone else None
        if street is not None:
            customer.street = street.strip() if street else None
        if city is not None:
            customer.city = city.strip() if city else None
        if postal_code is not None:
            customer.postal_code = postal_code.strip() if postal_code else None
        if notes is not None:
            customer.notes = notes.strip() if notes else None

        session.commit()
        return customer

    @staticmethod
    def delete_customer(customer_id: int, organization_id: uuid.UUID) -> DeletionOutcome:
        """Delete a customer, or anonymize it if it has drawn-year winning numbers (#985).

        See ``customer_deletion.delete_or_anonymize_customer``.
        """
        return delete_or_anonymize_customer(
            get_current_org_session(), organization_id, customer_id
        )

    @staticmethod
    def add_winning_number(customer_id: int, number: int, year: int) -> WinningNumber:
        """Add a winning number to a customer."""
        return WinningNumberService.add_winning_number(customer_id, number, year)

    @staticmethod
    def remove_winning_number(winning_number_id: int) -> bool:
        """Remove a winning number from a customer."""
        return WinningNumberService.remove_winning_number(winning_number_id)

    @staticmethod
    def get_winning_numbers_by_year(year: int) -> list[WinningNumber]:
        """Get all winning numbers for a specific year."""
        return WinningNumberService.get_winning_numbers_by_year(year)

    @staticmethod
    def get_customer_by_winning_number(number: int, year: int) -> Customer | None:
        """Get customer by winning number and year."""
        return WinningNumberService.get_customer_by_winning_number(number, year)

    @staticmethod
    def reassign_winning_number(
        number: int, year: int, new_customer_id: int | None
    ) -> WinningNumber:
        """Reassign a winning number to a different customer or unassign it."""
        return WinningNumberService.reassign_winning_number(
            number, year, new_customer_id
        )
