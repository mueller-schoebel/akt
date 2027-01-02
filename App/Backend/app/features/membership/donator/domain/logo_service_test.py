"""Tests for DonatorLogoService.

DonatorLogoService (like DonatorService) resolves its session via
get_current_org_session(), which reads g.org_session set by the
before_request hook for a real request — a bare app.app_context() has none
(see app/features/membership/customer/domain/services_test.py's module
docstring for the same issue elsewhere in this suite). The `org_context`
fixture below pushes a request context and sets g.org_session by hand,
mirroring the pattern already used by `test_customer`/
organization_stats_service_test.py, so the service methods under test can
be called directly instead of only through the real HTTP API.
"""

import io
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from unittest.mock import MagicMock, patch

import pytest
from flask import g
from sqlalchemy.orm import Session
from werkzeug.datastructures import FileStorage

from app.core.shared.db.org_engine import get_org_session
from app.core.shared.exceptions import (
    AlreadyExistsError,
    DatabaseError,
    NotFoundError,
    ValidationError,
)
from app.features.membership.donator.domain import logo_validation
from app.features.membership.donator.domain.logo_service import DonatorLogoService
from app.features.membership.donator.domain.services import DonatorService
from app.features.tombola.item.domain.item_model import Item

# Storage-path org id used by upload_logo's `organization_id` parameter.
# This is intentionally independent of `test_organization`'s real id: that
# fixture's org backs the DB session (via `org_context`) that the donator
# row lives in, while `organization_id` here only feeds the filesystem
# path DonatorLogoService writes to (see logo_service.py's `_org_dir`) —
# the two are unrelated inputs in the real service, so keeping them
# distinct in the tests catches any accidental coupling between them.
ORG_ID = uuid.UUID("11111111-1111-1111-1111-111111111111")


def _png_bytes(size: int = 1) -> bytes:
    """A minimal valid `size`x`size` PNG."""
    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", (size, size), color=(255, 0, 0)).save(buf, format="PNG")
    return buf.getvalue()


def _jpeg_bytes(size: int = 2) -> bytes:
    """A minimal valid `size`x`size` JPEG."""
    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", (size, size), color=(0, 255, 0)).save(buf, format="JPEG")
    return buf.getvalue()


def _billion_laughs_svg() -> bytes:
    """A well-formed-looking SVG whose DOCTYPE declares nested entity expansion.

    A real "billion laughs" payload would nest many more levels; a couple
    of levels is enough to prove `defusedxml` rejects the DOCTYPE outright
    (see logo_validation.py's `validate_svg` docstring) without this test
    actually having to allocate the expanded output.
    """
    return (
        b'<?xml version="1.0"?>\n'
        b"<!DOCTYPE svg [\n"
        b'<!ENTITY a "aaaaaaaaaa">\n'
        b'<!ENTITY b "&a;&a;&a;&a;&a;&a;&a;&a;&a;&a;">\n'
        b"]>\n"
        b'<svg xmlns="http://www.w3.org/2000/svg">&b;</svg>'
    )


def _clean_clamd_mock() -> MagicMock:
    mock_client = MagicMock()
    mock_client.instream.return_value = {"stream": ("OK", None)}
    return mock_client


@pytest.fixture
def org_context(app, test_organization):
    """A context manager pushing an app+request context with `g.org_session` set.

    Yields the org-scoped `Session` so tests can use it directly (e.g. to
    fetch/mutate a `Donator` row) without a second lookup.
    """

    @contextmanager
    def _ctx() -> Iterator[Session]:
        with app.app_context(), app.test_request_context("/"):
            g.org_session = get_org_session(test_organization["id"])
            yield g.org_session

    return _ctx


@pytest.fixture
def donator_id(org_context) -> int:
    """Create a Donator in the test organization's schema and return its id."""
    with org_context():
        return DonatorService.create_donator(name="Test Donator").id


