"""
Tests for item API routes.
"""

from datetime import UTC, datetime

import pytest
from flask import g

from app.core.shared.db.org_engine import get_org_session
from app.features.membership.donator.domain.models import Donator
from app.features.tombola.item.domain.block_model import Block

# Grant test_user the 'items' and 'donors' permissions for every test in this module.
#
# item_routes.py now requires 'items' (AT-165); without this, every
# existing test using auth_headers (which carries test_user's identity)
# would get 403 instead of its previously-expected 200/201/204. Also
# needs 'donors': a couple of tests post to the real `/api/donators/`
# route directly (`feature_permission_required("donors")` in
# `app/features/membership/donator/api/routes.py`) rather than writing
# the Donator row via `setup_data`, so that route's own permission check
# applies too.
pytestmark = pytest.mark.grant_permissions("items", "donors")


@pytest.fixture
def setup_data(app, test_organization):
    """Set up common test data: donator and block.

    Args:
        app: Flask application fixture.
        test_organization: Test organization fixture — shared with the
            `auth_headers` fixture every test using this one also requests,
            so everything written below (via the same org-scoped session)
            is visible to the real API requests in these tests.

    Note:
        Donator/Block creation now also resolves through the org-scoped
        session (ItemService/BlockAssignmentService, see
        `app/core/shared/db/org_context.py`) rather than `db.session`.
        Writing them via plain `db.session` here (a different Postgres
        schema than `get_org_session(...)` resolves to) would make them
        invisible to the org-scoped reads the item API performs elsewhere
        in these tests — the same trap `test_customer` in conftest.py hit
        for Customer. Every write below stays inside this one
        `test_request_context` block, mirroring that fixture's fix.
    """
    with app.app_context(), app.test_request_context("/"):
        g.org_session = get_org_session(test_organization["id"])

        # Create donator
        donator = Donator(name="Route Donator", email="route.donator@example.com")
        g.org_session.add(donator)

        # Create block
        block = Block(name="Route Block", notes="Route Block Notes")
        g.org_session.add(block)

        g.org_session.commit()

        return {"donator_id": donator.id, "block_id": block.id, "year": 2024}


def test_get_items_empty(client, auth_headers, setup_data):
    """Test retrieving list of items when none exist."""
    response = client.get("/api/items", headers=auth_headers)
    assert response.status_code == 200
    data = response.get_json()
    assert data["total"] == 0
    assert len(data["items"]) == 0


def test_get_items_invalid_pagination(client, auth_headers, setup_data):
    """Test retrieving items with invalid pagination parameters."""
    # Page < 1
    response = client.get("/api/items?page=0", headers=auth_headers)
    assert response.status_code == 400
    assert "Page must be >= 1" in response.get_json()["error"]

    # Per page too large
    response = client.get("/api/items?per_page=101", headers=auth_headers)
    assert response.status_code == 400
    assert "Per page must be between 1 and 100" in response.get_json()["error"]

    # Per page too small
    response = client.get("/api/items?per_page=0", headers=auth_headers)
    assert response.status_code == 400
    assert "Per page must be between 1 and 100" in response.get_json()["error"]


def test_get_items_sorted_by_unit_price_desc(client, auth_headers, setup_data):
    """Test that sort_by=unit_price&sort_order=desc orders the full dataset, not just one page."""
    donator_id = setup_data["donator_id"]
    for name, price in [("Cheap", 5.0), ("Mid", 50.0), ("Expensive", 500.0)]:
        client.post(
            "/api/items",
            json={
                "name": name,
                "quantity": 1,
                "donator_id": donator_id,
                "unit_price": price,
                "raffle_start_day": 1,
                "raffle_end_day": 24,
            },
            headers=auth_headers,
        )

    response = client.get(
        "/api/items?sort_by=unit_price&sort_order=desc", headers=auth_headers
    )
    assert response.status_code == 200
    names = [item["name"] for item in response.get_json()["items"]]
    assert names == ["Expensive", "Mid", "Cheap"]


def test_get_items_sorted_by_donator_name(client, auth_headers, setup_data):
    """Test that sort_by=donator_name orders items by their donator's name via the join."""
    donator_a = client.post(
        "/api/donators/", json={"name": "A Donator"}, headers=auth_headers
    ).get_json()["id"]
    donator_z = client.post(
        "/api/donators/", json={"name": "Z Donator"}, headers=auth_headers
    ).get_json()["id"]
    client.post(
        "/api/items",
        json={
            "name": "From Z",
            "quantity": 1,
            "donator_id": donator_z,
            "unit_price": 1.0,
            "raffle_start_day": 1,
            "raffle_end_day": 24,
        },
        headers=auth_headers,
    )
    client.post(
        "/api/items",
        json={
            "name": "From A",
            "quantity": 1,
            "donator_id": donator_a,
            "unit_price": 1.0,
            "raffle_start_day": 1,
            "raffle_end_day": 24,
        },
        headers=auth_headers,
    )

    response = client.get("/api/items?sort_by=donator_name", headers=auth_headers)
    assert response.status_code == 200
    names = [item["name"] for item in response.get_json()["items"]]
    assert names == ["From A", "From Z"]


