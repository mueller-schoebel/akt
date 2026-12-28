"""Donor logo files of anonymized donors (#861).

``donators.logo_path`` survives the scrub until the file behind it has been
removed, so a removal that failed (disk error, permissions) is retried by
the next run. A stored path outside ``org_<organization_id>/`` is never
followed: the file is left alone, the reference kept and a security
warning logged for a human to look at.
"""

import logging
import os
import uuid
from collections.abc import Iterable

from sqlalchemy import update
from sqlalchemy.orm import Session

from app.core.shared.exceptions import ValidationError
from app.features.membership.donator.domain.logo_service import DonatorLogoService
from app.features.membership.donator.domain.models import Donator
from app.features.membership.organization.domain.retention_candidates import (
    ANONYMIZED_PLACEHOLDER,
)

audit_logger = logging.getLogger("retention.audit")


def logo_paths(session: Session, ids: Iterable[int]) -> dict[int, str]:
    """Capture the stored logo paths of donors before ``logo_path`` is cleared.

    Args:
        session: Session of the organization.
        ids: Donator ids.

    Returns:
        Donator id to stored ``logo_path``, only for donors that have one.
    """
    ids = list(ids)
    if not ids:
        return {}
    rows = session.query(Donator.id, Donator.logo_path).filter(
        Donator.id.in_(ids), Donator.logo_path.isnot(None)
    )
    return dict(rows.all())


def anonymized_with_logo(session: Session) -> list[int]:
    """Already anonymized donors whose logo file was not removed yet.

    Args:
        session: Session of the organization.

    Returns:
        Their donator ids.
    """
    rows = session.query(Donator.id).filter(
        Donator.name == ANONYMIZED_PLACEHOLDER, Donator.logo_path.isnot(None)
    )
    return [row[0] for row in rows]


def clear_logo_paths(session: Session, ids: Iterable[int]) -> None:
    """Clear ``logo_path`` on donors whose file is gone (caller commits).

    Args:
        session: Session of the organization.
        ids: Donator ids.
    """
    ids = list(ids)
    if ids:
        session.execute(
            update(Donator).where(Donator.id.in_(ids)).values(logo_path=None)
        )


def remove_logo_files(
    organization_id: uuid.UUID, paths: dict[int, str]
) -> tuple[list[int], list[int]]:
    """Delete captured logo files of one organization from disk.

    Args:
        organization_id: The organization the donors belong to; every path
            must lie directly in its ``org_<id>/`` folder.
        paths: Donator id to stored ``logo_path``.

    Returns:
        ``(removed, failed)`` donator ids. ``removed`` includes files that
        were already gone; ``failed`` covers I/O errors and refused paths,
        whose ``logo_path`` must stay for the next run or a human.
    """
    expected_dir = f"org_{organization_id}"
    removed: list[int] = []
    failed: list[int] = []
    for donator_id, path in paths.items():
        if os.path.dirname(path) != expected_dir:
            failed.append(donator_id)
            audit_logger.warning(
                "retention: SECURITY logo path outside the org folder, not deleted",
                extra={
                    "organization_id": str(organization_id),
                    "donator_id": donator_id,
                },
            )
            continue
        try:
            absolute_path = DonatorLogoService.resolve_logo_path(path)
            if os.path.exists(absolute_path):
                os.remove(absolute_path)
        except (OSError, ValidationError):
            failed.append(donator_id)
            audit_logger.exception(
                "retention: logo file not removed, retried next run",
                extra={
                    "organization_id": str(organization_id),
                    "donator_id": donator_id,
                },
            )
        else:
            removed.append(donator_id)
    return removed, failed
