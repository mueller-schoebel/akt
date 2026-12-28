"""
Tests for block service business logic, exercised through the real API.

Tests cover:
- Block creation
- Block updates
- Block deletion
- Retrieve blocks
- Error handling and edge cases

These exercise BlockService only through the real API (client + auth_headers),
never by calling the service class directly. BlockService resolves its
session via get_current_org_session(), which requires a real request context
carrying the JWT's organization_id claim (set up by the before_request hook
in app/core/shared/db/org_context.py) — a bare app.app_context() has no such
request, so direct service calls would raise
PermissionError("auth.organization_required") outside of a request.
"""

from datetime import UTC, date, datetime

import pytest
from flask import g

from app.core.shared.db.org_engine import get_org_session
from app.features.membership.donator.domain.models import Donator
from app.features.tombola.draw.domain.draw_assignment_model import DrawAssignment
from app.features.tombola.draw.domain.draw_model import DrawResult
from app.features.tombola.item.domain.item_model import Item

# Grant test_user the 'items' and 'donors' permissions for every test in this module (AT-165).
#
# This file exercises BlockService entirely through the real API (see
# module docstring) using auth_headers, which now requires the 'items'
# feature permission. It also needs 'donors': `test_update_block_incompatible_items`
# posts to the real `/api/donators/` route to set up its donator fixture
# (`feature_permission_required("donors")` in
# `app/features/membership/donator/api/routes.py`) rather than writing the
# Donator row directly, so that route's own permission check applies too.
pytestmark = pytest.mark.grant_permissions("items", "donors")


def _mark_draw_done(app, test_organization, year):
    """Insert a DrawResult row for `year` directly, so block create/update lock (AT-146)."""
    with app.app_context(), app.test_request_context("/"):
        g.org_session = get_org_session(test_organization["id"])
        g.org_session.add(DrawResult(year=year))
        g.org_session.commit()


