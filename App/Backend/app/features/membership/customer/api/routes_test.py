"""
Test cases for customer routes.

This module tests all customer-related API endpoints including:
- Customer CRUD operations
- Winning number management
- Search and pagination functionality
- Year-based filtering
"""

from datetime import UTC, datetime

import pytest

from app import db

# Grant test_user the 'customers' permission for every test in this module (AT-165).
pytestmark = pytest.mark.grant_permissions("customers")


class TestCustomerList:
    """Test cases for customer list endpoints."""

    def test_get_customers_success(self, client, test_customer, auth_headers):
        """Test successful customer list retrieval."""
        response = client.get("/api/customers", headers=auth_headers)

        assert response.status_code == 200
        data = response.get_json()
        assert "customers" in data
        assert "total" in data
        assert "page" in data
        assert "per_page" in data
        assert "total_pages" in data
        assert len(data["customers"]) >= 1
        assert data["total"] >= 1

    def test_get_customers_without_auth(self, client):
        """Test customer list access without authentication."""
        response = client.get("/api/customers")

        assert response.status_code == 401
        data = response.get_json()
        assert "error" in data

    def test_get_customers_pagination(self, client, auth_headers, test_organization):
        """Test customer list pagination."""
        current_year = datetime.now(UTC).year

        # Create multiple customers with winning numbers for current year
        for i in range(5):
            client.post(
                "/api/customers",
                json={
                    "first_name": f"First{i}",
                    "last_name": f"Last{i}",
                    "email": f"customer{i}@example.com",
                    "winning_numbers": [{"number": 100 + i, "year": current_year}],
                },
                headers=auth_headers,
            )

        response = client.get("/api/customers?page=1&per_page=3", headers=auth_headers)

        assert response.status_code == 200
        data = response.get_json()
        assert len(data["customers"]) == 3
        assert data["page"] == 1
        assert data["per_page"] == 3
        assert data["total"] >= 5

    def test_get_customers_search(self, client, auth_headers, test_organization):
        """Test customer search functionality."""
        current_year = datetime.now(UTC).year

        # Create customers with searchable names and winning numbers
        client.post(
            "/api/customers",
            json={
                "first_name": "John",
                "last_name": "Doe",
                "email": "john@example.com",
                "winning_numbers": [{"number": 200, "year": current_year}],
            },
            headers=auth_headers,
        )
        client.post(
            "/api/customers",
            json={
                "first_name": "Jane",
                "last_name": "Smith",
                "email": "jane@example.com",
                "winning_numbers": [{"number": 201, "year": current_year}],
            },
            headers=auth_headers,
        )

        response = client.get("/api/customers?search=John", headers=auth_headers)

        assert response.status_code == 200
        data = response.get_json()
        assert len(data["customers"]) == 1
        assert data["customers"][0]["first_name"] == "John"
        assert data["customers"][0]["last_name"] == "Doe"

    def test_get_customers_search_matches_phone_email_notes(self, client, auth_headers):
        """Test that search also matches against phone, email, and notes."""
        client.post(
            "/api/customers",
            json={
                "first_name": "Max",
                "last_name": "Mustermann",
                "phone": "+49 555 123456",
                "email": "unique.mail@example.com",
                "notes": "VIP customer, handle with care",
            },
            headers=auth_headers,
        )
        client.post(
            "/api/customers",
            json={"first_name": "Other", "last_name": "Person"},
            headers=auth_headers,
        )

        for term in ["555 123456", "unique.mail", "VIP customer"]:
            response = client.get(f"/api/customers?search={term}", headers=auth_headers)
            assert response.status_code == 200
            data = response.get_json()
            assert data["total"] == 1, f"search={term!r} should match exactly one customer"
            assert data["customers"][0]["first_name"] == "Max"

    def test_get_customers_sorted_by_email_desc(self, client, auth_headers):
        """Test that sort_by=email&sort_order=desc orders the full dataset."""
        for first, email in [("A", "a@example.com"), ("Z", "z@example.com")]:
            client.post(
                "/api/customers",
                json={"first_name": first, "last_name": "Test", "email": email},
                headers=auth_headers,
            )

        response = client.get(
            "/api/customers?sort_by=email&sort_order=desc", headers=auth_headers
        )
        assert response.status_code == 200
        emails = [c["email"] for c in response.get_json()["customers"]]
        assert emails == ["z@example.com", "a@example.com"]

    def test_get_customers_sorted_by_notes_desc(self, client, auth_headers):
        """Test that sort_by=notes&sort_order=desc orders the full dataset."""
        for first, notes in [("A", "aaa notes"), ("Z", "zzz notes")]:
            client.post(
                "/api/customers",
                json={"first_name": first, "last_name": "Test", "notes": notes},
                headers=auth_headers,
            )

        response = client.get(
            "/api/customers?sort_by=notes&sort_order=desc", headers=auth_headers
        )
        assert response.status_code == 200
        notes = [c["notes"] for c in response.get_json()["customers"]]
        assert notes == ["zzz notes", "aaa notes"]

    def test_get_customers_invalid_sort_by(self, client, auth_headers):
        """Test that an unrecognized sort_by value is rejected with a clean 400."""
        response = client.get("/api/customers?sort_by=notacolumn", headers=auth_headers)
        assert response.status_code == 400
        assert response.get_json()["error_code"] == "pagination.invalid_sort_by"

    def test_get_customers_invalid_pagination(self, client, auth_headers):
        """Test customer list with invalid pagination parameters."""
        # Test invalid page
        response = client.get("/api/customers?page=0", headers=auth_headers)
        assert response.status_code == 400

        # Test invalid per_page
        response = client.get("/api/customers?per_page=0", headers=auth_headers)
        assert response.status_code == 400

        response = client.get("/api/customers?per_page=101", headers=auth_headers)
        assert response.status_code == 400

    def test_create_customer_success(self, client, auth_headers):
        """Test successful customer creation."""
        customer_data = {
            "first_name": "Test",
            "last_name": "Customer",
            "email": "test@example.com",
            "phone": "+1234567890",
            "street": "123 Test St",
            "city": "Test City",
            "postal_code": "12345",
            "notes": "Test notes",
        }

        response = client.post(
            "/api/customers", json=customer_data, headers=auth_headers
        )

        assert response.status_code == 201
        data = response.get_json()
        assert data["first_name"] == "Test"
        assert data["last_name"] == "Customer"
        assert data["email"] == "test@example.com"
        assert "id" in data
        assert "created_at" in data

    def test_create_customer_minimal_data(self, client, auth_headers):
        """Test customer creation with minimal required data."""
        customer_data = {"first_name": "Minimal", "last_name": "Customer"}

        response = client.post(
            "/api/customers", json=customer_data, headers=auth_headers
        )

        assert response.status_code == 201
        data = response.get_json()
        assert data["first_name"] == "Minimal"
        assert data["last_name"] == "Customer"
        assert data["email"] is None

    def test_create_customer_with_winning_numbers(self, client, auth_headers):
        """Test customer creation with winning numbers."""
        customer_data = {
            "first_name": "Lucky",
            "last_name": "Winner",
            "email": "lucky@example.com",
            "winning_numbers": [
                {"number": 42, "year": 2024},
                {"number": 123, "year": 2024},
            ],
        }

        response = client.post(
            "/api/customers", json=customer_data, headers=auth_headers
        )

        assert response.status_code == 201
        data = response.get_json()
        assert len(data["winning_numbers"]) == 2
        assert data["winning_numbers"][0]["number"] == 42
        assert data["winning_numbers"][0]["year"] == 2024

    def test_create_customer_validation_error(self, client, auth_headers):
        """Test customer creation with validation errors."""
        # Missing required fields
        response = client.post(
            "/api/customers", json={"first_name": "Test"}, headers=auth_headers
        )

        assert response.status_code == 400

        # Empty required fields
        response = client.post(
            "/api/customers",
            json={"first_name": "", "last_name": "Test"},
            headers=auth_headers,
        )

        assert response.status_code == 400

    def test_create_customer_without_auth(self, client):
        """Test customer creation without authentication."""
        customer_data = {"first_name": "Test", "last_name": "Customer"}

        response = client.post("/api/customers", json=customer_data)

        assert response.status_code == 401


