"""Donator service for business logic related to donators."""

import logging
from typing import cast

from flask_sqlalchemy.pagination import SelectPagination
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app import db
from app.core.shared.db.org_context import get_current_org_session
from app.core.shared.exceptions import DatabaseError, NotFoundError
from app.core.shared.utils.like_escape import ilike_contains
from app.core.shared.utils.sorting import SortableFields, apply_sort
from app.core.shared.utils.validation import validate_email, validate_phone
from app.features.membership.donator.domain.models import Donator
from app.features.membership.donator.domain.website_url import normalize_website_url
from app.features.tombola.item.domain.donator_single_day import (
    switch_donator_single_day,
)

logger = logging.getLogger(__name__)

DONATOR_SORTABLE_FIELDS: SortableFields = {
    "name": Donator.name,
    "city": Donator.city,
    "phone": Donator.phone,
    "email": Donator.email,
}


class DonatorService:
    """Service class for donator-related operations."""

    @staticmethod
    def create_donator(
        name: str,
        street: str | None = None,
        house_number: str | None = None,
        city: str | None = None,
        postal_code: str | None = None,
        phone: str | None = None,
        email: str | None = None,
        notes: str | None = None,
        website_url: str | None = None,
        raffle_items_on_single_day: bool = False,
    ) -> Donator:
        """Create a new donator."""
        if email:
            validate_email(email)
        if phone:
            validate_phone(phone)
        website_url = normalize_website_url(website_url) if website_url is not None else None

        donator = Donator(
            name=name,
            street=street,
            house_number=house_number,
            city=city,
            postal_code=postal_code,
            phone=phone,
            email=email,
            notes=notes,
            website_url=website_url,
            raffle_items_on_single_day=raffle_items_on_single_day,
        )

        session = get_current_org_session()
        try:
            session.add(donator)
            session.commit()
        except IntegrityError as e:
            session.rollback()
            raise DatabaseError("Error creating donator", error_code="donator.create_failed") from e
        else:
            return donator

    @staticmethod
    def get_donator(donator_id: int) -> Donator | None:
        """Get donator by ID."""
        return get_current_org_session().get(Donator, donator_id)

    @staticmethod
    def get_all_donators(
        page: int = 1,
        per_page: int = 50,
        search: str | None = None,
        sort_by: str | None = None,
        sort_order: str | None = None,
    ) -> tuple[list[Donator], int]:
        """Get all donators with pagination, optional search and sort."""
        stmt = select(Donator)

        if search:
            stmt = stmt.where(
                db.or_(
                    ilike_contains(Donator.name, search),
                    ilike_contains(Donator.street, search),
                    ilike_contains(Donator.city, search),
                    ilike_contains(Donator.postal_code, search),
                    ilike_contains(Donator.phone, search),
                    ilike_contains(Donator.email, search),
                )
            )
        stmt = apply_sort(stmt, DONATOR_SORTABLE_FIELDS, sort_by, sort_order, default=Donator.name)

        pagination = SelectPagination(
            select=stmt,
            session=get_current_org_session(),
            page=page,
            per_page=per_page,
            error_out=False,
        )

        return cast("list[Donator]", pagination.items), pagination.total or 0

    @staticmethod
    def update_donator(
        donator_id: int,
        name: str | None = None,
        street: str | None = None,
        house_number: str | None = None,
        city: str | None = None,
        postal_code: str | None = None,
        phone: str | None = None,
        email: str | None = None,
        notes: str | None = None,
        website_url: str | None = None,
        raffle_items_on_single_day: bool | None = None,
        can_edit_items: bool = False,
    ) -> tuple[Donator, int]:
        """Update donator information; also returns how many block assignments were removed."""
        donator = DonatorService.get_donator(donator_id)
        if not donator:
            raise NotFoundError("Donator not found", error_code="donator.not_found")

        if email:
            validate_email(email)
        if phone:
            validate_phone(phone)
        # Validated before any field changes; a blank value clears the URL.
        new_website_url = donator.website_url if website_url is None else normalize_website_url(website_url)
        removed = switch_donator_single_day(
            donator, raffle_items_on_single_day, can_edit_items=can_edit_items
        )

        if name is not None:
            donator.name = name
        if street is not None:
            donator.street = street
        if house_number is not None:
            donator.house_number = house_number
        if city is not None:
            donator.city = city
        if postal_code is not None:
            donator.postal_code = postal_code
        if phone is not None:
            donator.phone = phone
        if email is not None:
            donator.email = email
        if notes is not None:
            donator.notes = notes
        donator.website_url = new_website_url

        session = get_current_org_session()
        try:
            session.commit()
        except IntegrityError as e:
            session.rollback()
            raise DatabaseError("Error updating donator", error_code="donator.update_failed") from e
        else:
            return donator, removed

    @staticmethod
    def delete_donator(donator_id: int) -> bool:
        """Delete a donator.

        Best-effort deletes the donator's logo file (if any) from disk
        before removing the row: once the row is gone, `logo_path` is lost
        and the file could never be found or cleaned up again. A failure
        while removing the logo file (e.g. a filesystem error) is logged
        and swallowed rather than blocking the donator deletion — losing
        track of an orphaned file is preferable to refusing to delete the
        donator.
        """
        donator = DonatorService.get_donator(donator_id)
        if not donator:
            raise NotFoundError("Donator not found", error_code="donator.not_found")

        if donator.logo_path:
            # Local import: logo_service.py doesn't import from this module,
            # so this is safe at module level too, but keeping it local here
            # avoids any future risk of a circular import as the two grow.
            from app.features.membership.donator.domain.logo_service import (
                DonatorLogoService,
            )

            try:
                DonatorLogoService.delete_logo(donator_id)
            except Exception:
                logger.exception(
                    "Failed to delete logo file for donator %s before deleting the donator row",
                    donator_id,
                )

        session = get_current_org_session()
        try:
            session.delete(donator)
            session.commit()
        except IntegrityError as e:
            session.rollback()
            raise DatabaseError("Error deleting donator", error_code="donator.delete_failed") from e
        else:
            return True