def test_upload_logo_rejects_oversized_file(donator_id, org_context):
    big_file = FileStorage(stream=io.BytesIO(b"x" * (2 * 1024 * 1024 + 1)), filename="logo.png")
    with org_context(), pytest.raises(ValidationError) as exc_info:
        DonatorLogoService.upload_logo(donator_id, big_file, ORG_ID)
    assert exc_info.value.error_code == "donator.logo_too_large"


def test_upload_logo_rejects_invalid_extension(donator_id, org_context):
    bad_file = FileStorage(stream=io.BytesIO(_png_bytes()), filename="logo.gif")
    with org_context(), pytest.raises(ValidationError) as exc_info:
        DonatorLogoService.upload_logo(donator_id, bad_file, ORG_ID)
    assert exc_info.value.error_code == "donator.logo_invalid_format"
    assert str(exc_info.value) == "Unsupported file extension. Allowed: jpeg, jpg, png, svg"


def test_upload_logo_rejects_renamed_non_image_file(donator_id, org_context):
    fake_png = FileStorage(stream=io.BytesIO(b"not actually a png"), filename="logo.png")
    with org_context(), pytest.raises(ValidationError) as exc_info:
        DonatorLogoService.upload_logo(donator_id, fake_png, ORG_ID)
    assert exc_info.value.error_code == "donator.logo_invalid_format"


def test_upload_logo_rejects_malformed_svg():
    bad_svg = FileStorage(stream=io.BytesIO(b"<not-svg>broken"), filename="logo.svg")
    with pytest.raises(ValidationError) as exc_info:
        logo_validation.validate_svg(bad_svg.stream.read())
    assert exc_info.value.error_code == "donator.logo_invalid_format"


def test_upload_logo_accepts_valid_svg():
    good_svg = b'<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"></svg>'
    logo_validation.validate_svg(good_svg)  # no exception


def test_upload_logo_rejects_svg_entity_expansion_dos():
    with pytest.raises(ValidationError) as exc_info:
        logo_validation.validate_svg(_billion_laughs_svg())
    assert exc_info.value.error_code == "donator.logo_invalid_format"


def test_upload_logo_rejects_truncated_png(donator_id, org_context):
    """A truncated (but format-recognizable) PNG raises OSError from Pillow's .verify(), not UnidentifiedImageError."""
    truncated = _png_bytes(size=50)[:-20]
    bad_file = FileStorage(stream=io.BytesIO(truncated), filename="logo.png")
    with org_context(), pytest.raises(ValidationError) as exc_info:
        DonatorLogoService.upload_logo(donator_id, bad_file, ORG_ID)
    assert exc_info.value.error_code == "donator.logo_invalid_format"


def test_upload_logo_rejects_format_extension_mismatch(donator_id, org_context):
    """A genuine JPEG uploaded with a .png extension is rejected (real format check, not just extension allowlisting)."""
    mismatched_file = FileStorage(stream=io.BytesIO(_jpeg_bytes()), filename="logo.png")
    with org_context(), pytest.raises(ValidationError) as exc_info:
        DonatorLogoService.upload_logo(donator_id, mismatched_file, ORG_ID)
    assert exc_info.value.error_code == "donator.logo_invalid_format"


def test_resolve_safe_path_rejects_traversal_outside_uploads_root(app, monkeypatch, tmp_path):
    monkeypatch.setattr(app, "instance_path", str(tmp_path))
    with app.app_context(), pytest.raises(ValidationError) as exc_info:
        DonatorLogoService._resolve_safe_path(
            DonatorLogoService._uploads_root(), "../../../etc/passwd"
        )
    assert exc_info.value.error_code == "donator.logo_invalid_format"


def test_upload_logo_not_found_for_unknown_donator(app, test_organization, org_context):
    missing_id = -1
    good_file = FileStorage(stream=io.BytesIO(_png_bytes()), filename="logo.png")
    with org_context(), pytest.raises(NotFoundError) as exc_info:
        DonatorLogoService.upload_logo(missing_id, good_file, ORG_ID)
    assert exc_info.value.error_code == "donator.not_found"