class TestCustomerDetail:
    """Test cases for customer detail endpoints."""

    def test_get_customer_success(self, client, test_customer, auth_headers):
        """Test successful customer retrieval."""
        response = client.get(
            f'/api/customers/{test_customer["id"]}', headers=auth_headers
        )

        assert response.status_code == 200
        data = response.get_json()
        assert data["id"] == test_customer["id"]
        assert data["first_name"] == test_customer["first_name"]
        assert data["last_name"] == test_customer["last_name"]
        assert "winning_numbers" in data

    def test_get_customer_not_found(self, client, auth_headers):
        """Test customer retrieval for non-existent customer.

        Also asserts the status/timestamp fields (AT-179) on a domain-error
        (NotFoundError) response, as distinct from the generic missing-route
        404 covered by health_test.py's test_missing_route_returns_json_404.
        """
        response = client.get("/api/customers/99999", headers=auth_headers)

        assert response.status_code == 404
        data = response.get_json()
        assert "error" in data
        assert data["status"] == 404
        assert data["error_code"] == "customer.not_found"
        assert "timestamp" in data

    def test_get_customer_without_auth(self, client, test_customer):
        """Test customer retrieval without authentication."""
        response = client.get(f'/api/customers/{test_customer["id"]}')

        assert response.status_code == 401

    def test_update_customer_success(self, client, test_customer, auth_headers):
        """Test successful customer update."""
        update_data = {"first_name": "Updated", "email": "updated@example.com"}

        response = client.put(
            f'/api/customers/{test_customer["id"]}',
            json=update_data,
            headers=auth_headers,
        )

        assert response.status_code == 200
        data = response.get_json()
        assert data["first_name"] == "Updated"
        assert data["email"] == "updated@example.com"
        assert data["last_name"] == test_customer["last_name"]  # Unchanged

    def test_update_customer_clear_fields(self, client, test_customer, auth_headers):
        """Test updating customer to clear optional fields."""
        update_data = {
            "email": "",  # Clear email
            "phone": "",  # Clear phone
        }

        response = client.put(
            f'/api/customers/{test_customer["id"]}',
            json=update_data,
            headers=auth_headers,
        )

        assert response.status_code == 200
        data = response.get_json()
        assert data["email"] is None
        assert data["phone"] is None

    def test_update_customer_not_found(self, client, auth_headers):
        """Test updating non-existent customer."""
        update_data = {"first_name": "Updated"}

        response = client.put(
            "/api/customers/99999", json=update_data, headers=auth_headers
        )

        assert response.status_code == 404

    def test_update_customer_validation_error(
        self, client, test_customer, auth_headers
    ):
        """Test customer update with validation errors."""
        update_data = {"first_name": ""}  # Empty required field

        response = client.put(
            f'/api/customers/{test_customer["id"]}',
            json=update_data,
            headers=auth_headers,
        )

        assert response.status_code == 400

    def test_update_customer_without_auth(self, client, test_customer):
        """Test customer update without authentication."""
        update_data = {"first_name": "Updated"}

        response = client.put(f'/api/customers/{test_customer["id"]}', json=update_data)

        assert response.status_code == 401

    def test_delete_customer_success(self, client, test_customer, auth_headers):
        """Test successful customer deletion."""
        response = client.delete(
            f'/api/customers/{test_customer["id"]}', headers=auth_headers
        )

        assert response.status_code == 204

        # Verify customer is deleted
        response = client.get(
            f'/api/customers/{test_customer["id"]}', headers=auth_headers
        )
        assert response.status_code == 404

    def test_delete_customer_not_found(self, client, auth_headers):
        """Test deleting non-existent customer."""
        response = client.delete("/api/customers/99999", headers=auth_headers)

        assert response.status_code == 404

    def test_delete_customer_without_auth(self, client, test_customer):
        """Test customer deletion without authentication."""
        response = client.delete(f'/api/customers/{test_customer["id"]}')

        assert response.status_code == 401