def test_get_items_invalid_sort_by(client, auth_headers, setup_data):
    """Test that an unrecognized sort_by value is rejected with a clean 400."""
    response = client.get("/api/items?sort_by=notacolumn", headers=auth_headers)
    assert response.status_code == 400
    assert response.get_json()["error_code"] == "pagination.invalid_sort_by"


def test_get_items_search_matches_donator_name(client, auth_headers, setup_data):
    """Test that the search term also matches against the donator's name."""
    donator_id = client.post(
        "/api/donators/", json={"name": "Unique Sponsor GmbH"}, headers=auth_headers
    ).get_json()["id"]
    client.post(
        "/api/items",
        json={
            "name": "Generic Prize",
            "quantity": 1,
            "donator_id": donator_id,
            "unit_price": 1.0,
            "raffle_start_day": 1,
            "raffle_end_day": 24,
        },
        headers=auth_headers,
    )

    response = client.get("/api/items?search=Unique+Sponsor", headers=auth_headers)
    assert response.status_code == 200
    data = response.get_json()
    assert data["total"] == 1
    assert data["items"][0]["name"] == "Generic Prize"


def test_create_item_success(client, auth_headers, setup_data):
    """Test creating an item successfully."""
    payload = {
        "name": "Gold Medal",
        "quantity": 10,
        "donator_id": setup_data["donator_id"],
        "unit_price": 45.50,
        "raffle_start_day": 5,
        "raffle_end_day": 15,
        "notes": "Exclusive prize",
        "year": 2024,
    }
    response = client.post("/api/items", json=payload, headers=auth_headers)
    assert response.status_code == 201
    data = response.get_json()
    assert data["name"] == "Gold Medal"
    assert data["quantity"] == 10
    assert data["unit_price"] == 45.50
    assert data["raffle_start_day"] == 5
    assert data["raffle_end_day"] == 15
    assert data["year"] == 2024
    assert data["notes"] == "Exclusive prize"
    assert "id" in data


def test_create_item_with_block_assignments(client, auth_headers, setup_data):
    """Test creating an item with block assignments."""
    payload = {
        "name": "Voucher Card",
        "quantity": 15,
        "donator_id": setup_data["donator_id"],
        "unit_price": 10.00,
        "raffle_start_day": 1,
        "raffle_end_day": 24,
        "block_assignments": [{"block_id": setup_data["block_id"], "quantity": 5}],
    }
    response = client.post("/api/items", json=payload, headers=auth_headers)
    assert response.status_code == 201
    data = response.get_json()
    assert data["name"] == "Voucher Card"
    assert len(data["block_assignments"]) == 1
    assert data["block_assignments"][0]["block_id"] == setup_data["block_id"]
    assert data["block_assignments"][0]["quantity"] == 5


def test_create_item_invalid_data(client, auth_headers, setup_data):
    """Test that invalid item creation data returns 400."""
    # Missing payload
    response = client.post("/api/items", json=None, headers=auth_headers)
    assert response.status_code == 400

    # Invalid quantity (fails RESTx schema validation)
    payload = {
        "name": "Silver Cup",
        "quantity": 0,
        "donator_id": setup_data["donator_id"],
        "unit_price": 20.00,
        "raffle_start_day": 1,
        "raffle_end_day": 24,
    }
    response = client.post("/api/items", json=payload, headers=auth_headers)
    assert response.status_code == 400
    assert "errors" in response.get_json() or "message" in response.get_json()


def test_create_item_service_value_error(client, auth_headers, setup_data):
    """Test that ValueError from service during item creation returns 400."""
    # raffle_start_day > raffle_end_day raises ValueError in ItemService
    payload = {
        "name": "Invalid Raffle Period",
        "quantity": 5,
        "donator_id": setup_data["donator_id"],
        "unit_price": 10.00,
        "raffle_start_day": 20,
        "raffle_end_day": 10,
    }
    response = client.post("/api/items", json=payload, headers=auth_headers)
    assert response.status_code == 400
    assert "error" in response.get_json()


