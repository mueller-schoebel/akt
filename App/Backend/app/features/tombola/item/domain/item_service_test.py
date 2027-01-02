"""
Tests for Item Service, exercised through the real API.

These exercise ItemService/BlockAssignmentService only through the real API
(client + auth_headers), never by calling the service classes directly. Both
services resolve their session via get_current_org_session(), which requires
a real request context carrying the JWT's organization_id claim (set up by
the before_request hook in app/core/shared/db/org_context.py) — a bare
app.app_context() has no such request, so direct service calls would raise
PermissionError("auth.organization_required") outside of a request.
"""

from datetime import UTC, datetime

import pytest

# Grant test_user the 'items' and 'donors' permissions for every test in this module (AT-165).
#
# This file exercises ItemService/BlockAssignmentService entirely through
# the real API (see module docstring) using auth_headers, which now
# requires the 'items' feature permission. It also needs 'donors': every
# test creates its donator fixtures via `_create_donator()`, which posts
# to the real `/api/donators/` route (`feature_permission_required("donors")`
# in `app/features/membership/donator/api/routes.py`) rather than writing
# the Donator row directly, so that route's own permission check applies too.
pytestmark = pytest.mark.grant_permissions("items", "donors", "draws")


def _create_donator(client, auth_headers, name="Test Donator"):
    """Create a donator via the API and return its id."""
    response = client.post(
        "/api/donators/",
        json={"name": name, "email": f"{name.lower().replace(' ', '.')}@example.com"},
        headers=auth_headers,
    )
    assert response.status_code == 201
    return response.get_json()["id"]


def _create_block(client, auth_headers, name="Test Block", start_day=1, end_day=24):
    """Create a block via the API and return its id."""
    response = client.post(
        "/api/blocks",
        json={"name": name, "start_day": start_day, "end_day": end_day},
        headers=auth_headers,
    )
    assert response.status_code == 201
    return response.get_json()["id"]


def _create_item(client, auth_headers, **overrides):
    """POST /api/items with sane defaults, returning the raw response."""
    payload = {
        "name": "Test Item",
        "quantity": 1,
        "unit_price": 10.0,
        "raffle_start_day": 1,
        "raffle_end_day": 24,
    }
    payload.update(overrides)
    return client.post("/api/items", json=payload, headers=auth_headers)


def _mark_draw_done(client, test_organization, year=2024):
    """Insert a DrawResult row for `year` directly, so item/block mutations lock (AT-146)."""
    from flask import g

    from app.core.shared.db.org_engine import get_org_session
    from app.features.tombola.draw.domain.draw_model import DrawResult

    with client.application.app_context(), client.application.test_request_context("/"):
        g.org_session = get_org_session(test_organization["id"])
        g.org_session.add(DrawResult(year=year))
        g.org_session.commit()


