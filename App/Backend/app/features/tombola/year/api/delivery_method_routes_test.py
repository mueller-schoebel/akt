"""
Tests for delivery method API routes.
"""

from datetime import date

import pytest

from app import db
from app.core.shared.db.org_engine import get_org_session
from app.features.membership.donator.domain.models import Donator
from app.features.tombola.draw.domain.draw_assignment_model import DrawAssignment
from app.features.tombola.draw.domain.draw_model import DrawResult
from app.features.tombola.item.domain.item_model import Item

TEST_YEAR = 2024


# Grant test_user the 'draws' permission for every test in this module (AT-165).
pytestmark = pytest.mark.grant_permissions("draws")


def test_get_delivery_methods(client, auth_headers):
    """Test retrieving delivery methods for a year."""
    response = client.get(f"/api/delivery-methods/{TEST_YEAR}", headers=auth_headers)
    assert response.status_code == 200
    data = response.get_json()
    assert len(data) == 2
    names = [m["name"] for m in data]
    assert "Versand" in names
    assert "Abholung" in names


def test_get_delivery_methods_unauthorized(client):
    """Test retrieving delivery methods without authorization."""
    response = client.get(f"/api/delivery-methods/{TEST_YEAR}")
    assert response.status_code == 401


def test_create_custom_delivery_method(client, auth_headers):
    """Test creating a custom delivery method."""
    # Create method
    response = client.post(
        f"/api/delivery-methods/{TEST_YEAR}/custom",
        json={"name": "DHL Express"},
        headers=auth_headers,
    )
    assert response.status_code == 201
    data = response.get_json()
    assert data["name"] == "DHL Express"
    assert data["is_default"] is False

    # Get list and verify it is there
    get_response = client.get(
        f"/api/delivery-methods/{TEST_YEAR}", headers=auth_headers
    )
    assert get_response.status_code == 200
    get_data = get_response.get_json()
    assert len(get_data) == 3
    assert any(m["name"] == "DHL Express" for m in get_data)


def test_create_custom_delivery_method_missing_name(client, auth_headers):
    """Test creating custom method with missing name returns 400."""
    response = client.post(
        f"/api/delivery-methods/{TEST_YEAR}/custom", json={}, headers=auth_headers
    )
    assert response.status_code == 400


def test_create_custom_delivery_method_duplicate(client, auth_headers):
    """Test creating duplicate custom method returns 400."""
    client.post(
        f"/api/delivery-methods/{TEST_YEAR}/custom",
        json={"name": "DHL"},
        headers=auth_headers,
    )
    response = client.post(
        f"/api/delivery-methods/{TEST_YEAR}/custom",
        json={"name": "DHL"},
        headers=auth_headers,
    )
    assert response.status_code == 400


def test_delete_custom_delivery_method(client, auth_headers):
    """Test deleting a custom delivery method."""
    # Create
    create_response = client.post(
        f"/api/delivery-methods/{TEST_YEAR}/custom",
        json={"name": "DHL"},
        headers=auth_headers,
    )
    method_id = create_response.get_json()["id"]

    # Delete
    response = client.delete(
        f"/api/delivery-methods/custom/{method_id}", headers=auth_headers
    )
    assert response.status_code == 204

    # Verify deleted
    get_response = client.get(
        f"/api/delivery-methods/{TEST_YEAR}", headers=auth_headers
    )
    get_data = get_response.get_json()
    assert len(get_data) == 2
    assert not any(m["name"] == "DHL" for m in get_data)


def test_delete_custom_delivery_method_default(client, auth_headers):
    """Test that default methods cannot be deleted via API."""
    get_response = client.get(
        f"/api/delivery-methods/{TEST_YEAR}", headers=auth_headers
    )
    methods = get_response.get_json()
    default_id = [m["id"] for m in methods if m["is_default"]][0]

    response = client.delete(
        f"/api/delivery-methods/custom/{default_id}", headers=auth_headers
    )
    assert response.status_code == 400


def _create_custom(client, auth_headers, name="DHL", year=TEST_YEAR):
    """Create a custom delivery method via the API and return its id."""
    response = client.post(
        f"/api/delivery-methods/{year}/custom", json={"name": name}, headers=auth_headers
    )
    assert response.status_code == 201
    return response.get_json()["id"]


def _seed_drawn_assignment(app, org_id, year, delivery_method):
    """Record a draw for ``year`` with one assignment naming ``delivery_method``."""
    with app.app_context():
        session = get_org_session(org_id)
        donator = Donator(name="Bäckerei Müller")
        session.add(donator)
        session.flush()
        item = Item(name="Adventskranz", quantity=1, donator_id=donator.id, year=year, unit_price=25)
        draw_result = DrawResult(year=year)
        session.add_all([item, draw_result])
        session.flush()
        session.add(
            DrawAssignment(
                draw_result_id=draw_result.id,
                item_id=item.id,
                draw_date=date(year, 12, 3),
                delivery_method=delivery_method,
            )
        )
        session.commit()
        session.close()


def _method_names(client, auth_headers, year=TEST_YEAR):
    return [
        m["name"]
        for m in client.get(f"/api/delivery-methods/{year}", headers=auth_headers).get_json()
    ]


def test_delete_unused_custom_delivery_method_after_draw_allowed(
    client, auth_headers, mark_year_drawn
):
    """An unused custom method (e.g. a typo) can still be deleted after the draw (#965)."""
    method_id = _create_custom(client, auth_headers)
    mark_year_drawn(TEST_YEAR)

    response = client.delete(
        f"/api/delivery-methods/custom/{method_id}", headers=auth_headers
    )

    assert response.status_code == 204
    assert "DHL" not in _method_names(client, auth_headers)


def test_delete_custom_delivery_method_used_by_draw_rejected(
    client, auth_headers, app, test_organization
):
    """A method a draw assignment of its year names cannot be deleted (#965)."""
    method_id = _create_custom(client, auth_headers)
    _seed_drawn_assignment(app, test_organization["id"], TEST_YEAR, "DHL")

    response = client.delete(
        f"/api/delivery-methods/custom/{method_id}", headers=auth_headers
    )

    assert response.status_code == 400
    assert response.get_json()["error_code"] == "delivery_method.in_use_by_draw"
    assert "DHL" in _method_names(client, auth_headers)


def test_delete_custom_delivery_method_used_in_other_year_allowed(
    client, auth_headers, app, test_organization
):
    """Only assignments of the method's own year count (#965)."""
    method_id = _create_custom(client, auth_headers)
    _seed_drawn_assignment(app, test_organization["id"], TEST_YEAR - 1, "DHL")

    response = client.delete(
        f"/api/delivery-methods/custom/{method_id}", headers=auth_headers
    )

    assert response.status_code == 204


def test_create_custom_delivery_method_after_draw_still_allowed(
    client, auth_headers, mark_year_drawn
):
    """Prizes are delivered after the draw, so adding a method stays open (#965)."""
    mark_year_drawn(TEST_YEAR)

    _create_custom(client, auth_headers, name="Kurier")


def test_get_delivery_methods_without_draws_permission_is_forbidden(
    client, app, test_organization
):
    """Test that a non-admin User with no 'draws' grant gets 403."""
    from flask_jwt_extended import create_access_token

    from app.features.membership.auth.domain.user_model import User

    with app.app_context():
        user = User(
            username="ungranted_delivery_user",
            email="ungranted_delivery_user@example.com",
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
        "/api/delivery-methods/2025", headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 403
    assert response.get_json()["error_code"] == "auth.feature_permission_required"
