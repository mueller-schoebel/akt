from datetime import datetime

import pytest

from app import db
from app.core.shared.db.org_engine import get_org_session
from app.features.membership.donator.domain.models import Donator

# Grant test_user the 'donors' permission for every test in this module (AT-165).
pytestmark = pytest.mark.grant_permissions("donors")


def test_create_donator(client, auth_headers):
    """Test creating a donator via API"""
    response = client.post(
        "/api/donators/",
        json={
            "name": "Test Donator",
            "street": "Test Street",
            "house_number": "123",
            "city": "Test City",
            "postal_code": "12345",
            "phone": "+49 123 4567890",
            "email": "test@example.com",
            "notes": "Ansprechpartner: Elke",
        },
        headers=auth_headers,
    )

    assert response.status_code == 201
    data = response.get_json()
    assert data["name"] == "Test Donator"
    assert data["street"] == "Test Street"
    assert data["house_number"] == "123"
    assert data["city"] == "Test City"
    assert data["postal_code"] == "12345"
    assert data["phone"] == "+49 123 4567890"
    assert data["email"] == "test@example.com"
    assert data["notes"] == "Ansprechpartner: Elke"


def test_get_donator(client, auth_headers):
    """Test retrieving a donator via API"""
    # Create a donator
    create_response = client.post(
        "/api/donators/",
        json={
            "name": "Test Donator",
            "street": "Test Street",
            "house_number": "123",
            "city": "Test City",
            "postal_code": "12345",
        },
        headers=auth_headers,
    )
    assert create_response.status_code == 201
    donator_id = create_response.get_json()["id"]

    # Retrieve the donator
    response = client.get(f"/api/donators/{donator_id}", headers=auth_headers)
    assert response.status_code == 200
    data = response.get_json()
    assert data["id"] == donator_id
    assert data["name"] == "Test Donator"


def test_update_donator(client, auth_headers):
    """Test updating a donator via API"""
    # Create a donator
    create_response = client.post(
        "/api/donators/",
        json={
            "name": "Test Donator",
            "street": "Test Street",
            "house_number": "123",
            "city": "Test City",
            "postal_code": "12345",
        },
        headers=auth_headers,
    )
    assert create_response.status_code == 201
    donator_id = create_response.get_json()["id"]

    # Update the donator
    response = client.put(
        f"/api/donators/{donator_id}",
        json={"name": "Updated Donator", "email": "updated@example.com"},
        headers=auth_headers,
    )

    assert response.status_code == 200
    data = response.get_json()
    assert data["name"] == "Updated Donator"
    assert data["email"] == "updated@example.com"
    assert data["street"] == "Test Street"  # Unchanged field


def test_delete_donator(client, auth_headers):
    """Test deleting a donator via API"""
    # Create a donator
    create_response = client.post(
        "/api/donators/",
        json={
            "name": "Test Donator",
            "street": "Test Street",
            "house_number": "123",
            "city": "Test City",
            "postal_code": "12345",
        },
        headers=auth_headers,
    )
    assert create_response.status_code == 201
    donator_id = create_response.get_json()["id"]

    # Delete the donator
    response = client.delete(f"/api/donators/{donator_id}", headers=auth_headers)
    assert response.status_code == 204

    # Verify donator is deleted
    get_response = client.get(f"/api/donators/{donator_id}", headers=auth_headers)
    assert get_response.status_code == 404


@pytest.mark.grant_permissions("donors", "items")
def test_delete_donator_with_items_returns_conflict(client, auth_headers):
    """A donator with prizes is refused with 409 and can be deleted once the prizes are gone."""
    donator_id = client.post(
        "/api/donators/", json={"name": "Test Donator"}, headers=auth_headers
    ).get_json()["id"]
    item = client.post(
        "/api/items",
        json={
            "name": "Prize",
            "donator_id": donator_id,
            "year": 2025,
            "unit_price": 10,
            "quantity": 1,
            "raffle_start_day": 1,
            "raffle_end_day": 24,
        },
        headers=auth_headers,
    )
    assert item.status_code == 201, item.get_json()

    response = client.delete(f"/api/donators/{donator_id}", headers=auth_headers)
    assert response.status_code == 409
    assert response.get_json()["error_code"] == "donator.has_items"

    client.delete(f"/api/items/{item.get_json()['id']}", headers=auth_headers)
    response = client.delete(f"/api/donators/{donator_id}", headers=auth_headers)
    assert response.status_code == 204


