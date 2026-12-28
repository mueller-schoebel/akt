"""Builds the customer-facing claim URL a ticket's QR code encodes.

Single source of truth for the URL format shared by the print-shop Excel
export, the admin ticket list, and the per-ticket QR downloads. The
CustomerPWA's ClaimScreen route (`/kunde/<org_slug>/claim/<secret>`) and
its in-app scanner (HAP-48) parse exactly this shape.
"""

from flask import current_app

from app.core.shared.exceptions import ValidationError


def get_public_base_url() -> str:
    """Return the configured public base URL of the CustomerPWA, unvalidated.

    Returns:
        The `PUBLIC_APP_BASE_URL` config value (may be empty or localhost).
    """
    return current_app.config.get("PUBLIC_APP_BASE_URL") or ""


def require_public_base_url() -> str:
    """Return the public base URL, refusing a value that would yield dead QR codes.

    Outside DEBUG/TESTING, an unset or localhost base URL is rejected: a
    QR code printed with it can't be fixed once it's on a physical ticket.

    Returns:
        The configured `PUBLIC_APP_BASE_URL`.

    Raises:
        ValidationError: If the base URL is unset or localhost outside
            dev/test (`error_code="export.public_base_url_not_configured"`).
    """
    base_url = get_public_base_url()
    is_dev_or_test = current_app.config.get("DEBUG") or current_app.config.get("TESTING")
    if (not base_url or "localhost" in base_url) and not is_dev_or_test:
        raise ValidationError(
            "PUBLIC_APP_BASE_URL is not configured for production",
            error_code="export.public_base_url_not_configured",
        )
    return base_url


def build_claim_url(base_url: str, org_slug: str, claim_secret: object, number: int) -> str:
    """Build the claim deep link for one ticket.

    Args:
        base_url: The CustomerPWA's public base URL.
        org_slug: The organization's URL slug.
        claim_secret: The ticket's claim_secret (UUID or its string form).
        number: The ticket's winning number, carried as `?number=` so a scan
            alone claims the ticket.

    Returns:
        `{base_url}/kunde/{org_slug}/claim/{claim_secret}?number={number}`.
    """
    return f"{base_url.rstrip('/')}/kunde/{org_slug}/claim/{claim_secret}?number={number}"
