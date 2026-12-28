"""Tests for the draw-assignment routes.

The original two tests cover only the PATCH permission check added in
AT-165; the rest (added for HAP-24) cover the accept/reject-change routes'
business logic and permission boundary.
"""

from datetime import date

from flask_jwt_extended import create_access_token

from app import db
from app.core.shared.db.org_engine import get_org_session
from app.features.membership.auth.domain.user_model import User
from app.features.membership.auth.domain.user_permission_model import UserPermission
from app.features.membership.customer.domain.models import Customer, WinningNumber
from app.features.membership.donator.domain.models import Donator
from app.features.tombola.draw.domain.draw_assignment_model import DrawAssignment
from app.features.tombola.draw.domain.draw_model import DrawResult
from app.features.tombola.item.domain.item_model import Item


def _make_user_and_token(app, organization_id, username, role="user"):
    with app.app_context():
        user = User(
            username=username,
            email=f"{username}@example.com",
            organization_id=organization_id,
            role=role,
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
        return user.id, token


def test_patch_assignment_without_draws_permission_is_forbidden(
    client, app, test_organization
):
    """Test that a non-admin User with no 'draws' grant gets 403."""
    _, token = _make_user_and_token(
        app, test_organization["id"], "ungranted_assignment_user"
    )

    response = client.patch(
        "/api/draw-assignments/99999",
        headers={"Authorization": f"Bearer {token}"},
        json={"notes": "irrelevant"},
    )

    assert response.status_code == 403
    assert response.get_json()["error_code"] == "auth.feature_permission_required"


def test_patch_assignment_with_draws_permission_passes_authorization(
    client, app, test_organization
):
    """Test that a non-admin User with the 'draws' grant is authorized through.

    Uses a nonexistent assignment id — the point of this test is that
    authorization succeeds (no 403), not the endpoint's full business
    logic, so a 404 "not found" response (rather than 403) proves the
    permission check let the request through to the handler.
    """
    user_id, token = _make_user_and_token(
        app, test_organization["id"], "granted_assignment_user"
    )
    with app.app_context():
        db.session.add(UserPermission(user_id=user_id, feature="draws:write"))
        db.session.commit()

    response = client.patch(
        "/api/draw-assignments/99999",
        headers={"Authorization": f"Bearer {token}"},
        json={"notes": "irrelevant"},
    )

    assert response.status_code == 404


def _seed_assignment_with_pending(org_id, pending=None):
    session = get_org_session(org_id)
    donator = Donator(name="Bäckerei Müller")
    session.add(donator)
    session.flush()
    item = Item(name="Adventskranz", quantity=1, donator_id=donator.id, year=2026, unit_price=25)
    session.add(item)
    draw_result = DrawResult(year=2026)
    session.add(draw_result)
    session.flush()
    assignment = DrawAssignment(
        draw_result_id=draw_result.id,
        item_id=item.id,
        draw_date=date(2026, 12, 3),
        winning_number=7,
        status="verteilt",
        pending_change_request=pending,
    )
    session.add(assignment)
    session.commit()
    assignment_id = assignment.id
    session.close()
    return assignment_id


def _seed_assignment_with_customer(org_id, street="Old St", city="Old City", postal_code="00000"):
    session = get_org_session(org_id)
    donator = Donator(name="Bäckerei Müller")
    session.add(donator)
    session.flush()
    item = Item(name="Adventskranz", quantity=1, donator_id=donator.id, year=2026, unit_price=25)
    session.add(item)
    draw_result = DrawResult(year=2026)
    session.add(draw_result)
    session.flush()
    customer = Customer(
        first_name="Erika", last_name="Muster", street=street, city=city, postal_code=postal_code
    )
    session.add(customer)
    session.flush()
    wn = WinningNumber(customer_id=customer.id, number=7, year=2026)
    session.add(wn)
    session.flush()
    assignment = DrawAssignment(
        draw_result_id=draw_result.id,
        item_id=item.id,
        draw_date=date(2026, 12, 3),
        winning_number=7,
        status="offen",
    )
    session.add(assignment)
    session.commit()
    assignment_id = assignment.id
    customer_id = customer.id
    session.close()
    return assignment_id, customer_id


class TestAddressSnapshotDisplay:
    """Test cases for the frozen address_snapshot taking priority in customer_address."""

    def test_customer_address_reflects_the_frozen_snapshot_not_a_later_live_change(
        self, client, app, test_organization
    ):
        """Once frozen, a later live address change on Customer doesn't leak through."""
        headers = _granted_headers(app, test_organization, "snapshot_user")
        assignment_id, customer_id = _seed_assignment_with_customer(test_organization["id"])

        freeze_response = client.patch(
            f"/api/draw-assignments/{assignment_id}",
            headers=headers,
            json={"status": "verteilt"},
        )
        assert freeze_response.get_json()["address_snapshot"] == {
            "street": "Old St",
            "city": "Old City",
            "postal_code": "00000",
        }

        session = get_org_session(test_organization["id"])
        customer = session.get(Customer, customer_id)
        customer.street = "New St"
        session.commit()
        session.close()

        response = client.patch(
            f"/api/draw-assignments/{assignment_id}",
            headers=headers,
            json={"notes": "checking address display"},
        )

        assert response.get_json()["customer_address"] == "Old St, 00000 Old City"


def _granted_headers(app, test_organization, username):
    user_id, token = _make_user_and_token(app, test_organization["id"], username)
    with app.app_context():
        db.session.add(UserPermission(user_id=user_id, feature="draws:write"))
        db.session.commit()
    return {"Authorization": f"Bearer {token}"}


class TestAcceptChangeRoute:
    """Test cases for POST /api/draw-assignments/<id>/accept-change."""

    def test_accepts_and_applies_the_pending_change(self, client, app, test_organization):
        """A granted user can accept a pending change; it's applied and cleared."""
        headers = _granted_headers(app, test_organization, "accept_user")
        assignment_id = _seed_assignment_with_pending(
            test_organization["id"], pending={"delivery_method": "Abholung"}
        )

        response = client.post(
            f"/api/draw-assignments/{assignment_id}/accept-change", headers=headers
        )

        assert response.status_code == 200
        data = response.get_json()
        assert data["delivery_method"] == "Abholung"
        assert data["pending_change_request"] is None

    def test_returns_400_when_no_pending_change(self, client, app, test_organization):
        """Accepting an assignment with no pending change returns 400."""
        headers = _granted_headers(app, test_organization, "accept_user2")
        assignment_id = _seed_assignment_with_pending(test_organization["id"], pending=None)

        response = client.post(
            f"/api/draw-assignments/{assignment_id}/accept-change", headers=headers
        )

        assert response.status_code == 400
        assert response.get_json()["error_code"] == "draw_assignment.no_pending_change"

    def test_without_permission_is_forbidden(self, app, client, test_organization):
        """A user without the 'draws' grant gets 403."""
        _, token = _make_user_and_token(app, test_organization["id"], "no_grant_accept")

        response = client.post(
            "/api/draw-assignments/99999/accept-change",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 403


class TestRejectChangeRoute:
    """Test cases for POST /api/draw-assignments/<id>/reject-change."""

    def test_rejects_and_clears_the_pending_change(self, client, app, test_organization):
        """A granted user can reject a pending change; it's cleared without applying."""
        headers = _granted_headers(app, test_organization, "reject_user")
        assignment_id = _seed_assignment_with_pending(
            test_organization["id"], pending={"delivery_method": "Abholung"}
        )

        response = client.post(
            f"/api/draw-assignments/{assignment_id}/reject-change", headers=headers
        )

        assert response.status_code == 200
        data = response.get_json()
        assert data["delivery_method"] == "Versand"
        assert data["pending_change_request"] is None

    def test_returns_400_when_no_pending_change(self, client, app, test_organization):
        """Rejecting an assignment with no pending change returns 400."""
        headers = _granted_headers(app, test_organization, "reject_user2")
        assignment_id = _seed_assignment_with_pending(test_organization["id"], pending=None)

        response = client.post(
            f"/api/draw-assignments/{assignment_id}/reject-change", headers=headers
        )

        assert response.status_code == 400
        assert response.get_json()["error_code"] == "draw_assignment.no_pending_change"

    def test_without_permission_is_forbidden(self, app, client, test_organization):
        """A user without the 'draws' grant gets 403."""
        _, token = _make_user_and_token(app, test_organization["id"], "no_grant_reject")

        response = client.post(
            "/api/draw-assignments/99999/reject-change",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 403
