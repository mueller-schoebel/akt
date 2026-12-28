"""Tests for the shared claim URL builder and base-URL guard."""

import pytest

from app.core.shared.exceptions import ValidationError
from app.features.tombola.export.domain.claim_url import (
    build_claim_url,
    require_public_base_url,
)


def test_build_claim_url_matches_the_pwa_route_shape():
    """The URL is exactly what the CustomerPWA's ClaimScreen and scanner parse."""
    assert (
        build_claim_url("https://tombola.example.org", "test-org", "abc-123", 7)
        == "https://tombola.example.org/kunde/test-org/claim/abc-123?number=7"
    )


def test_build_claim_url_tolerates_a_trailing_slash_on_the_base_url():
    """A configured base URL ending in '/' doesn't produce a double slash."""
    assert build_claim_url("https://host/", "o", "s", 1) == "https://host/kunde/o/claim/s?number=1"


@pytest.mark.parametrize("base_url", ["", "http://localhost:5174"])
def test_require_public_base_url_rejects_dead_urls_outside_dev(app, base_url):
    """Outside DEBUG/TESTING an unset or localhost base URL is refused."""
    with app.app_context():
        originals = {k: app.config.get(k) for k in ("TESTING", "DEBUG", "PUBLIC_APP_BASE_URL")}
        app.config.update(TESTING=False, DEBUG=False, PUBLIC_APP_BASE_URL=base_url)
        try:
            with pytest.raises(ValidationError) as exc_info:
                require_public_base_url()
            assert exc_info.value.error_code == "export.public_base_url_not_configured"
        finally:
            app.config.update(originals)


def test_require_public_base_url_accepts_a_real_url_outside_dev(app):
    """A proper public URL passes the guard in production config."""
    with app.app_context():
        originals = {k: app.config.get(k) for k in ("TESTING", "DEBUG", "PUBLIC_APP_BASE_URL")}
        app.config.update(TESTING=False, DEBUG=False, PUBLIC_APP_BASE_URL="https://tombola.example.org")
        try:
            assert require_public_base_url() == "https://tombola.example.org"
        finally:
            app.config.update(originals)