@patch("app.features.membership.donator.domain.logo_validation.clamd.ClamdNetworkSocket")
def test_upload_logo_happy_path_writes_file_and_updates_logo_path(
    mock_clamd_cls, app, monkeypatch, donator_id, org_context, tmp_path
):
    mock_clamd_cls.return_value = _clean_clamd_mock()
    monkeypatch.setattr(app, "instance_path", str(tmp_path))
    good_file = FileStorage(stream=io.BytesIO(_png_bytes()), filename="logo.png")

    with org_context():
        updated = DonatorLogoService.upload_logo(donator_id, good_file, ORG_ID)
        assert updated.logo_path == f"org_{ORG_ID}/{donator_id}.png"

    written_path = tmp_path / "uploads" / "donator_logos" / f"org_{ORG_ID}" / f"{donator_id}.png"
    assert written_path.exists()


@patch("app.features.membership.donator.domain.logo_validation.clamd.ClamdNetworkSocket")
def test_upload_logo_accepts_valid_svg_end_to_end(
    mock_clamd_cls, app, monkeypatch, donator_id, org_context, tmp_path
):
    """A fresh SVG upload (not a replacement) succeeds through the full upload_logo path, not just _validate_svg directly."""
    mock_clamd_cls.return_value = _clean_clamd_mock()
    monkeypatch.setattr(app, "instance_path", str(tmp_path))
    good_svg = b'<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"></svg>'
    good_file = FileStorage(stream=io.BytesIO(good_svg), filename="logo.svg")

    with org_context():
        updated = DonatorLogoService.upload_logo(donator_id, good_file, ORG_ID)
        assert updated.logo_path == f"org_{ORG_ID}/{donator_id}.svg"

    written_path = tmp_path / "uploads" / "donator_logos" / f"org_{ORG_ID}" / f"{donator_id}.svg"
    assert written_path.exists()
    assert written_path.read_bytes() == good_svg


@patch("app.features.membership.donator.domain.logo_validation.clamd.ClamdNetworkSocket")
def test_upload_logo_rejects_infected_file_and_writes_nothing(
    mock_clamd_cls, app, monkeypatch, donator_id, org_context, tmp_path
):
    mock_client = MagicMock()
    mock_client.instream.return_value = {"stream": ("FOUND", "Eicar-Test-Signature")}
    mock_clamd_cls.return_value = mock_client
    monkeypatch.setattr(app, "instance_path", str(tmp_path))
    good_file = FileStorage(stream=io.BytesIO(_png_bytes()), filename="logo.png")

    with org_context(), pytest.raises(ValidationError) as exc_info:
        DonatorLogoService.upload_logo(donator_id, good_file, ORG_ID)

    assert exc_info.value.error_code == "donator.logo_infected"
    written_path = tmp_path / "uploads" / "donator_logos" / f"org_{ORG_ID}" / f"{donator_id}.png"
    assert not written_path.exists()


@patch("app.features.membership.donator.domain.logo_validation.clamd.ClamdNetworkSocket")
def test_upload_logo_raises_database_error_on_scanner_per_file_error_status(
    mock_clamd_cls, app, monkeypatch, donator_id, org_context, tmp_path
):
    """A per-file "ERROR" verdict (neither OK nor FOUND) must fail closed, not be silently treated as clean."""
    mock_client = MagicMock()
    mock_client.instream.return_value = {"stream": ("ERROR", "some reason")}
    mock_clamd_cls.return_value = mock_client
    monkeypatch.setattr(app, "instance_path", str(tmp_path))
    good_file = FileStorage(stream=io.BytesIO(_png_bytes()), filename="logo.png")

    with org_context(), pytest.raises(DatabaseError) as exc_info:
        DonatorLogoService.upload_logo(donator_id, good_file, ORG_ID)

    assert exc_info.value.error_code == "donator.logo_scan_unavailable"
    written_path = tmp_path / "uploads" / "donator_logos" / f"org_{ORG_ID}" / f"{donator_id}.png"
    assert not written_path.exists()


