"""Request limit of the year exports: one budget per user for all four downloads."""

from unittest import mock

import pytest

from app.core.config.constants import LOG_EVENT_EXPORT_CREATED
from app.features.tombola.export.api import export_rate_limit
from app.features.tombola.export.api.export_rate_limit import (
    YEAR_EXPORT_RATE_LIMIT,
    year_export_rate_limit_key,
)

BUDGET = int(YEAR_EXPORT_RATE_LIMIT.split()[0])
# An unknown sheet is refused after the limit is counted, without building a file.
CHEAP_URL = "/api/exports/draws/2024/unknown_type"
YEAR_EXPORT_URLS = [
    "/api/exports/draws/2024",
    "/api/exports/draws/2024/shipping",
    "/api/exports/print-shop/2024",
    "/api/exports/print-shop/2024/qr-zip",
]


def _use_up_budget(client, headers):
    statuses = {client.get(CHEAP_URL, headers=headers).status_code for _ in range(BUDGET)}
    assert statuses == {404}


def test_budget_covers_two_full_sets_per_minute():
    """A full set is eight files: five sheets, their ZIP, the print-shop sheet and the QR ZIP."""
    assert BUDGET >= 2 * 8


@pytest.mark.grant_permissions("reports", "customers:write")
@pytest.mark.parametrize("url", YEAR_EXPORT_URLS)
def test_all_year_exports_share_one_budget(client, auth_headers, caplog, url):
    _use_up_budget(client, auth_headers)

    with caplog.at_level("INFO"):
        response = client.get(url, headers=auth_headers)

    assert response.status_code == 429
    assert response.get_json()["error_code"] == "auth.rate_limited"
    assert [r for r in caplog.records if getattr(r, "event", None) == LOG_EVENT_EXPORT_CREATED] == []


@pytest.mark.grant_permissions("reports")
def test_list_of_export_types_is_not_limited(client, auth_headers):
    """The export menu loads this list on its own; it neither uses nor needs the budget."""
    for _ in range(BUDGET + 1):
        assert client.get("/api/exports/draws/2024/types", headers=auth_headers).status_code == 200

    assert client.get(CHEAP_URL, headers=auth_headers).status_code == 404


@pytest.mark.grant_permissions("reports")
def test_refused_requests_do_not_use_the_budget(client, auth_headers):
    """``reports`` alone does not open the print-shop sheet; the draw sheets stay available."""
    for _ in range(BUDGET + 1):
        response = client.get("/api/exports/print-shop/2024", headers=auth_headers)
        assert response.status_code == 403

    assert client.get(CHEAP_URL, headers=auth_headers).status_code == 404


@pytest.mark.grant_permissions("reports")
def test_another_address_does_not_give_a_new_budget(client, auth_headers):
    _use_up_budget(client, auth_headers)

    response = client.get(
        CHEAP_URL, headers=auth_headers, environ_overrides={"REMOTE_ADDR": "198.51.100.7"}
    )

    assert response.status_code == 429


def test_key_separates_users_organizations_and_principal_types():
    """User ids repeat across organizations, and super admins have no organization."""
    claims = [
        {"sub": "1", "organization_id": "org-a"},
        {"sub": "2", "organization_id": "org-a"},
        {"sub": "1", "organization_id": "org-b"},
        {"sub": "1"},
    ]
    keys = set()
    for claim in claims:
        with mock.patch.object(export_rate_limit, "get_jwt", return_value=claim):
            keys.add(year_export_rate_limit_key())

    assert len(keys) == len(claims)
