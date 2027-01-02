"""Switching a donor to one day needs ``items:write`` if it removes block assignments (#47)."""

import pytest

from app.features.tombola.item.domain.item_service_test import (
    _create_block,
    _create_donator,
    _create_item,
    _mark_draw_done,
)

# Deliberately without "items:write".
pytestmark = pytest.mark.grant_permissions("donors", "items:read")

YEAR = 2031


@pytest.fixture
def donator_id(client, admin_auth_headers):
    """A donor with one prize that is assigned to a block."""
    donator = _create_donator(client, admin_auth_headers)
    block = _create_block(client, admin_auth_headers)
    response = _create_item(
        client,
        admin_auth_headers,
        donator_id=donator,
        year=YEAR,
        quantity=2,
        block_assignments=[{"block_id": block, "quantity": 1}],
    )
    assert response.status_code == 201, response.get_json()
    return donator


def _switch_on(client, headers, donator_id, **extra):
    return client.put(
        f"/api/donators/{donator_id}",
        json={"raffle_items_on_single_day": True, **extra},
        headers=headers,
    )


def test_removing_assignments_needs_items_write(
    client, auth_headers, admin_auth_headers, donator_id
):
    response = _switch_on(client, auth_headers, donator_id, name="Renamed")
    assert response.status_code == 403
    assert response.get_json()["error_code"] == "donator.single_day_items_permission_required"
    donator = client.get(f"/api/donators/{donator_id}", headers=auth_headers).get_json()
    assert donator["raffle_items_on_single_day"] is False
    assert donator["name"] == "Test Donator"
    assert donator["removable_block_assignments"] == 1
    # An admin needs no grants.
    response = _switch_on(client, admin_auth_headers, donator_id)
    assert response.status_code == 200
    assert response.get_json()["removed_block_assignments"] == 1


def test_permission_cannot_be_claimed_in_the_body(client, auth_headers, donator_id):
    response = _switch_on(client, auth_headers, donator_id, can_edit_items=True)
    assert response.status_code == 403


def test_nothing_to_remove_needs_no_items_permission(
    client, auth_headers, test_organization, donator_id
):
    _mark_draw_done(client, test_organization, year=YEAR)  # frozen, so nothing is removed
    assert _switch_on(client, auth_headers, donator_id).status_code == 200


def test_other_donor_edits_need_no_items_permission(client, auth_headers, donator_id):
    response = client.put(
        f"/api/donators/{donator_id}",
        json={"name": "Renamed", "raffle_items_on_single_day": False},
        headers=auth_headers,
    )
    assert response.status_code == 200
