"""Donator logo validation: format checks and ClamAV virus scanning.

Split out of `logo_service.py` (2026-09-18) to keep that file under the
repo's 200-line-per-file limit (scripts/check_file_lengths.py) without
suppressing that check — see mypy.ini's header comment for the same
pattern applied to a different file. `logo_service.py` keeps the public
`DonatorLogoService` orchestration; this module holds the pure
validation/scanning logic it calls into.
"""

from __future__ import annotations

import io

# Only used for the `ParseError` exception type below — actual SVG parsing
# goes through `defusedxml.ElementTree.fromstring`, not this stdlib parser.
# nosec B405 review 2027-04-15 (AT-250).
from xml.etree import ElementTree as ET  # nosec B405

import clamd
import defusedxml.ElementTree as defused_ET  # noqa: N812 -- conventional alias for the stdlib-mirroring module
from defusedxml.common import DefusedXmlException
from flask import current_app
from PIL import Image, UnidentifiedImageError

from app.core.shared.exceptions import DatabaseError, ValidationError

MAX_LOGO_SIZE_BYTES = 2 * 1024 * 1024
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "svg"}
_PILLOW_FORMATS = {"png": "PNG", "jpg": "JPEG", "jpeg": "JPEG"}
_SVG_ROOT_TAG = "{http://www.w3.org/2000/svg}svg"


def validate_svg(raw: bytes) -> None:
    """Parse `raw` as XML and confirm it's an SVG root element.

    Uses `defusedxml` rather than the bare stdlib parser: bare
    `xml.etree.ElementTree` blocks *external* entity resolution (so
    it's already safe from XXE/file-disclosure) but still expands
    internally-declared entities before ElementTree ever sees the
    result — a "billion laughs" SVG can expand from a few hundred
    bytes to gigabytes in memory, well before the 2MB upload cap ever
    gets a chance to reject it. `defusedxml.ElementTree.fromstring`'s
    defaults (`forbid_entities=True`, `forbid_external=True`) reject
    any DOCTYPE that declares or references an entity at all, closing
    that gap outright rather than trying to bound the expansion.

    Args:
        raw: The uploaded file's bytes.

    Raises:
        ValidationError: If the bytes aren't well-formed XML, declare
            a forbidden DTD/entity, or the root element isn't an SVG
            root (`donator.logo_invalid_format`).
    """
    try:
        root = defused_ET.fromstring(raw)
    except (ET.ParseError, DefusedXmlException) as e:
        raise ValidationError(
            "Uploaded file is not valid XML/SVG", error_code="donator.logo_invalid_format"
        ) from e
    if root.tag != _SVG_ROOT_TAG:
        raise ValidationError(
            "Uploaded file is not a valid SVG", error_code="donator.logo_invalid_format"
        )


def validate_raster(raw: bytes, ext: str) -> None:
    """Verify `raw` is a genuine image matching `ext` (PNG/JPEG).

    Args:
        raw: The uploaded file's bytes.
        ext: The lowercased file extension (`png`, `jpg`, or `jpeg`).

    Raises:
        ValidationError: If the bytes aren't a valid image (including a
            truncated/corrupted file or a decompression-bomb-sized
            one), or the actual image format doesn't match `ext`
            (`donator.logo_invalid_format`).
    """
    try:
        Image.open(io.BytesIO(raw)).verify()
        actual_format = Image.open(io.BytesIO(raw)).format
    except (
        UnidentifiedImageError,
        OSError,
        SyntaxError,
        Image.DecompressionBombError,
    ) as e:
        # Pillow doesn't raise a single exception type for "not a valid
        # image": UnidentifiedImageError covers content it can't
        # recognize at all, but a truncated/corrupted file of a
        # recognized format raises a bare OSError or SyntaxError from
        # `.verify()`, and an oversized raster raises
        # DecompressionBombError — all of these are "this isn't a
        # usable image", not a scanner/server error.
        raise ValidationError(
            "Uploaded file is not a valid image", error_code="donator.logo_invalid_format"
        ) from e
    if actual_format != _PILLOW_FORMATS[ext]:
        raise ValidationError(
            f"File extension '{ext}' does not match actual image format '{actual_format}'",
            error_code="donator.logo_invalid_format",
        )


def scan_for_viruses(raw: bytes) -> None:
    """Send `raw` to the ClamAV daemon and raise on infection or unreachability.

    Args:
        raw: The bytes to scan.

    Raises:
        ValidationError: If ClamAV reports an infected file
            (`donator.logo_infected`).
        DatabaseError: If the scanner can't be reached, errors, or
            returns anything other than an affirmative clean verdict
            (`donator.logo_scan_unavailable`) — this is an allowlist
            (require "OK"), not a denylist (reject only "FOUND"): a
            missing, malformed, or per-file-error response must be a
            hard failure, never a silent skip that lets an unscanned
            file through.
    """
    try:
        client = clamd.ClamdNetworkSocket(
            host=current_app.config["CLAMAV_HOST"], port=current_app.config["CLAMAV_PORT"]
        )
        result = client.instream(io.BytesIO(raw))
    except (clamd.ClamdError, OSError) as e:
        # clamd.ClamdError is the base of ConnectionError as well as
        # BufferTooLongError/ResponseError — all of these mean "no
        # trustworthy verdict was obtained", which must fail closed
        # exactly like an unreachable daemon.
        raise DatabaseError(
            "ClamAV scanner unreachable", error_code="donator.logo_scan_unavailable"
        ) from e

    if not result or "stream" not in result:
        raise DatabaseError(
            "ClamAV returned no verdict", error_code="donator.logo_scan_unavailable"
        )
    status, signature = result["stream"]
    if status == "FOUND":
        raise ValidationError(
            f"Uploaded file is infected: {signature}", error_code="donator.logo_infected"
        )
    if status != "OK":
        raise DatabaseError(
            f"ClamAV scan error: {status} {signature}",
            error_code="donator.logo_scan_unavailable",
        )