class TestCustomerWinningNumbers:
    """Test cases for customer winning number management."""

    def test_add_winning_number_success(self, client, test_customer, auth_headers):
        """Test successful winning number addition."""
        winning_data = {"number": 42, "year": 2024}

        response = client.post(
            f'/api/customers/{test_customer["id"]}/winning-numbers',
            json=winning_data,
            headers=auth_headers,
        )

        assert response.status_code == 201
        data = response.get_json()
        assert data["number"] == 42
        assert data["year"] == 2024
        assert data["customer_id"] == test_customer["id"]

    def test_add_winning_number_customer_not_found(self, client, auth_headers):
        """Test adding winning number to non-existent customer."""
        winning_data = {"number": 42, "year": 2024}

        response = client.post(
            "/api/customers/99999/winning-numbers",
            json=winning_data,
            headers=auth_headers,
        )

        assert response.status_code == 404

    def test_add_winning_number_validation_error(
        self, client, test_customer, auth_headers
    ):
        """Test adding winning number with validation errors."""
        # Invalid number
        winning_data = {"number": 0, "year": 2024}
        response = client.post(
            f'/api/customers/{test_customer["id"]}/winning-numbers',
            json=winning_data,
            headers=auth_headers,
        )
        assert response.status_code == 400

        # Invalid year
        winning_data = {"number": 42, "year": 1999}
        response = client.post(
            f'/api/customers/{test_customer["id"]}/winning-numbers',
            json=winning_data,
            headers=auth_headers,
        )
        assert response.status_code == 400

    def test_add_winning_number_without_auth(self, client, test_customer):
        """Test adding winning number without authentication."""
        winning_data = {"number": 42, "year": 2024}

        response = client.post(
            f'/api/customers/{test_customer["id"]}/winning-numbers', json=winning_data
        )

        assert response.status_code == 401

    def test_remove_winning_number_success(self, client, test_customer, auth_headers):
        """Test successful winning number removal."""
        # First add a winning number
        create_response = client.post(
            f'/api/customers/{test_customer["id"]}/winning-numbers',
            json={"number": 42, "year": 2024},
            headers=auth_headers,
        )
        assert create_response.status_code == 201
        winning_number_id = create_response.get_json()["id"]

        response = client.delete(
            f"/api/customers/winning-numbers/{winning_number_id}", headers=auth_headers
        )

        assert response.status_code == 204

    def test_remove_winning_number_not_found(self, client, auth_headers):
        """Test removing non-existent winning number."""
        response = client.delete(
            "/api/customers/winning-numbers/99999", headers=auth_headers
        )

        assert response.status_code == 404

    def _add_number(self, client, auth_headers, customer_id, number, year):
        """Add a winning number via the API and return its id."""
        response = client.post(
            f"/api/customers/{customer_id}/winning-numbers",
            json={"number": number, "year": year},
            headers=auth_headers,
        )
        assert response.status_code == 201
        return response.get_json()["id"]

    def test_remove_winning_number_locked_after_draw(
        self, client, test_customer, auth_headers, mark_year_drawn
    ):
        """A winning number of a drawn year cannot be removed (#965).

        Draw assignments reference the number by value, so deleting it
        would cut the winner's link to the customer.
        """
        winning_number_id = self._add_number(
            client, auth_headers, test_customer["id"], 77, 2024
        )
        mark_year_drawn(2024)

        response = client.delete(
            f"/api/customers/winning-numbers/{winning_number_id}", headers=auth_headers
        )

        assert response.status_code == 400
        assert response.get_json()["error_code"] == "winning_number.locked_after_draw"
        numbers = client.get(
            "/api/customers/winning-numbers/year/2024", headers=auth_headers
        ).get_json()
        assert any(wn["number"] == 77 for wn in numbers)

    def test_remove_winning_number_other_year_drawn(
        self, client, test_customer, auth_headers, mark_year_drawn
    ):
        """The lock is per year: a draw in 2023 does not lock 2024 numbers (#965)."""
        winning_number_id = self._add_number(
            client, auth_headers, test_customer["id"], 77, 2024
        )
        mark_year_drawn(2023)

        response = client.delete(
            f"/api/customers/winning-numbers/{winning_number_id}", headers=auth_headers
        )

        assert response.status_code == 204

    def test_add_winning_number_locked_after_draw(
        self, client, test_customer, auth_headers, mark_year_drawn
    ):
        """No winning number can be added to a drawn year (#965).

        A new number matching a drawn but unowned value would attach a
        winner after the draw.
        """
        mark_year_drawn(2024)

        response = client.post(
            f"/api/customers/{test_customer['id']}/winning-numbers",
            json={"number": 78, "year": 2024},
            headers=auth_headers,
        )

        assert response.status_code == 400
        assert (
            response.get_json()["error_code"] == "winning_number.add_locked_after_draw"
        )
        numbers = client.get(
            "/api/customers/winning-numbers/year/2024", headers=auth_headers
        ).get_json()
        assert not any(wn["number"] == 78 for wn in numbers)

    def test_add_winning_number_other_year_drawn(
        self, client, test_customer, auth_headers, mark_year_drawn
    ):
        """The add lock is per year: a draw in 2023 leaves 2024 open (#965)."""
        mark_year_drawn(2023)

        self._add_number(client, auth_headers, test_customer["id"], 78, 2024)

    def test_create_customer_with_number_of_drawn_year_rejected(
        self, client, auth_headers, mark_year_drawn
    ):
        """Creating a customer with a number of a drawn year adds a number, so it is locked (#965)."""
        mark_year_drawn(2024)

        response = client.post(
            "/api/customers",
            json={
                "first_name": "Late",
                "last_name": "Buyer",
                "winning_numbers": [
                    {"number": 79, "year": 2025},
                    {"number": 80, "year": 2024},
                ],
            },
            headers=auth_headers,
        )

        assert response.status_code == 400
        assert (
            response.get_json()["error_code"] == "winning_number.add_locked_after_draw"
        )
        for year in (2024, 2025):
            numbers = client.get(
                f"/api/customers/winning-numbers/year/{year}", headers=auth_headers
            ).get_json()
            assert numbers == []

    def test_remove_winning_number_without_auth(
        self, client, test_customer, auth_headers
    ):
        """Test removing winning number without authentication."""
        # First add a winning number (authenticated, just to set up the fixture data)
        create_response = client.post(
            f'/api/customers/{test_customer["id"]}/winning-numbers',
            json={"number": 42, "year": 2024},
            headers=auth_headers,
        )
        assert create_response.status_code == 201
        winning_number_id = create_response.get_json()["id"]

        response = client.delete(f"/api/customers/winning-numbers/{winning_number_id}")

        assert response.status_code == 401