def test_invalid_email_format(client, auth_headers):
    """Test that invalid email format returns 400"""
    response = client.post(
        "/api/donators/",
        json={
            "name": "Test Donator",
            "street": "Test Street",
            "house_number": "123",
            "city": "Test City",
            "postal_code": "12345",
            "email": "invalid-email",
        },
        headers=auth_headers,
    )
    assert response.status_code == 400


def test_invalid_phone_format(client, auth_headers):
    """Test that invalid phone format returns 400"""
    response = client.post(
        "/api/donators/",
        json={
            "name": "Test Donator",
            "street": "Test Street",
            "house_number": "123",
            "city": "Test City",
            "postal_code": "12345",
            "phone": "abc",
        },
        headers=auth_headers,
    )
    assert response.status_code == 400


def test_list_donators_with_pagination(client, auth_headers):
    """Test listing donators with pagination"""
    # Create multiple donators
    for i in range(5):
        client.post(
            "/api/donators/",
            json={
                "name": f"Donator {i}",
                "street": f"Street {i}",
                "house_number": str(i),
                "city": "Test City",
                "postal_code": "12345",
            },
            headers=auth_headers,
        )

    # Get first page with 3 items
    response = client.get("/api/donators/?page=1&per_page=3", headers=auth_headers)
    assert response.status_code == 200
    data = response.get_json()
    assert "donators" in data
    assert "total" in data
    assert "page" in data
    assert "per_page" in data
    assert "total_pages" in data
    assert len(data["donators"]) == 3
    assert data["total"] == 5
    assert data["page"] == 1
    assert data["per_page"] == 3
    assert data["total_pages"] == 2


def test_list_donators_with_search(client, auth_headers):
    """Test listing donators with search filter"""
    # Create donators with different names
    client.post(
        "/api/donators/",
        json={
            "name": "Bäckerei Müller",
            "street": "Hauptstraße",
            "house_number": "1",
            "city": "München",
            "postal_code": "80331",
        },
        headers=auth_headers,
    )

    client.post(
        "/api/donators/",
        json={
            "name": "Metzgerei Schmidt",
            "street": "Bahnhofstraße",
            "house_number": "2",
            "city": "Berlin",
            "postal_code": "10115",
        },
        headers=auth_headers,
    )

    client.post(
        "/api/donators/",
        json={
            "name": "Café Müller",
            "street": "Ringstraße",
            "house_number": "3",
            "city": "Hamburg",
            "postal_code": "20095",
        },
        headers=auth_headers,
    )

    # Search for "Müller"
    response = client.get("/api/donators/?search=Müller", headers=auth_headers)
    assert response.status_code == 200
    data = response.get_json()
    assert data["total"] == 2
    assert all("Müller" in d["name"] for d in data["donators"])

    # Search by city
    response = client.get("/api/donators/?search=Berlin", headers=auth_headers)
    assert response.status_code == 200
    data = response.get_json()
    assert data["total"] == 1
    assert data["donators"][0]["city"] == "Berlin"


def test_list_donators_sorted_by_email_desc(client, auth_headers):
    """Test that sort_by=email&sort_order=desc orders the full dataset."""
    for name, email in [
        ("A Donator", "a@example.com"),
        ("B Donator", "b@example.com"),
        ("C Donator", "c@example.com"),
    ]:
        client.post(
            "/api/donators/", json={"name": name, "email": email}, headers=auth_headers
        )

    response = client.get(
        "/api/donators/?sort_by=email&sort_order=desc", headers=auth_headers
    )
    assert response.status_code == 200
    emails = [d["email"] for d in response.get_json()["donators"]]
    assert emails == ["c@example.com", "b@example.com", "a@example.com"]


