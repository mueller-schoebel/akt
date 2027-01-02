"""Deletion of a donator, refused while the donator still has items."""

import logging
import os
from contextlib import suppress

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.core.shared.db.org_context import get_current_org_session
from app.core.shared.exceptions import AlreadyExistsError
from app.features.membership.donator.domain.logo_service import DonatorLogoService
from app.features.tombola.item.domain.donator_single_day import lock_donator
from app.features.tombola.item.domain.item_model import Item

logger = logging.getLogger(__name__)


def _has_items_error() -> AlreadyExistsError:
    """The conflict for deleting a donator that still has items."""
    return AlreadyExistsError(
        "The donator still has items and cannot be deleted",
        error_code="donator.has_items",
    )


def _remove_logo_file(donator_id: int, logo_path: str) -> None:
    """Remove the logo file of a deleted donator; failures are only logged."""
    try:
        with suppress(FileNotFoundError):
            os.remove(DonatorLogoService.resolve_logo_path(logo_path))
    except Exception:
        logger.exception("Failed to delete logo file of deleted donator %s", donator_id)


def delete_donator(donator_id: int) -> None:
    """Delete a donator and its logo file.

    The file is removed after the row is gone, so a refused delete keeps it.
    An orphaned file is preferable to refusing to delete the donator.

    Args:
        donator_id: The donator to delete.

    Raises:
        NotFoundError: ``donator.not_found``.
        AlreadyExistsError: ``donator.has_items`` (409) if an item of any
            year belongs to the donator.
        LockTimeoutError: ``donator.busy`` if the donator or one of its
            items is being changed by another request.
    """
    session = get_current_org_session()
    # Item writes lock the donator too, so no item can be added after the check.
    donator = lock_donator(donator_id, for_switch=True)
    if session.scalar(select(Item.id).where(Item.donator_id == donator_id).limit(1)):
        raise _has_items_error()
    logo_path = donator.logo_path

    try:
        session.delete(donator)
        session.commit()
    except IntegrityError as e:
        session.rollback()
        raise _has_items_error() from e

    if logo_path:
        _remove_logo_file(donator_id, logo_path)