class TestWinningNumberBulkGenerate:
    """Test cases for bulk-generating blank winning numbers."""

    def test_bulk_generate_success(self, client, auth_headers):
        """Generates the requested count and returns the created count."""
        response = client.post(
            "/api/customers/winning-numbers/bulk",
            json={"year": 2030, "count": 5},
            headers=auth_headers,
        )

        assert response.status_code == 201
        assert response.get_json() == {"created": 5}

    def test_bulk_generate_rejects_count_below_one(self, client, auth_headers):
        """count must be at least 1."""
        response = client.post(
            "/api/customers/winning-numbers/bulk",
            json={"year": 2030, "count": 0},
            headers=auth_headers,
        )

        assert response.status_code == 400
        assert response.get_json()["error_code"] == "winning_number.bulk_count_invalid"

    def test_bulk_generate_rejects_a_rerun(self, client, auth_headers):
        """A second run for the same year is rejected, not silently skipped."""
        client.post(
            "/api/customers/winning-numbers/bulk",
            json={"year": 2031, "count": 5},
            headers=auth_headers,
        )

        response = client.post(
            "/api/customers/winning-numbers/bulk",
            json={"year": 2031, "count": 5},
            headers=auth_headers,
        )

        assert response.status_code == 409
        assert (
            response.get_json()["error_code"]
            == "winning_number.bulk_already_generated"
        )

    def test_bulk_generate_locked_after_draw(
        self, client, auth_headers, mark_year_drawn
    ):
        """Blank numbers cannot be generated for a drawn year (#965)."""
        mark_year_drawn(2032)

        response = client.post(
            "/api/customers/winning-numbers/bulk",
            json={"year": 2032, "count": 5},
            headers=auth_headers,
        )

        assert response.status_code == 400
        assert (
            response.get_json()["error_code"] == "winning_number.add_locked_after_draw"
        )
        numbers = client.get(
            "/api/customers/winning-numbers/year/2032", headers=auth_headers
        ).get_json()
        assert numbers == []

    def test_bulk_generate_without_auth(self, client):
        """The bulk-generate route requires authentication."""
        response = client.post(
            "/api/customers/winning-numbers/bulk",
            json={"year": 2030, "count": 5},
        )

        assert response.status_code == 401

    def test_bulk_generate_without_customers_permission_is_forbidden(
        self, client, app, test_organization
    ):
        """A non-admin User with no 'customers' grant gets 403."""
        from flask_jwt_extended import create_access_token

        from app import db
        from app.features.membership.auth.domain.user_model import User

        with app.app_context():
            user = User(
                username="ungranted_customers_user",
                email="ungranted_customers_user@example.com",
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

        response = client.post(
            "/api/customers/winning-numbers/bulk",
            json={"year": 2030, "count": 5},
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 403
        assert response.get_json()["error_code"] == "auth.feature_permission_required"


class TestWinningNumbersByYear:
    """Test cases for winning numbers by year endpoints."""

    def test_get_winning_numbers_by_year_success(
        self, client, test_customer, auth_headers
    ):
        """Test successful retrieval of winning numbers by year."""
        # Add winning numbers for different years
        for number, year in ((43, 2024), (123, 2024), (456, 2023)):
            client.post(
                f'/api/customers/{test_customer["id"]}/winning-numbers',
                json={"number": number, "year": year},
                headers=auth_headers,
            )

        response = client.get(
            "/api/customers/winning-numbers/year/2024", headers=auth_headers
        )

        assert response.status_code == 200
        data = response.get_json()
        assert len(data) == 2
        assert all(wn["year"] == 2024 for wn in data)
        assert all("customer" in wn for wn in data)

    def test_get_winning_numbers_by_year_empty(self, client, auth_headers):
        """Test retrieving winning numbers for year with no data."""
        response = client.get(
            "/api/customers/winning-numbers/year/2025", headers=auth_headers
        )

        assert response.status_code == 200
        data = response.get_json()
        assert len(data) == 0

    def test_get_winning_numbers_by_year_without_auth(self, client):
        """Test retrieving winning numbers by year without authentication."""
        response = client.get("/api/customers/winning-numbers/year/2024")

        assert response.status_code == 401


class TestWinningNumberSearch:
    """Test cases for winning number search endpoints."""

    def test_find_customer_by_winning_number_success(
        self, client, test_customer, auth_headers
    ):
        """Test successful customer search by winning number."""
        # Add a winning number
        client.post(
            f'/api/customers/{test_customer["id"]}/winning-numbers',
            json={"number": 42, "year": 2024},
            headers=auth_headers,
        )

        response = client.get(
            "/api/customers/winning-numbers/search?number=42&year=2024",
            headers=auth_headers,
        )

        assert response.status_code == 200
        data = response.get_json()
        assert data["id"] == test_customer["id"]
        assert data["first_name"] == test_customer["first_name"]
        assert len(data["winning_numbers"]) >= 1

    def test_find_customer_by_winning_number_not_found(self, client, auth_headers):
        """Test searching for non-existent winning number."""
        response = client.get(
            "/api/customers/winning-numbers/search?number=999&year=2024",
            headers=auth_headers,
        )

        assert response.status_code == 404
        data = response.get_json()
        assert "error" in data

    def test_find_customer_by_winning_number_missing_params(self, client, auth_headers):
        """Test searching without required parameters."""
        # Missing number
        response = client.get(
            "/api/customers/winning-numbers/search?year=2024", headers=auth_headers
        )
        assert response.status_code == 400

        # Missing year
        response = client.get(
            "/api/customers/winning-numbers/search?number=42", headers=auth_headers
        )
        assert response.status_code == 400

    def test_find_customer_by_winning_number_without_auth(self, client):
        """Test searching by winning number without authentication."""
        response = client.get(
            "/api/customers/winning-numbers/search?number=42&year=2024"
        )

        assert response.status_code == 401


class TestCustomerYearFiltering:
    """Test cases for year-based customer filtering."""

    def test_get_customers_filtered_by_year(self, client, auth_headers):
        """Test customer list filtering by specific year.

        NOTE: All customers are returned, but their winning_numbers are filtered by year.
        """
        # Create customers with winning numbers in different years
        customer_2023 = client.post(
            "/api/customers",
            json={
                "first_name": "Customer",
                "last_name": "2023",
                "email": "c2023@example.com",
                "winning_numbers": [{"number": 100, "year": 2023}],
            },
            headers=auth_headers,
        ).get_json()

        customer_2024 = client.post(
            "/api/customers",
            json={
                "first_name": "Customer",
                "last_name": "2024",
                "email": "c2024@example.com",
                "winning_numbers": [{"number": 200, "year": 2024}],
            },
            headers=auth_headers,
        ).get_json()

        customer_both = client.post(
            "/api/customers",
            json={
                "first_name": "Customer",
                "last_name": "Both",
                "email": "both@example.com",
                "winning_numbers": [
                    {"number": 300, "year": 2023},
                    {"number": 400, "year": 2024},
                ],
            },
            headers=auth_headers,
        ).get_json()

        # Test filtering for 2023 - ALL customers are returned
        response = client.get("/api/customers?year=2023", headers=auth_headers)
        assert response.status_code == 200
        data = response.get_json()
        customer_ids = [c["id"] for c in data["customers"]]

        # All 3 customers should be returned
        assert customer_2023["id"] in customer_ids
        assert customer_2024["id"] in customer_ids  # Changed: customer is shown
        assert customer_both["id"] in customer_ids

        # But winning numbers are filtered by year
        for customer in data["customers"]:
            if customer["id"] == customer_2023["id"]:
                assert len(customer["winning_numbers"]) == 1
                assert customer["winning_numbers"][0]["year"] == 2023
            elif customer["id"] == customer_2024["id"]:
                assert len(customer["winning_numbers"]) == 0  # No 2023 winning numbers
            elif customer["id"] == customer_both["id"]:
                assert len(customer["winning_numbers"]) == 1
                assert customer["winning_numbers"][0]["year"] == 2023

        # Test filtering for 2024 - ALL customers are returned
        response = client.get("/api/customers?year=2024", headers=auth_headers)
        assert response.status_code == 200
        data = response.get_json()
        customer_ids = [c["id"] for c in data["customers"]]

        # All 3 customers should be returned
        assert customer_2024["id"] in customer_ids
        assert customer_both["id"] in customer_ids
        assert customer_2023["id"] in customer_ids  # Changed: customer is shown

        # But winning numbers are filtered by year
        for customer in data["customers"]:
            if customer["id"] == customer_2024["id"]:
                assert len(customer["winning_numbers"]) == 1
                assert customer["winning_numbers"][0]["year"] == 2024
            elif customer["id"] == customer_2023["id"]:
                assert len(customer["winning_numbers"]) == 0  # No 2024 winning numbers
            elif customer["id"] == customer_both["id"]:
                assert len(customer["winning_numbers"]) == 1
                assert customer["winning_numbers"][0]["year"] == 2024

    def test_get_customers_defaults_to_current_calendar_year(self, client, auth_headers):
        """Test that customer list defaults to the current calendar year when no year parameter is provided.

        AT-142: there is no more shared/settable "current year" — omitting
        `year` always means "today's calendar year", a stateless default
        that isn't itself settable via any API (unlike the old, removed
        YearContext singleton this replaced).

        NOTE: All customers are returned, but their winning_numbers are filtered by year.
        """
        current_year = datetime.now(UTC).year
        other_year = current_year - 1

        # Create customer with winning number in the current year
        customer_current = client.post(
            "/api/customers",
            json={
                "first_name": "Customer",
                "last_name": "Current",
                "email": "ccurrent@example.com",
                "winning_numbers": [{"number": 500, "year": current_year}],
            },
            headers=auth_headers,
        ).get_json()

        # Create customer with winning number in a different year
        customer_other = client.post(
            "/api/customers",
            json={
                "first_name": "Customer",
                "last_name": "Other",
                "email": "cother@example.com",
                "winning_numbers": [{"number": 600, "year": other_year}],
            },
            headers=auth_headers,
        ).get_json()

        # Request without year parameter should default to the current calendar year
        response = client.get("/api/customers", headers=auth_headers)
        assert response.status_code == 200
        data = response.get_json()
        customer_ids = [c["id"] for c in data["customers"]]

        # Both customers should be returned
        assert customer_current["id"] in customer_ids
        assert customer_other["id"] in customer_ids

        # But winning numbers are filtered by the current year
        for customer in data["customers"]:
            if customer["id"] == customer_current["id"]:
                assert len(customer["winning_numbers"]) == 1
                assert customer["winning_numbers"][0]["year"] == current_year
            elif customer["id"] == customer_other["id"]:
                assert len(customer["winning_numbers"]) == 0

    def test_customer_winning_numbers_filtered_by_year(self, client, auth_headers):
        """Test that customer detail only shows winning numbers for specified year."""
        # Create customer with winning numbers in multiple years
        customer = client.post(
            "/api/customers",
            json={
                "first_name": "Multi",
                "last_name": "Year",
                "email": "multi@example.com",
                "winning_numbers": [
                    {"number": 111, "year": 2022},
                    {"number": 222, "year": 2023},
                    {"number": 333, "year": 2024},
                ],
            },
            headers=auth_headers,
        ).get_json()

        # Get customer with year filter
        response = client.get(
            f'/api/customers/{customer["id"]}?year=2023', headers=auth_headers
        )
        assert response.status_code == 200
        data = response.get_json()

        # Should only show winning numbers for 2023
        assert len(data["winning_numbers"]) == 1
        assert data["winning_numbers"][0]["year"] == 2023
        assert data["winning_numbers"][0]["number"] == 222

    def test_customer_all_winning_numbers_without_year_filter(
        self, client, auth_headers
    ):
        """Test that customer detail shows all winning numbers when no year is specified."""
        # Create customer with winning numbers in multiple years
        customer = client.post(
            "/api/customers",
            json={
                "first_name": "All",
                "last_name": "Years",
                "email": "all@example.com",
                "winning_numbers": [
                    {"number": 777, "year": 2021},
                    {"number": 888, "year": 2022},
                    {"number": 999, "year": 2023},
                ],
            },
            headers=auth_headers,
        ).get_json()

        # Get customer without year filter
        response = client.get(f'/api/customers/{customer["id"]}', headers=auth_headers)
        assert response.status_code == 200
        data = response.get_json()

        # Should show all winning numbers
        assert len(data["winning_numbers"]) == 3
        years = [wn["year"] for wn in data["winning_numbers"]]
        assert 2021 in years
        assert 2022 in years
        assert 2023 in years

    def test_year_filter_with_search(self, client, auth_headers):
        """Test that year filtering works together with search.

        NOTE: All matching customers are returned, but winning_numbers are filtered by year.
        """
        # Create customers with searchable names in different years
        client.post(
            "/api/customers",
            json={
                "first_name": "John",
                "last_name": "2023",
                "email": "john2023@example.com",
                "winning_numbers": [{"number": 1001, "year": 2023}],
            },
            headers=auth_headers,
        )

        client.post(
            "/api/customers",
            json={
                "first_name": "John",
                "last_name": "2024",
                "email": "john2024@example.com",
                "winning_numbers": [{"number": 1002, "year": 2024}],
            },
            headers=auth_headers,
        )

        client.post(
            "/api/customers",
            json={
                "first_name": "Jane",
                "last_name": "2024",
                "email": "jane2024@example.com",
                "winning_numbers": [{"number": 1003, "year": 2024}],
            },
            headers=auth_headers,
        )

        # Search for "John" in year 2024
        response = client.get(
            "/api/customers?search=John&year=2024", headers=auth_headers
        )
        assert response.status_code == 200
        data = response.get_json()

        # Both Johns should be returned (search filters customers, not year)
        assert data["total"] == 2
        assert all(c["first_name"] == "John" for c in data["customers"])

        # But winning numbers are filtered by year 2024
        for customer in data["customers"]:
            if customer["last_name"] == "2023":
                assert len(customer["winning_numbers"]) == 0  # No 2024 winning numbers
            elif customer["last_name"] == "2024":
                assert len(customer["winning_numbers"]) == 1
                assert customer["winning_numbers"][0]["year"] == 2024

    def test_year_filter_with_pagination(self, client, auth_headers):
        """Test that year filtering works with pagination."""
        # Create multiple customers with winning numbers in 2026
        for i in range(5):
            client.post(
                "/api/customers",
                json={
                    "first_name": f"Customer{i}",
                    "last_name": "2026",
                    "email": f"c{i}@example.com",
                    "winning_numbers": [{"number": 2000 + i, "year": 2026}],
                },
                headers=auth_headers,
            )

        # Get first page with year filter
        response = client.get(
            "/api/customers?year=2026&page=1&per_page=3", headers=auth_headers
        )
        assert response.status_code == 200
        data = response.get_json()

        assert len(data["customers"]) == 3
        assert data["total"] >= 5
        assert data["page"] == 1
        assert data["per_page"] == 3


def test_list_customers_without_customers_permission_is_forbidden(
    client, app, test_organization
):
    """Test that a non-admin User with no 'customers' grant gets 403."""
    from flask_jwt_extended import create_access_token

    from app.features.membership.auth.domain.user_model import User

    with app.app_context():
        user = User(
            username="ungranted_customers_user",
            email="ungranted_customers_user@example.com",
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
        "/api/customers", headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 403
    assert response.get_json()["error_code"] == "auth.feature_permission_required"


def _set_pending_contact_change(app, test_organization, customer_id, pending):
    """Directly set a customer's pending_contact_change for test setup.

    Mirrors the pattern in ``app/conftest.py``'s ``test_customer`` fixture:
    business-model reads/writes resolve through an org-scoped session
    (``get_org_session``) rather than ``db.session``, so a request context
    is opened purely to give that call somewhere to store ``g.org_session``.
    """
    from flask import g

    from app.core.shared.db.org_engine import get_org_session
    from app.features.membership.customer.domain.models import Customer

    with app.app_context(), app.test_request_context("/"):
        g.org_session = get_org_session(test_organization["id"])
        customer = g.org_session.get(Customer, customer_id)
        customer.pending_contact_change = pending
        g.org_session.commit()


class TestAcceptContactChangeRoute:
    """Test cases for the admin accept-contact-change route."""

    def test_accepts_and_returns_updated_customer(
        self, client, app, test_organization, test_customer, auth_headers
    ):
        """Accepting applies the pending fields and clears the pending change."""
        _set_pending_contact_change(
            app,
            test_organization,
            test_customer["id"],
            {
                "first_name": "Grace",
                "last_name": "Hopper",
                "street": "Navy Yard 1",
                "city": "Arlington",
                "postal_code": "22202",
                "requested_at": "2026-08-31T12:00:00+00:00",
            },
        )

        response = client.post(
            f'/api/customers/{test_customer["id"]}/accept-contact-change',
            headers=auth_headers,
        )

        assert response.status_code == 200
        data = response.get_json()
        assert data["first_name"] == "Grace"
        assert data["last_name"] == "Hopper"
        assert data["street"] == "Navy Yard 1"
        assert data["city"] == "Arlington"
        assert data["postal_code"] == "22202"
        assert data["pending_contact_change"] is None

    def test_404_for_unknown_customer(self, client, auth_headers):
        """Accepting a non-existent customer's change returns 404."""
        response = client.post(
            "/api/customers/999999/accept-contact-change", headers=auth_headers
        )
        assert response.status_code == 404

    def test_404_when_customer_has_no_pending_change(
        self, client, test_customer, auth_headers
    ):
        """A real customer with no unresolved pending change is a 404, not a 400."""
        response = client.post(
            f'/api/customers/{test_customer["id"]}/accept-contact-change',
            headers=auth_headers,
        )
        assert response.status_code == 404
        assert (
            response.get_json()["error_code"] == "customer.no_pending_contact_change"
        )

    def test_without_auth(self, client, test_customer):
        """The route requires authentication."""
        response = client.post(
            f'/api/customers/{test_customer["id"]}/accept-contact-change'
        )
        assert response.status_code == 401


class TestRejectContactChangeRoute:
    """Test cases for the admin reject-contact-change route."""

    def test_rejects_and_clears_pending(
        self, client, app, test_organization, test_customer, auth_headers
    ):
        """Rejecting clears the pending change without touching live fields."""
        _set_pending_contact_change(
            app,
            test_organization,
            test_customer["id"],
            {
                "first_name": "A.",
                "last_name": "L.",
                "street": "X",
                "city": "Munich",
                "postal_code": "80331",
                "requested_at": "2026-08-31T12:00:00+00:00",
            },
        )

        response = client.post(
            f'/api/customers/{test_customer["id"]}/reject-contact-change',
            headers=auth_headers,
        )

        assert response.status_code == 200
        data = response.get_json()
        assert data["first_name"] == test_customer["first_name"]
        assert data["last_name"] == test_customer["last_name"]
        assert data["pending_contact_change"] is None

    def test_404_for_unknown_customer(self, client, auth_headers):
        """Rejecting a non-existent customer's change returns 404."""
        response = client.post(
            "/api/customers/999999/reject-contact-change", headers=auth_headers
        )
        assert response.status_code == 404

    def test_404_when_customer_has_no_pending_change(
        self, client, test_customer, auth_headers
    ):
        """A real customer with no unresolved pending change is a 404, not a 400."""
        response = client.post(
            f'/api/customers/{test_customer["id"]}/reject-contact-change',
            headers=auth_headers,
        )
        assert response.status_code == 404
        assert (
            response.get_json()["error_code"] == "customer.no_pending_contact_change"
        )

    def test_without_auth(self, client, test_customer):
        """The route requires authentication."""
        response = client.post(
            f'/api/customers/{test_customer["id"]}/reject-contact-change'
        )
        assert response.status_code == 401