class TestItemService:
    """Test ItemService methods via the /api/items endpoints."""

    def test_create_item_success(self, client, auth_headers):
        """Test successful item creation."""
        donator_id = _create_donator(client, auth_headers)

        response = _create_item(
            client,
            auth_headers,
            name="Test Item",
            quantity=5,
            donator_id=donator_id,
            unit_price=100.0,
            raffle_start_day=1,
            raffle_end_day=24,
            year=2024,
            notes="Test notes",
        )

        assert response.status_code == 201
        data = response.get_json()
        assert data["id"] is not None
        assert data["name"] == "Test Item"
        assert data["quantity"] == 5
        assert data["donator_id"] == donator_id
        assert data["unit_price"] == 100.0
        assert data["raffle_start_day"] == 1
        assert data["raffle_end_day"] == 24
        assert data["year"] == 2024
        assert data["notes"] == "Test notes"

    def test_create_item_with_defaults(self, client, auth_headers):
        """Test item creation falls back to the current calendar year and no notes.

        Note: raffle_start_day/raffle_end_day are required by the
        item_create schema (validate=True on POST /api/items) even though
        ItemService itself defaults them to 1/24 — the schema has no
        mechanism to inject that default into an omitted field. So this
        still sends 1/24 explicitly; what's actually exercised here is the
        current-calendar-year fallback and the notes default, both of which
        ItemService applies only when the client omits them.
        """
        donator_id = _create_donator(client, auth_headers)

        response = _create_item(
            client,
            auth_headers,
            quantity=1,
            donator_id=donator_id,
            unit_price=50.0,
        )

        assert response.status_code == 201
        data = response.get_json()
        assert data["raffle_start_day"] == 1
        assert data["raffle_end_day"] == 24
        assert data["year"] == datetime.now(UTC).year
        assert data["notes"] is None

    def test_create_item_with_blocks(self, client, auth_headers):
        """Test item creation with block assignments."""
        donator_id = _create_donator(client, auth_headers)
        block_id = _create_block(client, auth_headers)

        response = _create_item(
            client,
            auth_headers,
            name="Test Item",
            quantity=10,
            donator_id=donator_id,
            unit_price=25.0,
            block_assignments=[{"block_id": block_id, "quantity": 5}],
        )

        assert response.status_code == 201
        data = response.get_json()
        assert data["id"] is not None
        assert len(data["block_assignments"]) == 1
        assert data["block_assignments"][0]["block_id"] == block_id
        assert data["block_assignments"][0]["quantity"] == 5
        assert data["assigned_quantity"] == 5
        assert data["available_quantity"] == 5

    def test_create_item_invalid_quantity(self, client, auth_headers):
        """Test item creation with invalid quantity is rejected.

        quantity=0 violates the item_create schema's own min=1 constraint,
        so this is caught by RESTX validation before ItemService ever runs
        (a different response shape than the service's error_code-carrying
        ValidationError).
        """
        donator_id = _create_donator(client, auth_headers)

        response = _create_item(
            client, auth_headers, quantity=0, donator_id=donator_id, unit_price=10.0
        )

        assert response.status_code == 400
        assert "quantity" in response.get_json()["errors"]

    def test_create_item_invalid_raffle_period(self, client, auth_headers):
        """Test item creation with invalid raffle period raises a validation error."""
        donator_id = _create_donator(client, auth_headers)

        response = _create_item(
            client,
            auth_headers,
            quantity=1,
            donator_id=donator_id,
            unit_price=10.0,
            raffle_start_day=20,
            raffle_end_day=10,
        )

        assert response.status_code == 400
        assert (
            "Start day must be before or equal to end day"
            in response.get_json()["error"]
        )

    def test_create_item_block_quantity_exceeds_item_quantity(
        self, client, auth_headers
    ):
        """Test that block assignment cannot exceed item quantity."""
        donator_id = _create_donator(client, auth_headers)
        block_id = _create_block(client, auth_headers)

        response = _create_item(
            client,
            auth_headers,
            quantity=5,
            donator_id=donator_id,
            unit_price=10.0,
            block_assignments=[{"block_id": block_id, "quantity": 10}],
        )

        assert response.status_code == 400
        assert "exceeds the item quantity" in response.get_json()["error"]

    def test_get_item_by_id(self, client, auth_headers):
        """Test getting item by ID."""
        donator_id = _create_donator(client, auth_headers)
        create_resp = _create_item(
            client, auth_headers, quantity=1, donator_id=donator_id, unit_price=10.0
        )
        item_id = create_resp.get_json()["id"]

        response = client.get(f"/api/items/{item_id}", headers=auth_headers)
        assert response.status_code == 200
        data = response.get_json()
        assert data["id"] == item_id
        assert data["name"] == "Test Item"

    def test_get_all_items_filtered_by_year(self, client, auth_headers):
        """Test getting items filtered by year."""
        donator_id = _create_donator(client, auth_headers)

        _create_item(
            client,
            auth_headers,
            name="Item 2024",
            quantity=1,
            donator_id=donator_id,
            unit_price=10.0,
            year=2024,
        )
        _create_item(
            client,
            auth_headers,
            name="Item 2025",
            quantity=1,
            donator_id=donator_id,
            unit_price=10.0,
            year=2025,
        )

        response_2024 = client.get("/api/items?year=2024", headers=auth_headers)
        assert response_2024.status_code == 200
        data_2024 = response_2024.get_json()
        assert data_2024["total"] == 1
        assert data_2024["items"][0]["name"] == "Item 2024"

        response_2025 = client.get("/api/items?year=2025", headers=auth_headers)
        assert response_2025.status_code == 200
        data_2025 = response_2025.get_json()
        assert data_2025["total"] == 1
        assert data_2025["items"][0]["name"] == "Item 2025"

    def test_update_item(self, client, auth_headers):
        """Test updating an item."""
        donator_id = _create_donator(client, auth_headers)
        create_resp = _create_item(
            client,
            auth_headers,
            name="Original Name",
            quantity=5,
            donator_id=donator_id,
            unit_price=100.0,
        )
        item_id = create_resp.get_json()["id"]

        response = client.put(
            f"/api/items/{item_id}",
            json={"name": "Updated Name", "quantity": 10, "unit_price": 150.0},
            headers=auth_headers,
        )

        assert response.status_code == 200
        data = response.get_json()
        assert data["name"] == "Updated Name"
        assert data["quantity"] == 10
        assert data["unit_price"] == 150.0

    def test_update_item_quantity_with_existing_assignments(
        self, client, auth_headers
    ):
        """Test that quantity cannot be reduced below assigned quantity."""
        donator_id = _create_donator(client, auth_headers)
        block_id = _create_block(client, auth_headers)

        create_resp = _create_item(
            client,
            auth_headers,
            quantity=10,
            donator_id=donator_id,
            unit_price=10.0,
            block_assignments=[{"block_id": block_id, "quantity": 5}],
        )
        item_id = create_resp.get_json()["id"]

        response = client.put(
            f"/api/items/{item_id}", json={"quantity": 3}, headers=auth_headers
        )

        assert response.status_code == 400
        assert (
            "is less than the already assigned quantity"
            in response.get_json()["error"]
        )

    def test_update_item_quantity_together_with_new_block_assignments(
        self, client, auth_headers
    ):
        """Lowering the quantity is allowed when the same request shrinks the assignments to fit (AT-223)."""
        donator_id = _create_donator(client, auth_headers)
        block_id = _create_block(client, auth_headers)
        create_resp = _create_item(
            client,
            auth_headers,
            quantity=10,
            donator_id=donator_id,
            unit_price=10.0,
            block_assignments=[{"block_id": block_id, "quantity": 10}],
        )
        item_id = create_resp.get_json()["id"]

        response = client.put(
            f"/api/items/{item_id}",
            json={"quantity": 2, "block_assignments": [{"block_id": block_id, "quantity": 2}]},
            headers=auth_headers,
        )

        assert response.status_code == 200
        data = response.get_json()
        assert data["quantity"] == 2
        assert data["assigned_quantity"] == 2

    def test_update_period_together_with_replaced_assignments(self, client, auth_headers):
        """Only the new assignments must fit a new raffle period, not the replaced ones (#61)."""
        donator_id = _create_donator(client, auth_headers)
        wide = _create_block(client, auth_headers, name="Wide")
        narrow = _create_block(client, auth_headers, name="Narrow", start_day=5, end_day=7)
        item_id = _create_item(
            client,
            auth_headers,
            quantity=3,
            donator_id=donator_id,
            block_assignments=[{"block_id": wide, "quantity": 3}],
        ).get_json()["id"]

        for assignments in ([{"block_id": narrow, "quantity": 2}], []):
            response = client.put(
                f"/api/items/{item_id}",
                json={
                    "raffle_start_day": 5,
                    "raffle_end_day": 10,
                    "block_assignments": assignments,
                },
                headers=auth_headers,
            )
            assert response.status_code == 200
            data = response.get_json()
            assert [a["block_id"] for a in data["block_assignments"]] == [
                a["block_id"] for a in assignments
            ]
            assert data["raffle_start_day"] == 5

    @pytest.mark.parametrize("resend_assignments", [True, False])
    def test_update_period_that_excludes_an_assigned_block_is_rejected(
        self, client, auth_headers, resend_assignments
    ):
        """A block that stays assigned must still fit the new period, sent again or not."""
        donator_id = _create_donator(client, auth_headers)
        assignments = [{"block_id": _create_block(client, auth_headers), "quantity": 1}]
        item_id = _create_item(
            client, auth_headers, donator_id=donator_id, block_assignments=assignments
        ).get_json()["id"]

        payload = {"raffle_start_day": 5, "raffle_end_day": 10}
        if resend_assignments:
            payload["block_assignments"] = assignments
        response = client.put(f"/api/items/{item_id}", json=payload, headers=auth_headers)

        assert response.status_code == 400
        assert response.get_json()["error_code"] == "block_assignment.period_incompatible"

    def test_update_item_quantity_together_with_too_large_assignments_is_rejected(
        self, client, auth_headers
    ):
        """New assignments must still fit into the new quantity."""
        donator_id = _create_donator(client, auth_headers)
        block_id = _create_block(client, auth_headers)
        create_resp = _create_item(
            client, auth_headers, quantity=10, donator_id=donator_id, unit_price=10.0
        )
        item_id = create_resp.get_json()["id"]

        response = client.put(
            f"/api/items/{item_id}",
            json={"quantity": 2, "block_assignments": [{"block_id": block_id, "quantity": 5}]},
            headers=auth_headers,
        )

        assert response.status_code == 400
        assert response.get_json()["error_code"] == "block_assignment.quantity_exceeds_item"

    def test_delete_item(self, client, auth_headers):
        """Test deleting an item."""
        donator_id = _create_donator(client, auth_headers)
        create_resp = _create_item(
            client, auth_headers, quantity=1, donator_id=donator_id, unit_price=10.0
        )
        item_id = create_resp.get_json()["id"]

        response = client.delete(f"/api/items/{item_id}", headers=auth_headers)
        assert response.status_code == 204

        get_response = client.get(f"/api/items/{item_id}", headers=auth_headers)
        assert get_response.status_code == 404

    def test_create_item_locked_after_draw(self, client, auth_headers, test_organization):
        """Test that creating an item for a year with an existing draw is rejected (AT-146)."""
        donator_id = _create_donator(client, auth_headers)
        _mark_draw_done(client, test_organization, year=2024)

        response = _create_item(client, auth_headers, donator_id=donator_id, year=2024)

        assert response.status_code == 400
        assert response.get_json()["error_code"] == "item.locked_after_draw"

    def test_update_item_locked_after_draw(self, client, auth_headers, test_organization):
        """Test that updating an item whose year already has a draw is rejected (AT-146)."""
        donator_id = _create_donator(client, auth_headers)
        create_resp = _create_item(client, auth_headers, donator_id=donator_id, year=2024)
        item_id = create_resp.get_json()["id"]

        _mark_draw_done(client, test_organization, year=2024)

        response = client.put(
            f"/api/items/{item_id}", json={"name": "Renamed"}, headers=auth_headers
        )

        assert response.status_code == 400
        assert response.get_json()["error_code"] == "item.locked_after_draw"

    def test_delete_item_locked_after_draw(self, client, auth_headers, test_organization):
        """Test that deleting an item whose year already has a draw is rejected (AT-146)."""
        donator_id = _create_donator(client, auth_headers)
        create_resp = _create_item(client, auth_headers, donator_id=donator_id, year=2024)
        item_id = create_resp.get_json()["id"]

        _mark_draw_done(client, test_organization, year=2024)

        response = client.delete(f"/api/items/{item_id}", headers=auth_headers)

        assert response.status_code == 400
        assert response.get_json()["error_code"] == "item.locked_after_draw"

    def test_add_block_assignment(self, client, auth_headers):
        """Test adding a block assignment to an item."""
        donator_id = _create_donator(client, auth_headers)
        block_id = _create_block(client, auth_headers)
        create_resp = _create_item(
            client, auth_headers, quantity=10, donator_id=donator_id, unit_price=10.0
        )
        item_id = create_resp.get_json()["id"]

        response = client.post(
            f"/api/items/{item_id}/blocks",
            json={"block_id": block_id, "quantity": 5},
            headers=auth_headers,
        )

        assert response.status_code == 201
        data = response.get_json()
        assert data["id"] is not None
        assert data["block_id"] == block_id
        assert data["quantity"] == 5

        # Refresh item
        item_response = client.get(f"/api/items/{item_id}", headers=auth_headers)
        item_data = item_response.get_json()
        assert item_data["assigned_quantity"] == 5
        assert item_data["available_quantity"] == 5

    def test_add_block_assignment_exceeds_quantity(self, client, auth_headers):
        """Test that block assignment cannot exceed available quantity."""
        donator_id = _create_donator(client, auth_headers)
        block_id = _create_block(client, auth_headers)
        create_resp = _create_item(
            client, auth_headers, quantity=5, donator_id=donator_id, unit_price=10.0
        )
        item_id = create_resp.get_json()["id"]

        response = client.post(
            f"/api/items/{item_id}/blocks",
            json={"block_id": block_id, "quantity": 10},
            headers=auth_headers,
        )

        assert response.status_code == 400
        assert "Assignment would exceed the item quantity" in response.get_json()["error"]

    def test_remove_block_assignment(self, client, auth_headers):
        """Test removing a block assignment."""
        donator_id = _create_donator(client, auth_headers)
        block_id = _create_block(client, auth_headers)
        create_resp = _create_item(
            client,
            auth_headers,
            quantity=10,
            donator_id=donator_id,
            unit_price=10.0,
            block_assignments=[{"block_id": block_id, "quantity": 5}],
        )
        item_data = create_resp.get_json()
        item_id = item_data["id"]
        assignment_id = item_data["block_assignments"][0]["id"]

        response = client.delete(
            f"/api/items/blocks/{assignment_id}", headers=auth_headers
        )
        assert response.status_code == 204

        # Refresh item
        item_response = client.get(f"/api/items/{item_id}", headers=auth_headers)
        item_data = item_response.get_json()
        assert item_data["assigned_quantity"] == 0
        assert item_data["available_quantity"] == 10

    def _item_with_assignment(self, client, auth_headers, year=2024):
        """Create a 2024 item with one 5-unit block assignment; return (item_id, block_id, assignment_id)."""
        donator_id = _create_donator(client, auth_headers)
        block_id = _create_block(client, auth_headers)
        item_data = _create_item(
            client,
            auth_headers,
            quantity=10,
            donator_id=donator_id,
            year=year,
            block_assignments=[{"block_id": block_id, "quantity": 5}],
        ).get_json()
        return item_data["id"], block_id, item_data["block_assignments"][0]["id"]

    def test_add_block_assignment_locked_after_draw(self, client, auth_headers, mark_year_drawn):
        """Adding a block assignment to an item of a drawn year is rejected (#965)."""
        item_id, block_id, _ = self._item_with_assignment(client, auth_headers)
        mark_year_drawn(2024)

        response = client.post(
            f"/api/items/{item_id}/blocks",
            json={"block_id": block_id, "quantity": 1},
            headers=auth_headers,
        )

        assert response.status_code == 400
        assert response.get_json()["error_code"] == "block_assignment.locked_after_draw"
        item_data = client.get(f"/api/items/{item_id}", headers=auth_headers).get_json()
        assert item_data["assigned_quantity"] == 5

    def test_remove_block_assignment_locked_after_draw(
        self, client, auth_headers, mark_year_drawn
    ):
        """Removing a block assignment of an item of a drawn year is rejected (#965)."""
        item_id, _, assignment_id = self._item_with_assignment(client, auth_headers)
        mark_year_drawn(2024)

        response = client.delete(f"/api/items/blocks/{assignment_id}", headers=auth_headers)

        assert response.status_code == 400
        assert response.get_json()["error_code"] == "block_assignment.locked_after_draw"
        item_data = client.get(f"/api/items/{item_id}", headers=auth_headers).get_json()
        assert item_data["assigned_quantity"] == 5

    def test_block_assignment_other_year_drawn(self, client, auth_headers, mark_year_drawn):
        """The lock follows the item's year: a draw in 2023 leaves 2024 assignments editable (#965)."""
        item_id, block_id, assignment_id = self._item_with_assignment(client, auth_headers)
        mark_year_drawn(2023)

        add = client.post(
            f"/api/items/{item_id}/blocks",
            json={"block_id": block_id, "quantity": 1},
            headers=auth_headers,
        )
        remove = client.delete(f"/api/items/blocks/{assignment_id}", headers=auth_headers)

        assert add.status_code == 201
        assert remove.status_code == 204

    def test_update_item_block_assignments_locked_after_draw(
        self, client, auth_headers, mark_year_drawn
    ):
        """Rewriting assignments through the item update is covered by the item lock (AT-146)."""
        item_id, _, _ = self._item_with_assignment(client, auth_headers)
        mark_year_drawn(2024)

        response = client.put(
            f"/api/items/{item_id}", json={"block_assignments": []}, headers=auth_headers
        )

        assert response.status_code == 400
        assert response.get_json()["error_code"] == "item.locked_after_draw"

    def test_get_items_by_donator(self, client, auth_headers):
        """Test getting items by donator."""
        donator1_id = _create_donator(client, auth_headers, name="Donator 1")
        donator2_id = _create_donator(client, auth_headers, name="Donator 2")

        _create_item(
            client,
            auth_headers,
            name="Item 1",
            quantity=1,
            donator_id=donator1_id,
            unit_price=10.0,
            year=2024,
        )
        _create_item(
            client,
            auth_headers,
            name="Item 2",
            quantity=1,
            donator_id=donator1_id,
            unit_price=20.0,
            year=2024,
        )
        _create_item(
            client,
            auth_headers,
            name="Item 3",
            quantity=1,
            donator_id=donator2_id,
            unit_price=30.0,
            year=2024,
        )

        response1 = client.get(
            f"/api/items/donator/{donator1_id}?year=2024", headers=auth_headers
        )
        assert response1.status_code == 200
        assert response1.get_json()["total"] == 2

        response2 = client.get(
            f"/api/items/donator/{donator2_id}?year=2024", headers=auth_headers
        )
        assert response2.status_code == 200
        assert response2.get_json()["total"] == 1

    def test_create_item_incompatible_block(self, client, auth_headers):
        """Test that creating an item with block assignment fails if raffle range is incompatible."""
        donator_id = _create_donator(client, auth_headers)
        block_id = _create_block(
            client, auth_headers, name="Block 10-15", start_day=10, end_day=15
        )

        # Item range 12-24 does not cover block range 10-15 (starts too late)
        response = _create_item(
            client,
            auth_headers,
            name="Incompatible Item 1",
            quantity=5,
            donator_id=donator_id,
            unit_price=10.0,
            raffle_start_day=12,
            raffle_end_day=24,
            block_assignments=[{"block_id": block_id, "quantity": 2}],
        )
        assert response.status_code == 400
        assert "does not cover the period of the block" in response.get_json()["error"]

        # Item range 1-14 does not cover block range 10-15 (ends too early)
        response = _create_item(
            client,
            auth_headers,
            name="Incompatible Item 2",
            quantity=5,
            donator_id=donator_id,
            unit_price=10.0,
            raffle_start_day=1,
            raffle_end_day=14,
            block_assignments=[{"block_id": block_id, "quantity": 2}],
        )
        assert response.status_code == 400
        assert "does not cover the period of the block" in response.get_json()["error"]

    def test_update_item_incompatible_block(self, client, auth_headers):
        """Test that updating an item's raffle range fails if it becomes incompatible with its blocks."""
        donator_id = _create_donator(client, auth_headers)
        block_id = _create_block(
            client, auth_headers, name="Block 10-15", start_day=10, end_day=15
        )

        create_resp = _create_item(
            client,
            auth_headers,
            name="Compatible Item",
            quantity=5,
            donator_id=donator_id,
            unit_price=10.0,
            raffle_start_day=10,
            raffle_end_day=20,
            block_assignments=[{"block_id": block_id, "quantity": 2}],
        )
        item_id = create_resp.get_json()["id"]

        # Update to start_day=12 (incompatible, starts after block.start_day=10)
        response = client.put(
            f"/api/items/{item_id}",
            json={"raffle_start_day": 12},
            headers=auth_headers,
        )
        assert response.status_code == 400
        assert "does not cover the period of the block" in response.get_json()["error"]

    def test_add_block_assignment_incompatible(self, client, auth_headers):
        """Test that adding block assignment fails if item is incompatible."""
        donator_id = _create_donator(client, auth_headers)
        block_id = _create_block(
            client, auth_headers, name="Block 10-15", start_day=10, end_day=15
        )

        # Item has range 12-24
        create_resp = _create_item(
            client,
            auth_headers,
            name="Item 12-24",
            quantity=5,
            donator_id=donator_id,
            unit_price=10.0,
            raffle_start_day=12,
            raffle_end_day=24,
        )
        item_id = create_resp.get_json()["id"]

        # Assigning to block 10-15 should fail
        response = client.post(
            f"/api/items/{item_id}/blocks",
            json={"block_id": block_id, "quantity": 2},
            headers=auth_headers,
        )
        assert response.status_code == 400
        assert "does not cover the period of the block" in response.get_json()["error"]