def test_list_donators_invalid_sort_by(client, auth_headers):
    """Test that an unrecognized sort_by value is rejected with a clean 400."""
    response = client.get("/api/donators/?sort_by=notacolumn", headers=auth_headers)
    assert response.status_code == 400
    assert response.get_json()["error_code"] == "pagination.invalid_sort_by"


def test_list_donators_pagination_validation(client, auth_headers):
    """Test pagination parameter validation"""
    # Invalid page number
    response = client.get("/api/donators/?page=0", headers=auth_headers)
    assert response.status_code == 400

    # Invalid per_page (too high)
    response = client.get("/api/donators/?per_page=101", headers=auth_headers)
    assert response.status_code == 400

    # Invalid per_page (too low)
    response = client.get("/api/donators/?per_page=0", headers=auth_headers)
    assert response.status_code == 400


def test_list_donators_without_donors_permission_is_forbidden(
    client, app, test_organization
):
    """Test that a non-admin User with no 'donors' grant gets 403."""
    from flask_jwt_extended import create_access_token

    from app.features.membership.auth.domain.user_model import User

    with app.app_context():
        user = User(
            username="ungranted_donors_user",
            email="ungranted_donors_user@example.com",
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
        "/api/donators/", headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 403
    assert response.get_json()["error_code"] == "auth.feature_permission_required"


@pytest.mark.parametrize("sort_order", ["asc", "desc"])
def test_list_donators_sorted_by_tied_column_pages_without_gaps(
    client, auth_headers, sort_order
):
    """Paging through a sort on a non-unique column yields every row exactly once (AT-225).

    Several donators share a city and some have none; without a deterministic
    tiebreaker the order between tied rows isn't guaranteed across page
    requests, and NULL cities used to lead the DESC ordering.
    """
    created_ids = []
    for index in range(7):
        city = ["Berlin", "Berlin", None, "Hamburg", "Berlin", None, "Hamburg"][index]
        response = client.post(
            "/api/donators/",
            json={"name": f"Spender {index}", **({"city": city} if city else {})},
            headers=auth_headers,
        )
        assert response.status_code == 201
        created_ids.append(response.get_json()["id"])

    seen = []
    for page in (1, 2, 3, 4):
        response = client.get(
            f"/api/donators/?per_page=2&page={page}&sort_by=city&sort_order={sort_order}",
            headers=auth_headers,
        )
        assert response.status_code == 200
        seen.extend(d for d in response.get_json()["donators"])

    assert sorted(d["id"] for d in seen) == sorted(created_ids)
    cities = [d["city"] for d in seen]
    assert cities[-2:] == [None, None]
    ties = [d["id"] for d in seen if d["city"] == "Berlin"]
    assert ties == sorted(ties, reverse=sort_order == "desc")


def test_donator_timestamps_carry_the_utc_offset(client, auth_headers, test_organization):
    """List, detail and update return the stored UTC time with an explicit offset."""
    with client.application.app_context():
        session = get_org_session(test_organization["id"])
        donator = Donator(
            name="Zeit GmbH",
            created_at=datetime(2026, 6, 30, 23, 30),
            updated_at=datetime(2026, 12, 1, 23, 30),
        )
        session.add(donator)
        session.commit()
        donator_id = donator.id
        session.close()

    url = f"/api/donators/{donator_id}"
    listed = client.get("/api/donators/", headers=auth_headers).get_json()["donators"]
    detail = client.get(url, headers=auth_headers).get_json()
    updated = client.put(url, json={"name": "Zeit AG"}, headers=auth_headers).get_json()

    for data in (listed[0], detail, updated):
        assert data["created_at"] == "2026-06-30T23:30:00+00:00"
    for data in (listed[0], detail):
        assert data["updated_at"] == "2026-12-01T23:30:00+00:00"
    assert updated["updated_at"].endswith("+00:00")
