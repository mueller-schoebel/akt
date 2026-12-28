"""Search terms match ``%``, ``_`` and ``\\`` literally, not as LIKE wildcards (audit F-14)."""

import pytest

from app.core.shared.utils.like_escape import LIKE_ESCAPE, escape_like

pytestmark = pytest.mark.grant_permissions("customers", "donors", "items")

# One row holds each special character; "plain" rows hold none of them.
SPECIAL_NAMES = ["Rabatt 100%", "snake_case", "back\\slash"]
PLAIN_NAMES = ["Plain One", "Plain Two"]


class TestEscapeLike:
    """The helper itself."""

    @pytest.mark.parametrize(
        ("raw", "escaped"),
        [
            ("100%", "100\\%"),
            ("a_b", "a\\_b"),
            ("back\\slash", "back\\\\slash"),
            ("\\%", "\\\\\\%"),  # the escape char first, so "\%" does not turn into a bare "%"
            ("plain", "plain"),
        ],
    )
    def test_escapes_wildcards_and_the_escape_char(self, raw, escaped):
        """``%``, ``_`` and the escape char each get one escape char in front."""
        assert escape_like(raw) == escaped

    def test_escape_char_is_a_backslash(self):
        """Callers pass this as ``escape=`` on ``like``/``ilike``."""
        assert LIKE_ESCAPE == "\\"


def _names(client, headers, path, term, list_key, field="name"):
    response = client.get(path, query_string={"search": term}, headers=headers)
    assert response.status_code == 200, response.get_json()
    return sorted(row[field] for row in response.get_json()[list_key])


@pytest.mark.parametrize(("term", "expected"), [("%", 0), ("_", 1), ("\\", 2)])
class TestSearchMatchesLiterally:
    """Each list endpoint with a free-text search; ``expected`` indexes ``SPECIAL_NAMES``."""

    def test_donor_search(self, client, auth_headers, term, expected):
        """``GET /api/donators/``."""
        for name in SPECIAL_NAMES + PLAIN_NAMES:
            client.post("/api/donators/", json={"name": name}, headers=auth_headers)

        assert _names(client, auth_headers, "/api/donators/", term, "donators") == [SPECIAL_NAMES[expected]]

    def test_customer_search(self, client, auth_headers, term, expected):
        """``GET /api/customers``."""
        for name in SPECIAL_NAMES + PLAIN_NAMES:
            client.post("/api/customers", json={"first_name": name, "last_name": "Kunde"}, headers=auth_headers)

        found = _names(client, auth_headers, "/api/customers", term, "customers", field="first_name")
        assert found == [SPECIAL_NAMES[expected]]

    def test_item_search(self, client, auth_headers, term, expected):
        """``GET /api/items`` (item name and donor name)."""
        donor = client.post("/api/donators/", json={"name": "Sponsor"}, headers=auth_headers).get_json()
        for name in SPECIAL_NAMES + PLAIN_NAMES:
            client.post(
                "/api/items",
                json={
                    "name": name, "quantity": 1, "donator_id": donor["id"], "unit_price": 1.0,
                    "raffle_start_day": 1, "raffle_end_day": 24,
                },
                headers=auth_headers,
            )

        assert _names(client, auth_headers, "/api/items", term, "items") == [SPECIAL_NAMES[expected]]

    def test_block_search(self, client, auth_headers, term, expected):
        """``GET /api/blocks``."""
        for day, name in enumerate(SPECIAL_NAMES + PLAIN_NAMES, start=1):
            client.post("/api/blocks", json={"name": name, "start_day": day, "end_day": day}, headers=auth_headers)

        assert _names(client, auth_headers, "/api/blocks", term, "blocks") == [SPECIAL_NAMES[expected]]

    def test_user_search(self, client, admin_auth_headers, admin_user, test_organization, term, expected):
        """``GET /api/auth/users`` (username and e-mail); usernames allow ``_`` only, e-mails ``%``/``_``."""
        from app.features.membership.auth.domain.user_service import UserService

        emails = ["rabatt100%@example.com", "snake_case@example.com", None]
        if emails[expected] is None:
            pytest.skip("Neither usernames nor e-mails may contain a backslash")
        with client.application.app_context():
            for index, email in enumerate(emails[:2]):
                UserService.create_user(
                    username=f"special{index}", email=email, password="TestPass123!",
                    organization_id=test_organization["id"],
                )
            UserService.create_user(
                username="plainuser", email="plain@example.com", password="TestPass123!",
                organization_id=test_organization["id"],
            )

        found = _names(client, admin_auth_headers, "/api/auth/users", term, "users", field="email")
        assert found == [emails[expected]]
