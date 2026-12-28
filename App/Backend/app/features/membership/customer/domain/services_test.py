"""
Tests for customer service layer.

Tests cover:
- Customer CRUD operations in service
- Winning numbers management in service
- Searching and pagination logic

These exercise CustomerService/WinningNumberService only through the real API
(client + auth_headers), never by calling the service classes directly. Both
services resolve their session via get_current_org_session(), which requires
a real request context carrying the JWT's organization_id claim (set up by
the before_request hook in app/core/shared/db/org_context.py) — a bare
app.app_context() has no such request, so direct service calls would raise
PermissionError("auth.organization_required") outside of a request.
"""

import pytest

# Grant test_user the 'customers' permission for every test in this module (AT-165).
#
# This file exercises CustomerService/WinningNumberService entirely
# through the real API (see module docstring) using auth_headers, which
# now requires the 'customers' feature permission.
pytestmark = pytest.mark.grant_permissions("customers")


class TestCustomerService:
    """Test CustomerService business logic."""

    def test_create_customer_basic(self, client, auth_headers):
        """Test creating customer via service."""
        response = client.post(
            "/api/customers",
            json={
                "first_name": "Max",
                "last_name": "Mustermann",
                "street": "Teststraße 1",
                "city": "Teststadt",
                "postal_code": "12345",
                "notes": "Test Notes",
            },
            headers=auth_headers,
        )

        assert response.status_code == 201
        data = response.get_json()
        assert data["id"] is not None
        assert data["first_name"] == "Max"
        assert data["last_name"] == "Mustermann"
        assert data["street"] == "Teststraße 1"
        assert data["city"] == "Teststadt"
        assert data["postal_code"] == "12345"

    def test_create_customer_with_winning_numbers(
        self, client, auth_headers, unique_winning_number
    ):
        """Test creating customer with winning numbers."""
        response = client.post(
            "/api/customers",
            json={
                "first_name": "Max",
                "last_name": "Mustermann",
                "winning_numbers": [
                    {"number": unique_winning_number, "year": 2024},
                    {"number": unique_winning_number + 1, "year": 2024},
                ],
            },
            headers=auth_headers,
        )

        assert response.status_code == 201
        data = response.get_json()
        assert len(data["winning_numbers"]) == 2

    def test_get_customer_by_id(self, client, auth_headers):
        """Test retrieving customer by ID."""
        create_response = client.post(
            "/api/customers",
            json={"first_name": "Max", "last_name": "Mustermann"},
            headers=auth_headers,
        )
        assert create_response.status_code == 201
        customer_id = create_response.get_json()["id"]

        response = client.get(f"/api/customers/{customer_id}", headers=auth_headers)
        assert response.status_code == 200
        assert response.get_json()["id"] == customer_id

    def test_get_all_customers_pagination(self, client, auth_headers):
        """Test customer pagination."""
        # Create test customers
        for i in range(15):
            client.post(
                "/api/customers",
                json={"first_name": f"Customer{i}", "last_name": f"Test{i}"},
                headers=auth_headers,
            )

        # Get first page
        response = client.get(
            "/api/customers?page=1&per_page=10", headers=auth_headers
        )
        assert response.status_code == 200
        data = response.get_json()
        assert len(data["customers"]) == 10
        assert data["total"] == 15

        # Get second page
        response = client.get(
            "/api/customers?page=2&per_page=10", headers=auth_headers
        )
        assert response.status_code == 200
        data = response.get_json()
        assert len(data["customers"]) == 5
        assert data["total"] == 15

    def test_get_all_customers_search(self, client, auth_headers):
        """Test customer search."""
        client.post(
            "/api/customers",
            json={"first_name": "Max", "last_name": "Mustermann"},
            headers=auth_headers,
        )
        client.post(
            "/api/customers",
            json={"first_name": "Anna", "last_name": "Schmidt"},
            headers=auth_headers,
        )
        client.post(
            "/api/customers",
            json={"first_name": "Peter", "last_name": "Müller"},
            headers=auth_headers,
        )

        # Search by first name
        response = client.get("/api/customers?search=Max", headers=auth_headers)
        assert response.status_code == 200
        data = response.get_json()
        assert data["total"] == 1
        assert data["customers"][0]["first_name"] == "Max"

        # Search by last name
        response = client.get("/api/customers?search=Schmidt", headers=auth_headers)
        assert response.status_code == 200
        data = response.get_json()
        assert data["total"] == 1
        assert data["customers"][0]["last_name"] == "Schmidt"

    def test_get_all_customers_search_by_address(self, client, auth_headers):
        """Search must also match street/city/postal_code (AT-171): these are
        displayed columns in the frontend's Customer table, so a search that
        skipped them would silently exclude visible data from results.
        """
        client.post(
            "/api/customers",
            json={
                "first_name": "Max",
                "last_name": "Mustermann",
                "street": "Hauptstraße 1",
                "city": "Musterstadt",
                "postal_code": "12345",
            },
            headers=auth_headers,
        )
        client.post(
            "/api/customers",
            json={
                "first_name": "Anna",
                "last_name": "Schmidt",
                "street": "Nebenweg 2",
                "city": "Andersdorf",
                "postal_code": "54321",
            },
            headers=auth_headers,
        )

        response = client.get("/api/customers?search=Hauptstraße", headers=auth_headers)
        assert response.status_code == 200
        data = response.get_json()
        assert data["total"] == 1
        assert data["customers"][0]["last_name"] == "Mustermann"

        response = client.get("/api/customers?search=Musterstadt", headers=auth_headers)
        assert response.status_code == 200
        data = response.get_json()
        assert data["total"] == 1
        assert data["customers"][0]["last_name"] == "Mustermann"

        response = client.get("/api/customers?search=54321", headers=auth_headers)
        assert response.status_code == 200
        data = response.get_json()
        assert data["total"] == 1
        assert data["customers"][0]["last_name"] == "Schmidt"

    def test_update_customer(self, client, auth_headers):
        """Test updating customer."""
        create_response = client.post(
            "/api/customers",
            json={
                "first_name": "Max",
                "last_name": "Mustermann",
                "street": "Alte Straße 1",
                "city": "Altstadt",
            },
            headers=auth_headers,
        )
        assert create_response.status_code == 201
        customer_id = create_response.get_json()["id"]

        response = client.put(
            f"/api/customers/{customer_id}",
            json={
                "first_name": "Maximilian",
                "street": "Neue Straße 2",
                "postal_code": "54321",
            },
            headers=auth_headers,
        )

        assert response.status_code == 200
        data = response.get_json()
        assert data["first_name"] == "Maximilian"
        assert data["last_name"] == "Mustermann"  # Unchanged
        assert data["street"] == "Neue Straße 2"
        assert data["city"] == "Altstadt"  # Unchanged
        assert data["postal_code"] == "54321"

    def test_delete_customer(self, client, auth_headers):
        """Test deleting customer."""
        create_response = client.post(
            "/api/customers",
            json={"first_name": "Max", "last_name": "Mustermann"},
            headers=auth_headers,
        )
        assert create_response.status_code == 201
        customer_id = create_response.get_json()["id"]

        response = client.delete(
            f"/api/customers/{customer_id}", headers=auth_headers
        )
        assert response.status_code == 204

        # Customer should be gone
        response = client.get(f"/api/customers/{customer_id}", headers=auth_headers)
        assert response.status_code == 404

    def test_add_winning_number(self, client, auth_headers, unique_winning_number):
        """Test adding winning number to customer."""
        create_response = client.post(
            "/api/customers",
            json={"first_name": "Max", "last_name": "Mustermann"},
            headers=auth_headers,
        )
        assert create_response.status_code == 201
        customer_id = create_response.get_json()["id"]

        response = client.post(
            f"/api/customers/{customer_id}/winning-numbers",
            json={"number": unique_winning_number, "year": 2024},
            headers=auth_headers,
        )

        assert response.status_code == 201
        data = response.get_json()
        assert data["number"] == unique_winning_number
        assert data["year"] == 2024
        assert data["customer_id"] == customer_id

    def test_add_duplicate_winning_number(
        self, client, auth_headers, unique_winning_number
    ):
        """Test that adding duplicate winning number raises error."""
        customer1_id = client.post(
            "/api/customers",
            json={"first_name": "Max", "last_name": "Mustermann"},
            headers=auth_headers,
        ).get_json()["id"]
        customer2_id = client.post(
            "/api/customers",
            json={"first_name": "Anna", "last_name": "Schmidt"},
            headers=auth_headers,
        ).get_json()["id"]

        response = client.post(
            f"/api/customers/{customer1_id}/winning-numbers",
            json={"number": unique_winning_number, "year": 2024},
            headers=auth_headers,
        )
        assert response.status_code == 201

        response = client.post(
            f"/api/customers/{customer2_id}/winning-numbers",
            json={"number": unique_winning_number, "year": 2024},
            headers=auth_headers,
        )
        assert response.status_code == 409
        assert response.get_json()["error_code"] == "winning_number.already_assigned"

    def test_remove_winning_number(self, client, auth_headers, unique_winning_number):
        """Test removing winning number."""
        customer_id = client.post(
            "/api/customers",
            json={"first_name": "Max", "last_name": "Mustermann"},
            headers=auth_headers,
        ).get_json()["id"]
        winning_number_id = client.post(
            f"/api/customers/{customer_id}/winning-numbers",
            json={"number": unique_winning_number, "year": 2024},
            headers=auth_headers,
        ).get_json()["id"]

        response = client.delete(
            f"/api/customers/winning-numbers/{winning_number_id}",
            headers=auth_headers,
        )
        assert response.status_code == 204

        # Winning number should be gone from the customer's detail view
        response = client.get(f"/api/customers/{customer_id}", headers=auth_headers)
        assert response.status_code == 200
        winning_number_ids = [
            wn["id"] for wn in response.get_json()["winning_numbers"]
        ]
        assert winning_number_id not in winning_number_ids

    def test_get_winning_numbers_by_year(
        self, client, auth_headers, unique_winning_number
    ):
        """Test getting winning numbers by year."""
        customer1_id = client.post(
            "/api/customers",
            json={"first_name": "Max", "last_name": "Mustermann"},
            headers=auth_headers,
        ).get_json()["id"]
        customer2_id = client.post(
            "/api/customers",
            json={"first_name": "Anna", "last_name": "Schmidt"},
            headers=auth_headers,
        ).get_json()["id"]

        client.post(
            f"/api/customers/{customer1_id}/winning-numbers",
            json={"number": unique_winning_number, "year": 2024},
            headers=auth_headers,
        )
        client.post(
            f"/api/customers/{customer2_id}/winning-numbers",
            json={"number": unique_winning_number + 1, "year": 2024},
            headers=auth_headers,
        )
        client.post(
            f"/api/customers/{customer1_id}/winning-numbers",
            json={"number": unique_winning_number + 2, "year": 2025},
            headers=auth_headers,
        )

        # Get 2024 winning numbers
        response = client.get(
            "/api/customers/winning-numbers/year/2024", headers=auth_headers
        )
        assert response.status_code == 200
        assert len(response.get_json()) == 2

        # Get 2025 winning numbers
        response = client.get(
            "/api/customers/winning-numbers/year/2025", headers=auth_headers
        )
        assert response.status_code == 200
        assert len(response.get_json()) == 1

    def test_get_customer_by_winning_number(
        self, client, auth_headers, unique_winning_number
    ):
        """Test finding customer by winning number."""
        customer_id = client.post(
            "/api/customers",
            json={"first_name": "Max", "last_name": "Mustermann"},
            headers=auth_headers,
        ).get_json()["id"]
        client.post(
            f"/api/customers/{customer_id}/winning-numbers",
            json={"number": unique_winning_number, "year": 2024},
            headers=auth_headers,
        )

        response = client.get(
            f"/api/customers/winning-numbers/search?number={unique_winning_number}&year=2024",
            headers=auth_headers,
        )
        assert response.status_code == 200
        assert response.get_json()["id"] == customer_id

        # Non-existent number
        response = client.get(
            "/api/customers/winning-numbers/search?number=999999&year=2024",
            headers=auth_headers,
        )
        assert response.status_code == 404