@patch("app.features.membership.donator.domain.logo_validation.clamd.ClamdNetworkSocket")
def test_upload_logo_raises_database_error_when_scanner_returns_no_verdict(
    mock_clamd_cls, app, monkeypatch, donator_id, org_context, tmp_path
):
    """An unexpected/empty response shape (no "stream" key, or None) must fail closed."""
    mock_client = MagicMock()
    mock_client.instream.return_value = None
    mock_clamd_cls.return_value = mock_client
    monkeypatch.setattr(app, "instance_path", str(tmp_path))
    good_file = FileStorage(stream=io.BytesIO(_png_bytes()), filename="logo.png")

    with org_context(), pytest.raises(DatabaseError) as exc_info:
        DonatorLogoService.upload_logo(donator_id, good_file, ORG_ID)

    assert exc_info.value.error_code == "donator.logo_scan_unavailable"
    written_path = tmp_path / "uploads" / "donator_logos" / f"org_{ORG_ID}" / f"{donator_id}.png"
    assert not written_path.exists()


@patch("app.features.membership.donator.domain.logo_validation.clamd.ClamdNetworkSocket")
def test_upload_logo_raises_database_error_when_scanner_unreachable(
    mock_clamd_cls, app, monkeypatch, donator_id, org_context, tmp_path
):
    import clamd as clamd_module

    mock_client = MagicMock()
    mock_client.instream.side_effect = clamd_module.ConnectionError("refused")
    mock_clamd_cls.return_value = mock_client
    monkeypatch.setattr(app, "instance_path", str(tmp_path))
    good_file = FileStorage(stream=io.BytesIO(_png_bytes()), filename="logo.png")

    with org_context(), pytest.raises(DatabaseError) as exc_info:
        DonatorLogoService.upload_logo(donator_id, good_file, ORG_ID)

    assert exc_info.value.error_code == "donator.logo_scan_unavailable"


@patch("app.features.membership.donator.domain.logo_validation.clamd.ClamdNetworkSocket")
def test_upload_logo_replaces_existing_file_with_different_extension(
    mock_clamd_cls, app, monkeypatch, donator_id, org_context, tmp_path
):
    mock_clamd_cls.return_value = _clean_clamd_mock()
    monkeypatch.setattr(app, "instance_path", str(tmp_path))
    svg_bytes = b'<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"></svg>'

    with org_context():
        DonatorLogoService.upload_logo(
            donator_id, FileStorage(stream=io.BytesIO(svg_bytes), filename="logo.svg"), ORG_ID
        )
        DonatorLogoService.upload_logo(
            donator_id, FileStorage(stream=io.BytesIO(_png_bytes()), filename="logo.png"), ORG_ID
        )

    old_path = tmp_path / "uploads" / "donator_logos" / f"org_{ORG_ID}" / f"{donator_id}.svg"
    new_path = tmp_path / "uploads" / "donator_logos" / f"org_{ORG_ID}" / f"{donator_id}.png"
    assert not old_path.exists()
    assert new_path.exists()


def test_delete_logo_removes_file_and_clears_logo_path(
    app, monkeypatch, donator_id, org_context, tmp_path
):
    monkeypatch.setattr(app, "instance_path", str(tmp_path))
    logo_dir = tmp_path / "uploads" / "donator_logos" / f"org_{ORG_ID}"
    logo_dir.mkdir(parents=True)
    logo_file = logo_dir / f"{donator_id}.png"
    logo_file.write_bytes(_png_bytes())

    with org_context() as session:
        donator = DonatorService.get_donator(donator_id)
        donator.logo_path = f"org_{ORG_ID}/{donator_id}.png"
        session.commit()

    with org_context() as session:
        DonatorLogoService.delete_logo(donator_id)
        donator = DonatorService.get_donator(donator_id)
        assert donator.logo_path is None

    assert not logo_file.exists()


def test_delete_logo_is_idempotent_when_no_logo_set(donator_id, org_context):
    with org_context():
        DonatorLogoService.delete_logo(donator_id)  # no exception


