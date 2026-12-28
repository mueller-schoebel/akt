"""Tests for the QR code renderers."""

import io

from openpyxl.drawing.image import Image as XLImage
from PIL import Image

from app.features.tombola.export.domain.qr_image import (
    render_qr_image,
    render_qr_png_bytes,
    render_qr_svg_bytes,
)

URL = "https://example.com/kunde/test-org/claim/abc-123?number=7"


def test_render_qr_image_returns_an_openpyxl_image():
    """The function returns a usable openpyxl Image, not a raw PIL image."""
    image = render_qr_image(URL)

    assert isinstance(image, XLImage)
    assert image.width == 90
    assert image.height == 90


def test_render_qr_png_bytes_is_a_square_png():
    """The PNG download is a valid, square image large enough to print."""
    content = render_qr_png_bytes(URL)

    assert content.startswith(b"\x89PNG")
    with Image.open(io.BytesIO(content)) as image:
        assert image.width == image.height
        assert image.width >= 250


def test_render_qr_svg_bytes_is_an_svg_document():
    """The SVG download is a standalone SVG document."""
    content = render_qr_svg_bytes(URL)

    assert b"<svg" in content
    assert b"<path" in content