def test_get_item_detail_success(client, auth_headers, setup_data):
    """Test getting details of a specific item."""
    # Create item
    payload = {
        "name": "Bronze Medal",
        "quantity": 5,
        "donator_id": setup_data["donator_id"],
        "unit_price": 15.00,
        "raffle_start_day": 1,
        "raffle_end_day": 24,
    }
    create_resp = client.post("/api/items", json=payload, headers=auth_headers)
    assert create_resp.status_code == 201
    item_id = create_resp.get_json()["id"]

    # Get detail
    response = client.get(f"/api/items/{item_id}", headers=auth_headers)
    assert response.status_code == 200
    data = response.get_json()
    assert data["id"] == item_id
    assert data["name"] == "Bronze Medal"


def test_get_item_detail_not_found(client, auth_headers, setup_data):
    """Test getting a nonexistent item returns 404."""
    response = client.get("/api/items/99999", headers=auth_headers)
    assert response.status_code == 404
    assert "Item not found" in response.get_json()["error"]


def test_update_item_success(client, auth_headers, setup_data):
    """Test updating an item successfully."""
    # Create item
    payload = {
        "name": "Old Name",
        "quantity": 10,
        "donator_id": setup_data["donator_id"],
        "unit_price": 5.00,
        "raffle_start_day": 1,
        "raffle_end_day": 24,
    }
    create_resp = client.post("/api/items", json=payload, headers=auth_headers)
    assert create_resp.status_code == 201
    item_id = create_resp.get_json()["id"]

    # Update item
    update_payload = {
        "name": "Updated Name",
        "quantity": 12,
        "donator_id": setup_data["donator_id"],
        "unit_price": 6.00,
        "notes": "Updated notes",
    }
    response = client.put(
        f"/api/items/{item_id}", json=update_payload, headers=auth_headers
    )
    assert response.status_code == 200
    data = response.get_json()
    assert data["name"] == "Updated Name"
    assert data["quantity"] == 12
    assert data["unit_price"] == 6.00
    assert data["notes"] == "Updated notes"


def test_update_item_invalid_data(client, auth_headers, setup_data):
    """Test updating an item with invalid data returns 400."""
    # Create item
    payload = {
        "name": "Item To Update",
        "quantity": 10,
        "donator_id": setup_data["donator_id"],
        "unit_price": 5.00,
        "raffle_start_day": 1,
        "raffle_end_day": 24,
    }
    create_resp = client.post("/api/items", json=payload, headers=auth_headers)
    assert create_resp.status_code == 201
    item_id = create_resp.get_json()["id"]

    # Update with None payload
    response = client.put(f"/api/items/{item_id}", json=None, headers=auth_headers)
    assert response.status_code == 400

    # Update with invalid quantity (e.g. 0)
    update_payload = {"quantity": 0}
    response = client.put(
        f"/api/items/{item_id}", json=update_payload, headers=auth_headers
    )
    assert response.status_code == 400


def test_delete_item_success(client, auth_headers, setup_data):
    """Test deleting an item."""
    # Create item
    payload = {
        "name": "Item To Delete",
        "quantity": 2,
        "donator_id": setup_data["donator_id"],
        "unit_price": 3.00,
        "raffle_start_day": 1,
        "raffle_end_day": 24,
    }
    create_resp = client.post("/api/items", json=payload, headers=auth_headers)
    assert create_resp.status_code == 201
    item_id = create_resp.get_json()["id"]

    # Delete item
    response = client.delete(f"/api/items/{item_id}", headers=auth_headers)
    assert response.status_code == 204

    # Verify 404
    get_response = client.get(f"/api/items/{item_id}", headers=auth_headers)
    assert get_response.status_code == 404


def test_delete_item_not_found(client, auth_headers, setup_data):
    """Test deleting a nonexistent item returns 404."""
    response = client.delete("/api/items/99999", headers=auth_headers)
    assert response.status_code == 404


def test_add_block_assignment_success(client, auth_headers, setup_data):
    """Test adding a block assignment to an item."""
    # Create item
    payload = {
        "name": "Item For Assignment",
        "quantity": 10,
        "donator_id": setup_data["donator_id"],
        "unit_price": 5.00,
        "raffle_start_day": 1,
        "raffle_end_day": 24,
    }
    create_resp = client.post("/api/items", json=payload, headers=auth_headers)
    assert create_resp.status_code == 201
    item_id = create_resp.get_json()["id"]

    # Assign block
    assign_payload = {"block_id": setup_data["block_id"], "quantity": 4}
    response = client.post(
        f"/api/items/{item_id}/blocks", json=assign_payload, headers=auth_headers
    )
    assert response.status_code == 201
    data = response.get_json()
    assert data["block_id"] == setup_data["block_id"]
    assert data["quantity"] == 4


