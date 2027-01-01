"""Donator logo upload service: format validation, ClamAV scan, storage.

Every upload passes size + real-format validation, then a mandatory ClamAV
scan (a missing/unreachable scanner is a hard failure, AT-159) before being
written to disk. Validation/scanning logic lives in `logo_validation.py`
(split out to keep this file under the repo's 200-line-per-file limit).
"""

from __future__ import annotations

import os
import uuid

from flask import current_app
from werkzeug.datastructures import FileStorage

from app.core.shared.db.org_context import get_current_org_session
from app.core.shared.exceptions import NotFoundError, ValidationError
from app.features.membership.donator.domain import logo_validation
from app.features.membership.donator.domain.logo_validation import (
    ALLOWED_EXTENSIONS,
    MAX_LOGO_SIZE_BYTES,
)
from app.features.membership.donator.domain.models import Donator


class DonatorLogoService:
    """Upload/delete/resolve a donator's logo file."""

    @staticmethod
    def _uploads_root() -> str:
        """Return (and create if needed) the absolute path to the donator-logos uploads root."""
        root = os.path.join(current_app.instance_path, "uploads", "donator_logos")
        os.makedirs(root, exist_ok=True)
        return root

    @staticmethod
    def _org_dir(organization_id: uuid.UUID) -> str:
        """Return (and create if needed) the absolute path to `organization_id`'s logo dir."""
        org_dir = os.path.join(DonatorLogoService._uploads_root(), f"org_{organization_id}")
        os.makedirs(org_dir, exist_ok=True)
        return org_dir

    @staticmethod
    def _resolve_safe_path(org_dir: str, filename: str) -> str:
        """Join `org_dir`/`filename`, asserting the result stays inside the uploads root.

        Args:
            org_dir: The org-scoped logo directory (already inside the
                uploads root).
            filename: The server-constructed target filename.

        Returns:
            The absolute filesystem path.

        Raises:
            ValidationError: If the resolved path escapes the uploads root
                (`donator.logo_invalid_format`).
        """
        uploads_root = os.path.abspath(DonatorLogoService._uploads_root())
        candidate = os.path.abspath(os.path.join(org_dir, filename))
        if not candidate.startswith(uploads_root + os.sep):
            raise ValidationError(
                "Resolved logo path escapes the uploads root",
                error_code="donator.logo_invalid_format",
            )
        return candidate

    @staticmethod
    def resolve_logo_path(logo_path: str) -> str:
        """Resolve a stored `logo_path` (e.g. ``org_<uuid>/<id>.<ext>``) to an absolute path.

        Args:
            logo_path: The donator's stored `logo_path` value.

        Returns:
            The absolute filesystem path.

        Raises:
            ValidationError: If the resolved path escapes the uploads root
                (`donator.logo_invalid_format`).
        """
        uploads_root = DonatorLogoService._uploads_root()
        directory = os.path.dirname(logo_path)
        filename = os.path.basename(logo_path)
        org_dir = os.path.join(uploads_root, directory) if directory else uploads_root
        return DonatorLogoService._resolve_safe_path(org_dir, filename)

    @staticmethod
    def upload_logo(
        donator_id: int, file_storage: FileStorage, organization_id: uuid.UUID
    ) -> Donator:
        """Validate, scan, and store a donator's logo, replacing any existing one.

        Args:
            donator_id: The donator to attach the logo to.
            file_storage: The uploaded file.
            organization_id: The acting org, used for the storage path.

        Returns:
            The updated `Donator`.

        Raises:
            NotFoundError: If the donator doesn't exist
                (`donator.not_found`).
            ValidationError: On size (`donator.logo_too_large`), format
                (`donator.logo_invalid_format`), or infection
                (`donator.logo_infected`).
            DatabaseError: If the virus scanner is unreachable
                (`donator.logo_scan_unavailable`).
        """
        session = get_current_org_session()
        donator = session.get(Donator, donator_id)
        if not donator:
            raise NotFoundError(
                "Donator not found", error_code="donator.not_found"
            )

        # Bounded read: one byte past the cap is enough to detect an
        # oversized file without materializing an unbounded upload.
        raw = file_storage.stream.read(MAX_LOGO_SIZE_BYTES + 1)
        if len(raw) > MAX_LOGO_SIZE_BYTES:
            raise ValidationError(
                "Logo file exceeds the 2MB size limit", error_code="donator.logo_too_large"
            )

        filename = file_storage.filename or ""
        ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
        if ext not in ALLOWED_EXTENSIONS:
            raise ValidationError(
                f"Unsupported file extension. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}",
                error_code="donator.logo_invalid_format",
            )

        if ext == "svg":
            logo_validation.validate_svg(raw)
        else:
            logo_validation.validate_raster(raw, ext)

        logo_validation.scan_for_viruses(raw)

        org_dir = DonatorLogoService._org_dir(organization_id)
        # Remove any stale logo with a different extension before writing the new one.
        for existing_ext in ALLOWED_EXTENSIONS:
            stale_path = DonatorLogoService._resolve_safe_path(
                org_dir, f"{donator_id}.{existing_ext}"
            )
            if os.path.exists(stale_path):
                os.remove(stale_path)

        target_path = DonatorLogoService._resolve_safe_path(org_dir, f"{donator_id}.{ext}")
        with open(target_path, "wb") as f:
            f.write(raw)

        donator.logo_path = f"org_{organization_id}/{donator_id}.{ext}"
        session.commit()
        return donator

    @staticmethod
    def delete_logo(donator_id: int) -> None:
        """Delete a donator's logo file (if any) and clear `logo_path`. Idempotent.

        Args:
            donator_id: The donator whose logo should be removed.

        Raises:
            NotFoundError: If the donator doesn't exist
                (`donator.not_found`).
        """
        session = get_current_org_session()
        donator = session.get(Donator, donator_id)
        if not donator:
            raise NotFoundError(
                "Donator not found", error_code="donator.not_found"
            )
        if donator.logo_path:
            absolute_path = DonatorLogoService.resolve_logo_path(donator.logo_path)
            if os.path.exists(absolute_path):
                os.remove(absolute_path)
            donator.logo_path = None
            session.commit()

    @staticmethod
    def get_logo_path(donator_id: int) -> str:
        """Resolve the absolute filesystem path to a donator's logo.

        Args:
            donator_id: The donator whose logo to resolve.

        Returns:
            The absolute filesystem path to the logo file.

        Raises:
            NotFoundError: If the donator or its logo doesn't exist
                (`donator.not_found`).

        Note:
            This only validates SVG *format*, not *content safety* — a
            validated `.svg` may still contain `<script>` content.
            `logo_routes.py`'s `get` mitigates via `as_attachment=True`
            for `.svg` plus a restrictive CSP/`nosniff` on every response.
        """
        session = get_current_org_session()
        donator = session.get(Donator, donator_id)
        if not donator or not donator.logo_path:
            raise NotFoundError(
                "No logo found for this donator", error_code="donator.not_found"
            )
        return DonatorLogoService.resolve_logo_path(donator.logo_path)
