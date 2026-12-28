"""Renders claim-URL QR codes as PNG/SVG bytes and as openpyxl images (HAP-48)."""

import io

import qrcode
import qrcode.image.pil
import qrcode.image.svg
from openpyxl.drawing.image import Image as XLImage


def _build_qr(url: str, box_size: int) -> qrcode.QRCode:
    """Create a fitted QR code for `url`.

    Args:
        url: The URL to encode.
        box_size: Pixels per QR module (only affects raster output).

    Returns:
        The populated `QRCode`.
    """
    qr = qrcode.QRCode(border=2, box_size=box_size)
    qr.add_data(url)
    qr.make(fit=True)
    return qr


def render_qr_png_bytes(url: str, box_size: int = 10) -> bytes:
    """Render a QR code for `url` as PNG bytes.

    Args:
        url: The URL to encode.
        box_size: Pixels per QR module; 10 gives a print-friendly ~330px image.

    Returns:
        The PNG file content.
    """
    image = _build_qr(url, box_size).make_image(
        image_factory=qrcode.image.pil.PilImage, fill_color="black", back_color="white"
    )
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def render_qr_svg_bytes(url: str) -> bytes:
    """Render a QR code for `url` as a scalable SVG document.

    Args:
        url: The URL to encode.

    Returns:
        The SVG file content (UTF-8).
    """
    image = _build_qr(url, box_size=10).make_image(image_factory=qrcode.image.svg.SvgPathImage)
    buffer = io.BytesIO()
    image.save(buffer)
    return buffer.getvalue()


def render_qr_image(url: str) -> XLImage:
    """Render a QR code for `url` as an openpyxl image, sized to fit one row.

    HAP-48: the print shop needs an actual scannable image, not just the
    URL as text — a print operator can't scan a text cell.

    Args:
        url: The URL to encode.

    Returns:
        An openpyxl `Image`, ready to be anchored to a cell via `ws.add_image`.
    """
    image = XLImage(io.BytesIO(render_qr_png_bytes(url, box_size=4)))
    image.width = 90
    image.height = 90
    return image