def test_add_block_assignment_invalid(client, auth_headers, setup_data):
    """Test invalid block assignments."""
    # Create item
    payload = {
        "name": "Item For Invalid Assignment",
        "quantity": 5,
        "donator_id": setup_data["donator_id"],
        "unit_price": 5.00,
        "raffle_start_day": 1,
        "raffle_end_day": 24,
    }
    create_resp = client.post("/api/items", json=payload, headers=auth_headers)
    assert create_resp.status_code == 201
    item_id = create_resp.get_json()["id"]

    # None payload
    response = client.post(
        f"/api/items/{item_id}/blocks", json=None, headers=auth_headers
    )
    assert response.status_code == 400

    # Quantity exceeds item quantity
    assign_payload = {"block_id": setup_data["block_id"], "quantity": 10}
    response = client.post(
        f"/api/items/{item_id}/blocks", json=assign_payload, headers=auth_headers
    )
    assert response.status_code == 400
    assert "error" in response.get_json()


def test_remove_block_assignment_success(client, auth_headers, setup_data):
    """Test removing a block assignment."""
    # Create item with block assignment
    payload = {
        "name": "Item For Assignment Removal",
        "quantity": 10,
        "donator_id": setup_data["donator_id"],
        "unit_price": 5.00,
        "raffle_start_day": 1,
        "raffle_end_day": 24,
        "block_assignments": [{"block_id": setup_data["block_id"], "quantity": 3}],
    }
    create_resp = client.post("/api/items", json=payload, headers=auth_headers)
    assert create_resp.status_code == 201
    item_data = create_resp.get_json()
    assignment_id = item_data["block_assignments"][0]["id"]

    # Delete assignment
    response = client.delete(f"/api/items/blocks/{assignment_id}", headers=auth_headers)
    assert response.status_code == 204


def test_remove_block_assignment_not_found(client, auth_headers, setup_data):
    """Test removing a nonexistent block assignment returns 404."""
    response = client.delete("/api/items/blocks/99999", headers=auth_headers)
    assert response.status_code == 404


def test_get_items_by_donator(client, auth_headers, setup_data):
    """Test retrieving items filtered by donator."""
    current_year = datetime.now(UTC).year

    # Create item for the current calendar year, so the unfiltered request
    # below (which defaults to it) finds it too.
    payload = {
        "name": "Donated Item",
        "quantity": 5,
        "donator_id": setup_data["donator_id"],
        "unit_price": 10.00,
        "raffle_start_day": 1,
        "raffle_end_day": 24,
        "year": current_year,
    }
    response = client.post("/api/items", json=payload, headers=auth_headers)
    assert response.status_code == 201

    # Get items by donator
    response = client.get(
        f'/api/items/donator/{setup_data["donator_id"]}', headers=auth_headers
    )
    assert response.status_code == 200
    data = response.get_json()
    assert data["total"] == 1
    assert data["items"][0]["name"] == "Donated Item"

    # Get items by donator with year filter
    response_with_year = client.get(
        f'/api/items/donator/{setup_data["donator_id"]}?year={current_year}',
        headers=auth_headers,
    )
    assert response_with_year.status_code == 200
    assert response_with_year.get_json()["total"] == 1


def test_list_items_without_items_permission_is_forbidden(
    client, app, test_organization
):
    """Test that a non-admin User with no 'items' grant gets 403."""
    from flask_jwt_extended import create_access_token

    from app import db
    from app.features.membership.auth.domain.user_model import User

    with app.app_context():
        user = User(
            username="ungranted_items_user",
            email="ungranted_items_user@example.com",
            organization_id=test_organization["id"],
        )
        user.set_password("TestPass123!")
        db.session.add(user)
        db.session.commit()

        token = create_access_token(
            identity=str(user.id),
            additional_claims={
                "username": user.username,
                "role": user.role,
                "organization_id": str(user.organization_id),
            },
        )

    response = client.get(
        "/api/items", headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 403
    assert response.get_json()["error_code"] == "auth.feature_permission_required"


def test_list_items_with_items_permission_is_allowed(client, auth_headers):
    """Test that a non-admin User with the 'items' grant passes through.

    The module-level grant_permissions marker (above) already grants auth_headers'
    underlying test_user this permission — this test just makes that
    coverage explicit and independent of the autouse mechanism's intent
    rather than implicit.
    """
    response = client.get("/api/items", headers=auth_headers)

    assert response.status_code == 200
