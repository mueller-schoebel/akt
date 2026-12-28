"""Tests for the donator logo routes."""

import io
from unittest.mock import MagicMock, patch

import pytest
from PIL import Image


def _png_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (1, 1)).save(buf, format="PNG")
    return buf.getvalue()


def _clean_clamd_mock():
    mock_client = MagicMock()
    mock_client.instream.return_value = {"stream": ("OK", None)}
    return mock_client


@pytest.fixture
def donator(client, admin_auth_headers):
    """Create a donator via the API in the admin's organization and return it."""
    response = client.post(
        "/api/donators/",
        json={"name": "Logo Test Donator"},
        headers=admin_auth_headers,
    )
    assert response.status_code == 201
    return response.get_json()


@pytest.fixture
def other_org_donator(app):
    """Create a donator in a second, independent organization's schema.

    Donator storage is schema-per-org (see `app/core/shared/db/org_engine.py`),
    so a donator id created here is invisible to `admin_auth_headers`'
    organization purely by virtue of living in a different Postgres schema
    — no application-level filtering is what's under test, the schema
    isolation itself is.
    """
    from flask import g

    from app.core.shared.db.org_engine import get_org_session
    from app.features.membership.donator.domain.services import DonatorService
    from app.features.membership.organization.domain.organization_service import (
        OrganizationService,
    )

    with app.app_context():
        organization, _admin = OrganizationService.create_organization(
            name="Other Verein e.V.",
            slug="other-logo-org",
            admin_username="otherlogoadmin",
            admin_email="otherlogoadmin@example.com",
            admin_password="OtherPass123!",
        )

        with app.test_request_context("/"):
            g.org_session = get_org_session(organization.id)
            donator = DonatorService.create_donator(name="Other Org Donator")
            return {"id": donator.id}


@patch("app.features.membership.donator.domain.logo_validation.clamd.ClamdNetworkSocket")
def test_upload_logo_requires_jwt(mock_clamd_cls, client, donator):
    response = client.post(
        f"/api/donators/{donator['id']}/logo",
        data={"file": (io.BytesIO(_png_bytes()), "logo.png")},
        content_type="multipart/form-data",
    )
    assert response.status_code == 401


@patch("app.features.membership.donator.domain.logo_validation.clamd.ClamdNetworkSocket")
def test_upload_logo_happy_path(
    mock_clamd_cls, client, admin_auth_headers, donator, tmp_path, app, monkeypatch
):
    mock_clamd_cls.return_value = _clean_clamd_mock()
    monkeypatch.setattr(app, "instance_path", str(tmp_path))
    response = client.post(
        f"/api/donators/{donator['id']}/logo",
        data={"file": (io.BytesIO(_png_bytes()), "logo.png")},
        headers=admin_auth_headers,
        content_type="multipart/form-data",
    )
    assert response.status_code == 200
    assert response.get_json()["has_logo"] is True


@patch("app.features.membership.donator.domain.logo_validation.clamd.ClamdNetworkSocket")
def test_get_logo_requires_jwt(mock_clamd_cls, client, donator):
    response = client.get(f"/api/donators/{donator['id']}/logo")
    assert response.status_code == 401


@patch("app.features.membership.donator.domain.logo_validation.clamd.ClamdNetworkSocket")
def test_get_logo_returns_404_when_no_logo(mock_clamd_cls, client, admin_auth_headers, donator):
    response = client.get(f"/api/donators/{donator['id']}/logo", headers=admin_auth_headers)
    assert response.status_code == 404
    assert response.get_json()["error_code"] == "donator.not_found"


@patch("app.features.membership.donator.domain.logo_validation.clamd.ClamdNetworkSocket")
def test_upload_then_get_logo_roundtrip(
    mock_clamd_cls, client, admin_auth_headers, donator, tmp_path, app, monkeypatch
):
    mock_clamd_cls.return_value = _clean_clamd_mock()
    monkeypatch.setattr(app, "instance_path", str(tmp_path))
    client.post(
        f"/api/donators/{donator['id']}/logo",
        data={"file": (io.BytesIO(_png_bytes()), "logo.png")},
        headers=admin_auth_headers,
        content_type="multipart/form-data",
    )
    response = client.get(f"/api/donators/{donator['id']}/logo", headers=admin_auth_headers)
    assert response.status_code == 200
    assert response.content_type == "image/png"
    assert "attachment" not in (response.headers.get("Content-Disposition") or "")


@patch("app.features.membership.donator.domain.logo_validation.clamd.ClamdNetworkSocket")
def test_upload_then_get_svg_logo_is_served_as_attachment(
    mock_clamd_cls, client, admin_auth_headers, donator, tmp_path, app, monkeypatch
):
    mock_clamd_cls.return_value = _clean_clamd_mock()
    monkeypatch.setattr(app, "instance_path", str(tmp_path))
    svg_bytes = b'<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"></svg>'
    client.post(
        f"/api/donators/{donator['id']}/logo",
        data={"file": (io.BytesIO(svg_bytes), "logo.svg")},
        headers=admin_auth_headers,
        content_type="multipart/form-data",
    )
    response = client.get(f"/api/donators/{donator['id']}/logo", headers=admin_auth_headers)
    assert response.status_code == 200
    assert response.content_type.startswith("image/svg+xml")
    assert "attachment" in (response.headers.get("Content-Disposition") or "")


