"""Removal of donor logo folders of organizations that no longer exist.

Paths are built here instead of via `DonatorLogoService`, whose helpers
create missing directories.
"""

import os
import shutil
import uuid
from collections.abc import Callable

from flask import current_app

_PREFIX = "org_"


def _logos_root() -> str:
    """Return the donor logo root without creating it."""
    return os.path.join(current_app.instance_path, "uploads", "donator_logos")


def remove_org_logos(organization_id: uuid.UUID) -> None:
    """Delete an organization's logo folder. A missing folder is a no-op.

    Args:
        organization_id: The organization whose folder is removed.

    Raises:
        OSError: If the folder cannot be removed or is a symlink.
    """
    try:
        shutil.rmtree(os.path.join(_logos_root(), f"{_PREFIX}{organization_id}"))
    except FileNotFoundError:
        # Never had a logo, or another worker's job was faster.
        return


def find_leftover_org_logos(
    existing_ids: Callable[[], set[uuid.UUID]],
) -> list[uuid.UUID]:
    """Find logo folders whose organization does not exist any more.

    Args:
        existing_ids: Returns the ids of all organizations, soft-deleted ones
            included. Called after the folders are listed, so an organization
            created in between is not mistaken for a leftover.

    Returns:
        Organization ids of the leftover folders. Entries that are not real
        directories named ``org_<uuid>`` are ignored.
    """
    try:
        with os.scandir(_logos_root()) as entries:
            names = [e.name for e in entries if e.is_dir(follow_symlinks=False)]
    except FileNotFoundError:
        return []
    found = [org_id for name in names if (org_id := _parse_folder_name(name))]
    known = existing_ids()
    return sorted(org_id for org_id in found if org_id not in known)


def _parse_folder_name(name: str) -> uuid.UUID | None:
    """Return the id in ``org_<uuid>`` (canonical spelling only), else None."""
    try:
        org_id = uuid.UUID(name.removeprefix(_PREFIX))
    except ValueError:
        return None
    return org_id if name == f"{_PREFIX}{org_id}" else None
