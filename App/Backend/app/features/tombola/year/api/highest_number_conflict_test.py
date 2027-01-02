"""Saving a highest number below an existing winning number names the reason."""

import pytest

pytestmark = pytest.mark.grant_permissions("draws")

URL = "/api/years/2040/metadata"


def _settings(highest):
    return {
        "highest_ticket_number": highest,
        "max_double_winners": 0,
        "max_triple_winners": 0,
    }


def test_highest_number_below_an_existing_number_has_its_own_code(client, auth_headers):
    """The response carries the number the new value must reach."""
    assert client.post(URL, json=_settings(20), headers=auth_headers).status_code == 201

    response = client.put(URL, json=_settings(19), headers=auth_headers)

    assert response.status_code == 400
    body = response.get_json()
    assert body["error_code"] == "year_metadata.highest_below_existing"
    assert body["fields"]["highest_existing_number"] == "20"
    assert client.get(URL, headers=auth_headers).get_json()["highest_ticket_number"] == 20
    assert client.put(URL, json=_settings(20), headers=auth_headers).status_code == 200
