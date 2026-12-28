"""Renders a donator's uploaded logo as an openpyxl image for Excel exports."""

import logging
import os

from openpyxl.drawing.image import Image as XLImage

from app.features.membership.donator.domain.logo_service import DonatorLogoService
from app.features.membership.donator.domain.models import Donator

logger = logging.getLogger(__name__)

LOGO_MAX_HEIGHT_PX = 48
LOGO_MAX_WIDTH_PX = 96
_UNSUPPORTED_EXTENSIONS = {".svg"}


def render_donator_logo_image(donator: Donator | None) -> XLImage | None:
    """Build a size-capped Excel image for `donator`'s logo.

    Args:
        donator: The donator whose logo to embed, or None.

    Returns:
        The scaled image, or None when there is no logo, it is an SVG
        (openpyxl can only embed raster images), or it cannot be read —
        an unreadable logo must never fail the whole export.
    """
    if donator is None or not donator.logo_path:
        return None
    try:
        path = DonatorLogoService.get_logo_path(donator.id)
        if os.path.splitext(path)[1].lower() in _UNSUPPORTED_EXTENSIONS:
            return None
        image = XLImage(path)
        scale = min(LOGO_MAX_WIDTH_PX / image.width, LOGO_MAX_HEIGHT_PX / image.height, 1)
        image.width = int(image.width * scale)
        image.height = int(image.height * scale)
    except Exception:
        logger.warning("Could not embed logo of donator %s in export", donator.id, exc_info=True)
        return None
    return image
