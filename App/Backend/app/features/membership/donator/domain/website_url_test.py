"""A donor's ``website_url`` is an http(s) URL or nothing (audit F-15)."""

import pytest

from app.core.shared.exceptions import ValidationError
from app.features.membership.donator.domain.website_url import normalize_website_url

pytestmark = pytest.mark.grant_permissions("donors")


class TestNormalizeWebsiteUrl:
    """The helper on its own."""

    @pytest.mark.parametrize(
        ("raw", "stored"),
        [
            ("https://example.de", "https://example.de"),
            ("  http://example.de/pfad?x=1#a  ", "http://example.de/pfad?x=1#a"),
            ("HTTPS://Example.DE/Pfad", "https://example.de/Pfad"),
            ("https://example.de:8443/", "https://example.de:8443/"),
            ("https://example.de/" + "a" * 236, "https://example.de/" + "a" * 236),  # exactly 255
        ],
    )
    def test_http_and_https_are_stored_normalised(self, raw, stored):
        """Blanks are stripped, scheme and host lowercased, path and query kept."""
        assert normalize_website_url(raw) == stored

    @pytest.mark.parametrize("raw", ["", "   "])
    def test_blank_means_no_website(self, raw):
        """The form sends an empty string to clear the field."""
        assert normalize_website_url(raw) is None

    @pytest.mark.parametrize(
        "raw",
        [
            "javascript:alert(1)",
            "JavaScript:alert(1)",
            " javascript:alert(1)",
            "data:text/html,<script>alert(1)</script>",
            "vbscript:msgbox(1)",
            "ftp://example.de",
            "//example.de",
            "www.example.de",
            "http:///nohost",
            "https://user:secret@example.de",
            "https://exa mple.de",
            "https://example.de/\nx",
            "https://[::1",  # urlsplit raises a bare ValueError (unclosed IPv6 bracket)
            "https://example.de:notaport/",
            "https://example.de/" + "a" * 240,  # over the 255-character column
        ],
    )
    def test_everything_else_is_rejected(self, raw):
        """Other schemes, no scheme, no host, credentials, blanks inside, broken or too long URLs are refused."""
        with pytest.raises(ValidationError) as exc_info:
            normalize_website_url(raw)
        assert exc_info.value.error_code == "donator.website_url_invalid"


class TestDonorRoutes:
    """Create and update go through the helper."""

    def test_create_rejects_javascript_url(self, client, auth_headers):
        """``POST /api/donators/`` answers 400 with the error code."""
        response = client.post(
            "/api/donators/", json={"name": "Evil", "website_url": "javascript:alert(1)"}, headers=auth_headers
        )
        assert response.status_code == 400
        assert response.get_json()["error_code"] == "donator.website_url_invalid"

    def test_create_stores_normalised_url(self, client, auth_headers):
        """A valid URL is stored in its normalised form."""
        response = client.post(
            "/api/donators/", json={"name": "Good", "website_url": " HTTPS://Example.DE/a "}, headers=auth_headers
        )
        assert response.status_code == 201
        assert response.get_json()["website_url"] == "https://example.de/a"

    def test_update_rejects_data_url_and_keeps_the_old_one(self, client, auth_headers):
        """A refused update leaves the stored URL untouched."""
        donor = client.post(
            "/api/donators/", json={"name": "Keep", "website_url": "https://keep.example"}, headers=auth_headers
        ).get_json()

        response = client.put(
            f"/api/donators/{donor['id']}", json={"website_url": "data:text/html,x"}, headers=auth_headers
        )
        assert response.status_code == 400
        assert response.get_json()["error_code"] == "donator.website_url_invalid"
        stored = client.get(f"/api/donators/{donor['id']}", headers=auth_headers).get_json()
        assert stored["website_url"] == "https://keep.example"

    def test_update_with_empty_string_clears_the_url(self, client, auth_headers):
        """The form's empty value removes the website."""
        donor = client.post(
            "/api/donators/", json={"name": "Clear", "website_url": "https://clear.example"}, headers=auth_headers
        ).get_json()

        response = client.put(f"/api/donators/{donor['id']}", json={"website_url": ""}, headers=auth_headers)
        assert response.status_code == 200
        assert response.get_json()["website_url"] is None
