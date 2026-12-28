"""Tests for the item flag ``raffle_as_single_block`` (AT-210), through the real API.

With the flag on, all units of a prize are drawn together as one implicit
block. Manual block assignments are removed when the flag is switched on and
cannot be added while it is on.
"""

import pytest

from app.features.tombola.item.domain.item_service_test import (
    _create_block,
    _create_donator,
    _create_item,
)

# Grant the feature permissions the helper routes need.
pytestmark = pytest.mark.grant_permissions("items", "donors", "draws")


def _item_with_assignment(client, auth_headers):
    donator_id = _create_donator(client, auth_headers)
    block_id = _create_block(client, auth_headers)
    resp = _create_item(
        client,
        auth_headers,
        quantity=5,
        donator_id=donator_id,
        block_assignments=[{"block_id": block_id, "quantity": 2}],
    )
    assert resp.status_code == 201
    return resp.get_json()["id"], donator_id, block_id


class TestRaffleAsSingleBlockFlag:
    """Create/update behavior of the flag."""

    def test_defaults_to_false(self, client, auth_headers):
        donator_id = _create_donator(client, auth_headers)
        resp = _create_item(client, auth_headers, donator_id=donator_id)
        assert resp.status_code == 201
        assert resp.get_json()["raffle_as_single_block"] is False

    def test_create_with_flag_on(self, client, auth_headers):
        donator_id = _create_donator(client, auth_headers)
        resp = _create_item(
            client,
            auth_headers,
            donator_id=donator_id,
            quantity=4,
            raffle_as_single_block=True,
        )
        assert resp.status_code == 201
        data = resp.get_json()
        assert data["raffle_as_single_block"] is True
        assert data["quantity"] == 4

    def test_create_with_flag_and_assignments_is_rejected(self, client, auth_headers):
        donator_id = _create_donator(client, auth_headers)
        block_id = _create_block(client, auth_headers)
        resp = _create_item(
            client,
            auth_headers,
            donator_id=donator_id,
            quantity=4,
            raffle_as_single_block=True,
            block_assignments=[{"block_id": block_id, "quantity": 2}],
        )
        assert resp.status_code == 400
        assert resp.get_json()["error_code"] == "item.single_block_assignments_locked"

    def test_turning_flag_on_removes_existing_assignments(self, client, auth_headers):
        item_id, _, _ = _item_with_assignment(client, auth_headers)
        resp = client.put(
            f"/api/items/{item_id}",
            json={"raffle_as_single_block": True},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["raffle_as_single_block"] is True
        assert data["block_assignments"] == []
        assert data["assigned_quantity"] == 0

    def test_turning_flag_on_with_empty_assignments_is_allowed(self, client, auth_headers):
        item_id, _, _ = _item_with_assignment(client, auth_headers)
        resp = client.put(
            f"/api/items/{item_id}",
            json={"raffle_as_single_block": True, "block_assignments": []},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        assert resp.get_json()["block_assignments"] == []

    def test_update_with_flag_on_and_new_assignments_is_rejected(self, client, auth_headers):
        item_id, _, block_id = _item_with_assignment(client, auth_headers)
        resp = client.put(
            f"/api/items/{item_id}",
            json={
                "raffle_as_single_block": True,
                "block_assignments": [{"block_id": block_id, "quantity": 1}],
            },
            headers=auth_headers,
        )
        assert resp.status_code == 400
        assert resp.get_json()["error_code"] == "item.single_block_assignments_locked"

    def test_assignments_rejected_while_flag_is_on(self, client, auth_headers):
        item_id, _, block_id = _item_with_assignment(client, auth_headers)
        client.put(
            f"/api/items/{item_id}",
            json={"raffle_as_single_block": True},
            headers=auth_headers,
        )
        # Replacing assignments via update, flag already on (not sent again).
        resp = client.put(
            f"/api/items/{item_id}",
            json={"block_assignments": [{"block_id": block_id, "quantity": 1}]},
            headers=auth_headers,
        )
        assert resp.status_code == 400
        assert resp.get_json()["error_code"] == "item.single_block_assignments_locked"
        # Dedicated endpoint.
        resp = client.post(
            f"/api/items/{item_id}/blocks",
            json={"block_id": block_id, "quantity": 1},
            headers=auth_headers,
        )
        assert resp.status_code == 400
        assert resp.get_json()["error_code"] == "item.single_block_assignments_locked"

    def test_turning_flag_off_allows_assignments_again(self, client, auth_headers):
        item_id, _, block_id = _item_with_assignment(client, auth_headers)
        client.put(
            f"/api/items/{item_id}",
            json={"raffle_as_single_block": True},
            headers=auth_headers,
        )
        resp = client.put(
            f"/api/items/{item_id}",
            json={
                "raffle_as_single_block": False,
                "block_assignments": [{"block_id": block_id, "quantity": 1}],
            },
            headers=auth_headers,
        )
        assert resp.status_code == 200
        assert resp.get_json()["raffle_as_single_block"] is False
        assert len(resp.get_json()["block_assignments"]) == 1

    def test_changing_quantity_with_flag_on_keeps_flag(self, client, auth_headers):
        donator_id = _create_donator(client, auth_headers)
        item_id = _create_item(
            client, auth_headers, donator_id=donator_id, quantity=3, raffle_as_single_block=True
        ).get_json()["id"]
        resp = client.put(
            f"/api/items/{item_id}", json={"quantity": 7}, headers=auth_headers
        )
        assert resp.status_code == 200
        assert resp.get_json()["quantity"] == 7
        assert resp.get_json()["raffle_as_single_block"] is True