def test_delete_logo_not_found_for_unknown_donator(org_context):
    with org_context(), pytest.raises(NotFoundError) as exc_info:
        DonatorLogoService.delete_logo(-1)
    assert exc_info.value.error_code == "donator.not_found"


def test_get_logo_path_raises_not_found_when_no_logo(donator_id, org_context):
    with org_context(), pytest.raises(NotFoundError):
        DonatorLogoService.get_logo_path(donator_id)


@patch("app.features.membership.donator.domain.logo_validation.clamd.ClamdNetworkSocket")
def test_delete_donator_also_removes_logo_file_from_disk(
    mock_clamd_cls, app, monkeypatch, donator_id, org_context, tmp_path
):
    """Deleting a donator with a logo must also delete its logo file (AT-159 review finding).

    Otherwise `logo_path` is lost along with the row and the file on disk
    can never be found or cleaned up again.
    """
    mock_clamd_cls.return_value = _clean_clamd_mock()
    monkeypatch.setattr(app, "instance_path", str(tmp_path))
    good_file = FileStorage(stream=io.BytesIO(_png_bytes()), filename="logo.png")

    with org_context():
        DonatorLogoService.upload_logo(donator_id, good_file, ORG_ID)

    logo_path = tmp_path / "uploads" / "donator_logos" / f"org_{ORG_ID}" / f"{donator_id}.png"
    assert logo_path.exists()

    with org_context():
        DonatorService.delete_donator(donator_id)

    assert not logo_path.exists()


def test_delete_donator_without_logo_succeeds(donator_id, org_context):
    """A donator with no logo is deleted normally (no attempt to delete a nonexistent file)."""
    with org_context():
        assert DonatorService.delete_donator(donator_id) is True


@patch("app.features.membership.donator.domain.logo_validation.clamd.ClamdNetworkSocket")
def test_delete_donator_succeeds_even_if_logo_file_deletion_fails(
    mock_clamd_cls, app, monkeypatch, donator_id, org_context, tmp_path
):
    """A filesystem error while removing the logo file must not block the donator row's deletion."""
    mock_clamd_cls.return_value = _clean_clamd_mock()
    monkeypatch.setattr(app, "instance_path", str(tmp_path))
    good_file = FileStorage(stream=io.BytesIO(_png_bytes()), filename="logo.png")

    with org_context():
        DonatorLogoService.upload_logo(donator_id, good_file, ORG_ID)

    with (
        org_context(),
        patch(
            "app.features.membership.donator.domain.donator_deletion.os.remove",
            side_effect=PermissionError("simulated disk failure"),
        ),
    ):
        assert DonatorService.delete_donator(donator_id) is True

    with org_context():
        assert DonatorService.get_donator(donator_id) is None


@patch("app.features.membership.donator.domain.logo_validation.clamd.ClamdNetworkSocket")
def test_delete_donator_with_items_is_refused_and_keeps_the_logo(
    mock_clamd_cls, app, monkeypatch, donator_id, org_context, tmp_path
):
    """A donator with prizes is refused with its own conflict; row and logo stay untouched."""
    mock_clamd_cls.return_value = _clean_clamd_mock()
    monkeypatch.setattr(app, "instance_path", str(tmp_path))
    good_file = FileStorage(stream=io.BytesIO(_png_bytes()), filename="logo.png")

    with org_context():
        DonatorLogoService.upload_logo(donator_id, good_file, ORG_ID)
        g.org_session.add(Item(name="Prize", donator_id=donator_id, year=2025, unit_price=10))
        g.org_session.commit()

    with org_context(), pytest.raises(AlreadyExistsError) as exc_info:
        DonatorService.delete_donator(donator_id)
    assert exc_info.value.error_code == "donator.has_items"

    with org_context():
        donator = DonatorService.get_donator(donator_id)
        assert donator is not None
        assert donator.logo_path == f"org_{ORG_ID}/{donator_id}.png"
    assert (tmp_path / "uploads" / "donator_logos" / f"org_{ORG_ID}" / f"{donator_id}.png").exists()
