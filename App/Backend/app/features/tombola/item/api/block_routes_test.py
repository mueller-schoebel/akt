"""
Tests for block API routes.
"""

import pytest

from app import db
from app.features.tombola.item.domain.block_model import Block

# Grant test_user the 'items' permission for every test in this module (AT-165).
pytestmark = pytest.mark.grant_permissions("items")


@pytest.fixture
def clean_blocks(app):
    """Clean blocks database before tests."""
    with app.app_context():
        Block.query.delete()
        db.session.commit()


def test_get_blocks_empty(client, auth_headers, clean_blocks):
    """Test retrieving list of blocks when none exist."""
    response = client.get("/api/blocks", headers=auth_headers)
    assert response.status_code == 200
    data = response.get_json()
    assert data["total"] == 0
    assert len(data["blocks"]) == 0


def test_get_blocks_with_pagination(client, auth_headers, clean_blocks):
    """AT-176: /blocks supports page/per_page like the other EntityList-backed endpoints."""
    for i in range(5):
        client.post(
            "/api/blocks",
            json={"name": f"Block {i}", "start_day": 1, "end_day": 24},
            headers=auth_headers,
        )

    response = client.get("/api/blocks?page=1&per_page=3", headers=auth_headers)
    assert response.status_code == 200
    data = response.get_json()
    assert len(data["blocks"]) == 3
    assert data["total"] == 5
    assert data["page"] == 1
    assert data["per_page"] == 3
    assert data["total_pages"] == 2


def test_get_blocks_with_search(client, auth_headers, clean_blocks):
    """AT-176: /blocks?search filters by block name."""
    client.post(
        "/api/blocks",
        json={"name": "Kalenderwoche 1", "start_day": 1, "end_day": 7},
        headers=auth_headers,
    )
    client.post(
        "/api/blocks",
        json={"name": "Kalenderwoche 2", "start_day": 8, "end_day": 14},
        headers=auth_headers,
    )
    client.post(
        "/api/blocks",
        json={"name": "Sonderaktion", "start_day": 15, "end_day": 24},
        headers=auth_headers,
    )

    response = client.get("/api/blocks?search=Kalenderwoche", headers=auth_headers)
    assert response.status_code == 200
    data = response.get_json()
    assert data["total"] == 2
    assert all("Kalenderwoche" in b["name"] for b in data["blocks"])


def test_get_blocks_sorted_by_start_day_desc(client, auth_headers, clean_blocks):
    """AT-176: /blocks?sort_by=start_day&sort_order=desc orders the full dataset."""
    for name, start_day in [("Early", 1), ("Mid", 10), ("Late", 20)]:
        client.post(
            "/api/blocks",
            json={"name": name, "start_day": start_day, "end_day": 24},
            headers=auth_headers,
        )

    response = client.get(
        "/api/blocks?sort_by=start_day&sort_order=desc", headers=auth_headers
    )
    assert response.status_code == 200
    names = [b["name"] for b in response.get_json()["blocks"]]
    assert names == ["Late", "Mid", "Early"]


def test_get_blocks_invalid_sort_by(client, auth_headers, clean_blocks):
    """AT-176: an unrecognized sort_by value is rejected with a clean 400."""
    response = client.get("/api/blocks?sort_by=notacolumn", headers=auth_headers)
    assert response.status_code == 400
    assert response.get_json()["error_code"] == "pagination.invalid_sort_by"


def test_create_block_success(client, auth_headers, clean_blocks):
    """Test successful block creation via API."""
    response = client.post(
        "/api/blocks",
        json={
            "name": "Mediamarkt Block",
            "start_day": 1,
            "end_day": 24,
            "notes": "Test notes",
        },
        headers=auth_headers,
    )
    assert response.status_code == 201
    data = response.get_json()
    assert data["name"] == "Mediamarkt Block"
    assert data["notes"] == "Test notes"
    assert "id" in data


def test_create_block_validation_error(client, auth_headers, clean_blocks):
    """Test creating a block with empty name returns 400."""
    response = client.post(
        "/api/blocks",
        json={"name": "   ", "start_day": 1, "end_day": 24, "notes": "Test notes"},
        headers=auth_headers,
    )
    assert response.status_code == 400
    assert "error" in response.get_json()


def test_get_block_detail_success(client, auth_headers, clean_blocks):
    """Test retrieving a single block by ID."""
    # Create
    create_response = client.post(
        "/api/blocks",
        json={"name": "Detail Block", "start_day": 1, "end_day": 24, "notes": "Notes"},
        headers=auth_headers,
    )
    block_id = create_response.get_json()["id"]

    # Get details
    response = client.get(f"/api/blocks/{block_id}", headers=auth_headers)
    assert response.status_code == 200
    data = response.get_json()
    assert data["id"] == block_id
    assert data["name"] == "Detail Block"


def test_get_block_detail_not_found(client, auth_headers, clean_blocks):
    """Test retrieving nonexistent block details returns 404."""
    response = client.get("/api/blocks/99999", headers=auth_headers)
    assert response.status_code == 404


def test_update_block_success(client, auth_headers, clean_blocks):
    """Test successful block update via API."""
    # Create
    create_response = client.post(
        "/api/blocks",
        json={"name": "Old Block", "start_day": 1, "end_day": 24, "notes": "Old"},
        headers=auth_headers,
    )
    block_id = create_response.get_json()["id"]

    # Update
    response = client.put(
        f"/api/blocks/{block_id}",
        json={"name": "New Block", "notes": "New"},
        headers=auth_headers,
    )
    assert response.status_code == 200
    data = response.get_json()
    assert data["name"] == "New Block"
    assert data["notes"] == "New"


def test_update_block_not_found(client, auth_headers, clean_blocks):
    """Test updating nonexistent block returns 400."""
    response = client.put(
        "/api/blocks/99999", json={"name": "New Block"}, headers=auth_headers
    )
    assert (
        response.status_code == 400
    )  # ValueError from service is caught and mapped to 400 (or 404 in detail route is handled, wait, route maps ValueError to 400)


def test_delete_block_success(client, auth_headers, clean_blocks):
    """Test deleting a block via API."""
    # Create
    create_response = client.post(
        "/api/blocks",
        json={"name": "To Delete", "start_day": 1, "end_day": 24},
        headers=auth_headers,
    )
    block_id = create_response.get_json()["id"]

    # Delete
    response = client.delete(f"/api/blocks/{block_id}", headers=auth_headers)
    assert response.status_code == 204

    # Verify deleted
    get_response = client.get(f"/api/blocks/{block_id}", headers=auth_headers)
    assert get_response.status_code == 404


def test_delete_block_not_found(client, auth_headers, clean_blocks):
    """Test deleting nonexistent block returns 404."""
    response = client.delete("/api/blocks/99999", headers=auth_headers)
    assert response.status_code == 404


def test_list_blocks_without_items_permission_is_forbidden(
    client, app, test_organization
):
    """Test that a non-admin User with no 'items' grant gets 403 on blocks too."""
    from flask_jwt_extended import create_access_token

    from app.features.membership.auth.domain.user_model import User

    with app.app_context():
        user = User(
            username="ungranted_blocks_user",
            email="ungranted_blocks_user@example.com",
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
        "/api/blocks", headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 403
    assert response.get_json()["error_code"] == "auth.feature_permission_required"