@patch("app.features.membership.donator.domain.logo_validation.clamd.ClamdNetworkSocket")
def test_delete_logo(mock_clamd_cls, client, admin_auth_headers, donator, tmp_path, app, monkeypatch):
    mock_clamd_cls.return_value = _clean_clamd_mock()
    monkeypatch.setattr(app, "instance_path", str(tmp_path))
    client.post(
        f"/api/donators/{donator['id']}/logo",
        data={"file": (io.BytesIO(_png_bytes()), "logo.png")},
        headers=admin_auth_headers,
        content_type="multipart/form-data",
    )
    response = client.delete(f"/api/donators/{donator['id']}/logo", headers=admin_auth_headers)
    assert response.status_code == 204

    get_response = client.get(f"/api/donators/{donator['id']}/logo", headers=admin_auth_headers)
    assert get_response.status_code == 404


def test_upload_logo_rejects_oversized_file(client, admin_auth_headers, donator):
    response = client.post(
        f"/api/donators/{donator['id']}/logo",
        data={"file": (io.BytesIO(b"x" * (2 * 1024 * 1024 + 1)), "logo.png")},
        headers=admin_auth_headers,
        content_type="multipart/form-data",
    )
    assert response.status_code == 400
    assert response.get_json()["error_code"] == "donator.logo_too_large"


def test_get_logo_404s_for_donator_in_another_org(client, admin_auth_headers, other_org_donator):
    response = client.get(f"/api/donators/{other_org_donator['id']}/logo", headers=admin_auth_headers)
    assert response.status_code == 404


@patch("app.features.membership.donator.domain.logo_validation.clamd.ClamdNetworkSocket")
def test_get_logo_sets_csp_and_nosniff_headers_for_svg(
    mock_clamd_cls, client, admin_auth_headers, donator, tmp_path, app, monkeypatch
):
    mock_clamd_cls.return_value = _clean_clamd_mock()
    monkeypatch.setattr(app, "instance_path", str(tmp_path))
    svg_bytes = b'<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"></svg>'
    client.post(
        f"/api/donators/{donator['id']}/logo",
        data={"file": (io.BytesIO(svg_bytes), "logo.svg")},
        headers=admin_auth_headers,
        content_type="multipart/form-data",
    )
    response = client.get(f"/api/donators/{donator['id']}/logo", headers=admin_auth_headers)
    assert response.status_code == 200
    assert response.headers.get("Content-Security-Policy") == "default-src 'none'; sandbox"
    assert response.headers.get("X-Content-Type-Options") == "nosniff"


@patch("app.features.membership.donator.domain.logo_validation.clamd.ClamdNetworkSocket")
def test_get_logo_sets_csp_and_nosniff_headers_for_png(
    mock_clamd_cls, client, admin_auth_headers, donator, tmp_path, app, monkeypatch
):
    mock_clamd_cls.return_value = _clean_clamd_mock()
    monkeypatch.setattr(app, "instance_path", str(tmp_path))
    client.post(
        f"/api/donators/{donator['id']}/logo",
        data={"file": (io.BytesIO(_png_bytes()), "logo.png")},
        headers=admin_auth_headers,
        content_type="multipart/form-data",
    )
    response = client.get(f"/api/donators/{donator['id']}/logo", headers=admin_auth_headers)
    assert response.status_code == 200
    assert response.headers.get("Content-Security-Policy") == "default-src 'none'; sandbox"
    assert response.headers.get("X-Content-Type-Options") == "nosniff"


@patch("app.features.membership.donator.domain.logo_validation.clamd.ClamdNetworkSocket")
def test_upload_logo_accepts_a_file_at_its_size_limit(
    mock_clamd_cls, client, admin_auth_headers, donator, tmp_path, app, monkeypatch
):
    """A logo over the 1 MiB global body limit but within its own 2 MiB cap is accepted (F-5)."""
    from app.features.membership.donator.domain.logo_validation import (
        MAX_LOGO_SIZE_BYTES,
    )

    mock_clamd_cls.return_value = _clean_clamd_mock()
    monkeypatch.setattr(app, "instance_path", str(tmp_path))
    png = _png_bytes()
    padded = png + b"\0" * (MAX_LOGO_SIZE_BYTES - len(png))

    response = client.post(
        f"/api/donators/{donator['id']}/logo",
        data={"file": (io.BytesIO(padded), "logo.png")},
        headers=admin_auth_headers,
        content_type="multipart/form-data",
    )

    assert response.status_code == 200, response.get_json()


def test_upload_logo_refuses_a_body_far_over_its_limit_with_413(client, admin_auth_headers, donator):
    response = client.post(
        f"/api/donators/{donator['id']}/logo",
        data={"file": (io.BytesIO(b"x" * (3 * 1024 * 1024)), "logo.png")},
        headers=admin_auth_headers,
        content_type="multipart/form-data",
    )

    assert response.status_code == 413
    assert response.get_json()["error_code"] == "request.too_large"