class TestBlockService:
    """Test cases for BlockService business logic, via the /api/blocks endpoints."""

    def test_create_block_success(self, client, auth_headers):
        """Test successful block creation."""
        response = client.post(
            "/api/blocks",
            json={
                "name": "Mediamarkt Block",
                "start_day": 1,
                "end_day": 24,
                "notes": "Some notes",
            },
            headers=auth_headers,
        )
        assert response.status_code == 201
        data = response.get_json()
        assert data["id"] is not None
        assert data["name"] == "Mediamarkt Block"
        assert data["notes"] == "Some notes"

    def test_create_block_empty_name(self, client, auth_headers):
        """Test creating block with empty name raises a validation error."""
        response = client.post(
            "/api/blocks",
            json={
                "name": "   ",
                "start_day": 1,
                "end_day": 24,
                "notes": "Some notes",
            },
            headers=auth_headers,
        )
        assert response.status_code == 400
        assert "Block name is required" in response.get_json()["error"]

    def test_create_block_duplicate_name(self, client, auth_headers):
        """Test creating block with duplicate name raises an already-exists error."""
        client.post(
            "/api/blocks",
            json={"name": "Duplicate Block", "start_day": 1, "end_day": 24},
            headers=auth_headers,
        )
        response = client.post(
            "/api/blocks",
            json={"name": "Duplicate Block", "start_day": 1, "end_day": 24},
            headers=auth_headers,
        )
        assert response.status_code == 409
        assert (
            "A block named 'Duplicate Block' already exists"
            in response.get_json()["error"]
        )

    def test_create_block_locked_after_draw(self, app, client, auth_headers, test_organization):
        """Test that creating a block is rejected once the current year has a draw (AT-146)."""
        _mark_draw_done(app, test_organization, year=datetime.now(UTC).year)

        response = client.post(
            "/api/blocks",
            json={"name": "Locked Block", "start_day": 1, "end_day": 24},
            headers=auth_headers,
        )
        assert response.status_code == 400
        assert response.get_json()["error_code"] == "block.locked_after_draw"

    def test_get_block_by_id_success(self, client, auth_headers):
        """Test retrieving block by ID."""
        create_resp = client.post(
            "/api/blocks",
            json={"name": "Get Block", "start_day": 1, "end_day": 24},
            headers=auth_headers,
        )
        block_id = create_resp.get_json()["id"]

        response = client.get(f"/api/blocks/{block_id}", headers=auth_headers)
        assert response.status_code == 200
        data = response.get_json()
        assert data["id"] == block_id
        assert data["name"] == "Get Block"

    def test_get_block_by_id_not_found(self, client, auth_headers):
        """Test retrieving non-existent block by ID returns 404."""
        response = client.get("/api/blocks/99999", headers=auth_headers)
        assert response.status_code == 404

    def test_get_all_blocks(self, client, auth_headers):
        """Test retrieving all blocks sorted by name."""
        for block_name in ("C Block", "A Block", "B Block"):
            client.post(
                "/api/blocks",
                json={"name": block_name, "start_day": 1, "end_day": 24},
                headers=auth_headers,
            )

        response = client.get("/api/blocks", headers=auth_headers)
        assert response.status_code == 200
        data = response.get_json()
        names = [b["name"] for b in data["blocks"]]
        assert "A Block" in names
        assert "B Block" in names
        assert "C Block" in names
        # Ensure sorting
        filtered_names = [
            n for n in names if n in ["A Block", "B Block", "C Block"]
        ]
        assert filtered_names == ["A Block", "B Block", "C Block"]

    def test_update_block_success(self, client, auth_headers):
        """Test successful block update."""
        create_resp = client.post(
            "/api/blocks",
            json={
                "name": "Old Name",
                "start_day": 1,
                "end_day": 24,
                "notes": "Old Notes",
            },
            headers=auth_headers,
        )
        block_id = create_resp.get_json()["id"]

        response = client.put(
            f"/api/blocks/{block_id}",
            json={"name": "New Name", "notes": "New Notes"},
            headers=auth_headers,
        )
        assert response.status_code == 200
        data = response.get_json()
        assert data["name"] == "New Name"
        assert data["notes"] == "New Notes"

    def test_update_block_not_found(self, client, auth_headers):
        """Test updating non-existent block returns a validation error."""
        response = client.put(
            "/api/blocks/99999", json={"name": "New Name"}, headers=auth_headers
        )
        assert response.status_code == 400
        assert "Block with ID 99999 not found" in response.get_json()["error"]

    def test_update_block_empty_name(self, client, auth_headers):
        """Test updating block with empty name raises a validation error."""
        create_resp = client.post(
            "/api/blocks",
            json={"name": "Some Block", "start_day": 1, "end_day": 24},
            headers=auth_headers,
        )
        block_id = create_resp.get_json()["id"]

        response = client.put(
            f"/api/blocks/{block_id}", json={"name": "   "}, headers=auth_headers
        )
        assert response.status_code == 400
        assert "Block name must not be empty" in response.get_json()["error"]

    def test_update_block_duplicate_name(self, client, auth_headers):
        """Test updating block with a name that already exists for another block."""
        client.post(
            "/api/blocks",
            json={"name": "Block One", "start_day": 1, "end_day": 24},
            headers=auth_headers,
        )
        create_resp2 = client.post(
            "/api/blocks",
            json={"name": "Block Two", "start_day": 1, "end_day": 24},
            headers=auth_headers,
        )
        block2_id = create_resp2.get_json()["id"]

        response = client.put(
            f"/api/blocks/{block2_id}",
            json={"name": "Block One"},
            headers=auth_headers,
        )
        assert response.status_code == 409
        assert (
            "Another block named 'Block One' already exists"
            in response.get_json()["error"]
        )

    def test_update_block_locked_after_draw(self, app, client, auth_headers, test_organization):
        """Test that updating a block is rejected once the current year has a draw (AT-146)."""
        create_resp = client.post(
            "/api/blocks",
            json={"name": "Not Yet Locked", "start_day": 1, "end_day": 24},
            headers=auth_headers,
        )
        block_id = create_resp.get_json()["id"]

        _mark_draw_done(app, test_organization, year=datetime.now(UTC).year)

        response = client.put(
            f"/api/blocks/{block_id}", json={"name": "Renamed"}, headers=auth_headers
        )
        assert response.status_code == 400
        assert response.get_json()["error_code"] == "block.locked_after_draw"

    def test_delete_block_locked_after_draw(self, app, client, auth_headers, test_organization):
        """Test that deleting a block is rejected once the current year has a draw (AT-146)."""
        create_resp = client.post(
            "/api/blocks",
            json={"name": "Not Yet Locked", "start_day": 1, "end_day": 24},
            headers=auth_headers,
        )
        block_id = create_resp.get_json()["id"]

        _mark_draw_done(app, test_organization, year=datetime.now(UTC).year)

        response = client.delete(f"/api/blocks/{block_id}", headers=auth_headers)
        assert response.status_code == 400
        assert response.get_json()["error_code"] == "block.locked_after_draw"

        get_response = client.get(f"/api/blocks/{block_id}", headers=auth_headers)
        assert get_response.status_code == 200

    def test_delete_block_success(self, client, auth_headers):
        """Test successful block deletion."""
        create_resp = client.post(
            "/api/blocks",
            json={"name": "To Delete", "start_day": 1, "end_day": 24},
            headers=auth_headers,
        )
        block_id = create_resp.get_json()["id"]

        response = client.delete(f"/api/blocks/{block_id}", headers=auth_headers)
        assert response.status_code == 204

        get_response = client.get(f"/api/blocks/{block_id}", headers=auth_headers)
        assert get_response.status_code == 404

    def test_delete_block_with_item_assignments_succeeds(self, client, auth_headers):
        """A block that still has item assignments can be deleted (AT-223)."""
        donator = client.post(
            "/api/donators", json={"name": "Donor", "email": "d@example.com"}, headers=auth_headers
        ).get_json()
        block_id = client.post(
            "/api/blocks",
            json={"name": "With Items", "start_day": 1, "end_day": 24},
            headers=auth_headers,
        ).get_json()["id"]
        item_resp = client.post(
            "/api/items",
            json={
                "name": "Prize",
                "quantity": 5,
                "donator_id": donator["id"],
                "unit_price": 10.0,
                "raffle_start_day": 1,
                "raffle_end_day": 24,
                "block_assignments": [{"block_id": block_id, "quantity": 5}],
            },
            headers=auth_headers,
        )
        assert item_resp.status_code == 201, item_resp.get_json()
        item_id = item_resp.get_json()["id"]

        response = client.delete(f"/api/blocks/{block_id}", headers=auth_headers)

        assert response.status_code == 204
        item = client.get(f"/api/items/{item_id}", headers=auth_headers).get_json()
        assert item["assigned_quantity"] == 0

    def test_delete_block_not_found(self, client, auth_headers):
        """Test deleting non-existent block returns 404."""
        response = client.delete("/api/blocks/99999", headers=auth_headers)
        assert response.status_code == 404

    def test_create_block_with_period(self, client, auth_headers):
        """Test creating block with custom start and end days."""
        response = client.post(
            "/api/blocks",
            json={"name": "Period Block", "start_day": 5, "end_day": 15},
            headers=auth_headers,
        )
        assert response.status_code == 201
        data = response.get_json()
        assert data["start_day"] == 5
        assert data["end_day"] == 15

    def test_create_block_invalid_period(self, client, auth_headers):
        """Test creating block with invalid raffle period raises a validation error."""
        # start > end (both individually within 1-24, so this reaches
        # BlockService's own day-range-order check, not RESTX schema validation)
        response = client.post(
            "/api/blocks",
            json={"name": "Invalid Block 1", "start_day": 10, "end_day": 5},
            headers=auth_headers,
        )
        assert response.status_code == 400
        assert (
            "Start day must not be after the end day"
            in response.get_json()["error"]
        )

        # out of bounds < 1 — caught by the block_create schema's own
        # min=1 constraint before the request ever reaches BlockService, so
        # this asserts the RESTX validation error shape, not the service's
        # error_code-carrying ValidationError.
        response = client.post(
            "/api/blocks",
            json={"name": "Invalid Block 2", "start_day": 0, "end_day": 10},
            headers=auth_headers,
        )
        assert response.status_code == 400
        assert "start_day" in response.get_json()["errors"]

        # out of bounds > 24 — same schema-level rejection, on end_day's max=24.
        response = client.post(
            "/api/blocks",
            json={"name": "Invalid Block 3", "start_day": 10, "end_day": 25},
            headers=auth_headers,
        )
        assert response.status_code == 400
        assert "end_day" in response.get_json()["errors"]

    def test_update_block_invalid_period(self, client, auth_headers):
        """Test updating block with invalid raffle period raises a validation error."""
        create_resp = client.post(
            "/api/blocks",
            json={"name": "Update Period Block", "start_day": 1, "end_day": 24},
            headers=auth_headers,
        )
        block_id = create_resp.get_json()["id"]

        response = client.put(
            f"/api/blocks/{block_id}",
            json={"start_day": 10, "end_day": 5},
            headers=auth_headers,
        )
        assert response.status_code == 400
        assert (
            "Start day must not be after the end day"
            in response.get_json()["error"]
        )

    def test_delete_block_with_draw_assignments_succeeds(
        self, app, client, auth_headers, test_organization
    ):
        """Deleting a block that still has draw assignments must succeed, unlinking them.

        Item/DrawResult/DrawAssignment have no dedicated creation endpoint
        exercised here (running a real draw is out of scope for this test),
        so they're written directly through the same org-scoped session the
        API requests below resolve — mirroring the org-session setup
        pattern used by api/test_item_routes.py's `setup_data` fixture. Every
        write stays inside one `test_request_context` block so it lands in
        the same organization schema `auth_headers`/`client` requests read
        from.
        """
        create_resp = client.post(
            "/api/blocks",
            json={"name": "Already Drawn Block", "start_day": 1, "end_day": 24},
            headers=auth_headers,
        )
        block_id = create_resp.get_json()["id"]

        with app.app_context(), app.test_request_context("/"):
            g.org_session = get_org_session(test_organization["id"])
            session = g.org_session

            donator = Donator(name="Donator 1")
            session.add(donator)
            session.flush()

            item = Item(
                name="Drawn Item",
                quantity=10,
                unit_price=10.0,
                raffle_start_day=1,
                raffle_end_day=24,
                year=2025,
                donator_id=donator.id,
            )
            session.add(item)
            session.flush()

            draw_result = DrawResult(year=2025, total_items=1, total_assigned=1)
            session.add(draw_result)
            session.flush()

            assignment = DrawAssignment(
                draw_result_id=draw_result.id,
                item_id=item.id,
                draw_date=date(2025, 12, 1),
                winning_number=1,
                block_id=block_id,
                quantity=1,
            )
            session.add(assignment)
            session.commit()
            assignment_id = assignment.id

        response = client.delete(f"/api/blocks/{block_id}", headers=auth_headers)
        assert response.status_code == 204

        get_response = client.get(f"/api/blocks/{block_id}", headers=auth_headers)
        assert get_response.status_code == 404

        with app.app_context(), app.test_request_context("/"):
            g.org_session = get_org_session(test_organization["id"])
            refreshed = g.org_session.get(DrawAssignment, assignment_id)
            assert refreshed.block_id is None

    def test_update_block_incompatible_items(self, client, auth_headers):
        """Test updating block to a period incompatible with currently assigned items."""
        donator_resp = client.post(
            "/api/donators/", json={"name": "Donator 1"}, headers=auth_headers
        )
        donator_id = donator_resp.get_json()["id"]

        # Item with period 10-20
        item_resp = client.post(
            "/api/items",
            json={
                "name": "Compatible Item",
                "quantity": 10,
                "donator_id": donator_id,
                "unit_price": 10.0,
                "raffle_start_day": 10,
                "raffle_end_day": 20,
                "year": 2025,
            },
            headers=auth_headers,
        )
        item_id = item_resp.get_json()["id"]

        # Block with period 10-15
        block_resp = client.post(
            "/api/blocks",
            json={
                "name": "Incompatible Block Check",
                "start_day": 10,
                "end_day": 15,
            },
            headers=auth_headers,
        )
        block_id = block_resp.get_json()["id"]

        # Assign item to block
        assign_resp = client.post(
            f"/api/items/{item_id}/blocks",
            json={"block_id": block_id, "quantity": 5},
            headers=auth_headers,
        )
        assert assign_resp.status_code == 201

        # Try to update block to start_day=8 (less than item's start_day=10)
        response = client.put(
            f"/api/blocks/{block_id}",
            json={"start_day": 8, "end_day": 15},
            headers=auth_headers,
        )
        assert response.status_code == 400
        assert "is not compatible with the new block period" in response.get_json()["error"]

        # Try to update block to end_day=22 (greater than item's end_day=20)
        response = client.put(
            f"/api/blocks/{block_id}",
            json={"start_day": 10, "end_day": 22},
            headers=auth_headers,
        )
        assert response.status_code == 400
        assert "is not compatible with the new block period" in response.get_json()["error"]

        # Update to 11-14 should succeed
        response = client.put(
            f"/api/blocks/{block_id}",
            json={"start_day": 11, "end_day": 14},
            headers=auth_headers,
        )
        assert response.status_code == 200
        data = response.get_json()
        assert data["start_day"] == 11
        assert data["end_day"] == 14
