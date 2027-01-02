"""
Tests for Draw routes (API endpoints).

These tests verify the draw API endpoints with proper authentication,
authorization, and error handling. Tests use the mock algorithm.
"""

import pytest

from app import db
from app.core.shared.db.org_engine import get_org_session
from app.features.membership.customer.domain.models import Customer, WinningNumber
from app.features.membership.donator.domain.models import Donator
from app.features.tombola.item.domain.item_model import Item
from app.features.tombola.year.domain.year_metadata_model import YearMetadata

# Grant test_user the 'draws' permission for every test in this module (AT-165).
#
# Covers both `auth_headers` and this file's `user_headers` alias, since
# both resolve to the same test_user identity.
pytestmark = pytest.mark.grant_permissions("draws")

# `app`/`client` intentionally come from the top-level conftest.py (not
# redefined here): that `app` fixture is session-scoped and its `client`
# is the one every other feature's route tests already share. Likewise
# `admin_headers`/`user_headers` below are thin aliases over conftest.py's
# `admin_auth_headers`/`auth_headers` — both carry a real `organization_id`
# JWT claim tied to `test_organization`'s provisioned schema (see
# app/core/shared/db/org_context.py), which this file's previous ad hoc
# organization/user/token fixtures did not: those tokens had no
# `organization_id` claim at all, and `draw_test_organization` was never
# schema-provisioned via `apply_org_migrations`. That went unnoticed while
# DrawQueries read Item/Block via db.session directly; now that it resolves
# them through get_current_org_session() (see
# app/features/tombola/draw/domain/draw_queries.py), a request with no
# organization context fails outright with PermissionError.


@pytest.fixture
def admin_headers(admin_auth_headers):
    """Alias conftest.py's admin_auth_headers under this file's existing name."""
    return admin_auth_headers


@pytest.fixture
def user_headers(auth_headers):
    """Alias conftest.py's auth_headers under this file's existing name."""
    return auth_headers


@pytest.fixture
def year_context():
    """The test year, 2025.

    "Year" is a plain parameter since AT-142 (no YearContext DB entity
    anymore) — this fixture just centralizes the value the rest of this
    file's fixtures/tests use.
    """
    return 2025


@pytest.fixture
def donator(app, test_organization):
    """Create test donator, via the org-scoped session.

    Note:
        DrawQueries.get_items_for_year/get_blocks_for_year now resolve
        Item/Block reads through get_current_org_session() — the same
        session the real draw API request (via admin_headers/user_headers,
        both derived from test_organization) resolves for this
        organization. Writing via plain db.session here (a different
        Postgres schema) would make this donator — and any Item that
        references it — invisible to those reads, and would violate the
        Item.donator_id foreign key besides (each org schema has its own
        donators table). A bare app.app_context() is used (rather than
        app.test_request_context(), which would auto-close this session
        via org_context.py's teardown_request hook) because that hook only
        fires when the with-block exits — by which point the `id` below is
        already cached — so it wouldn't help here either way; this session
        is opened by hand via get_org_session() rather than through a real
        request, so it must be closed by hand too. Skipping that close
        previously left the SELECT that reloads `donator.id` (post-commit
        attributes are expired by SQLAlchemy's default expire_on_commit)
        sitting open as an idle-in-transaction backend indefinitely,
        holding a lock that later blocked this organization's `DROP SCHEMA
        ... CASCADE` in test_organization's teardown forever — the root
        cause of a real hang/deadlock traced via pg_stat_activity.
    """
    with app.app_context():
        session = get_org_session(test_organization["id"])
        try:
            donator = Donator(name="Test Donator", email="donator@test.example.com")
            session.add(donator)
            session.commit()
            _ = donator.id  # force-load before this session goes out of scope
        finally:
            session.close()
    return donator


@pytest.fixture
def year_metadata(app, test_organization, year_context):
    """AT-136: a draw now requires a real YearMetadata row (org-scoped session, see `donator`)."""
    with app.app_context():
        session = get_org_session(test_organization["id"])
        try:
            session.add(
                YearMetadata(
                    year=year_context,
                    highest_ticket_number=100,
                    max_double_winners=0,
                    max_triple_winners=0,
                )
            )
            session.commit()
        finally:
            session.close()


@pytest.fixture
def items(app, test_organization, year_context, donator):
    """Create test items for draw, via the org-scoped session (see `donator`)."""
    with app.app_context():
        session = get_org_session(test_organization["id"])
        try:
            items = [
                Item(
                    name="Item 1",
                    notes="Test Item 1",
                    unit_price=10.0,
                    year=year_context,
                    raffle_start_day=1,
                    raffle_end_day=24,
                    donator_id=donator.id,
                ),
                Item(
                    name="Item 2",
                    notes="Test Item 2",
                    unit_price=20.0,
                    year=year_context,
                    raffle_start_day=1,
                    raffle_end_day=24,
                    donator_id=donator.id,
                ),
            ]

            for item in items:
                session.add(item)

            session.commit()
            for item in items:
                _ = item.id  # force-load before this session goes out of scope
        finally:
            session.close()
    return items


@pytest.fixture
def customers(app):
    """Create test customers."""
    customers = [
        Customer(first_name="Max", last_name="Mustermann", email="max@test.example.com"),
        Customer(first_name="Maria", last_name="Musterfrau", email="maria@test.example.com"),
    ]

    for customer in customers:
        db.session.add(customer)

    db.session.commit()
    return customers


@pytest.fixture
def winning_numbers(app, year_context, customers):
    """Create test winning numbers."""
    numbers = [
        WinningNumber(
            number=101, customer_id=customers[0].id, year=year_context
        ),
        WinningNumber(
            number=102, customer_id=customers[0].id, year=year_context
        ),
        WinningNumber(
            number=201, customer_id=customers[1].id, year=year_context
        ),
    ]

    for num in numbers:
        db.session.add(num)

    db.session.commit()
    return numbers


@pytest.fixture
def complete_draw_data(year_context, year_metadata, items, customers, winning_numbers):
    """Fixture that combines all necessary data for a draw."""
    return {
        "year": year_context,
        "items": items,
        "customers": customers,
        "winning_numbers": winning_numbers,
    }


# ============================================================================
# TEST SUITE: POST /api/draws/{year} - Execute Draw
# ============================================================================


def test_execute_draw_success_with_admin(client, admin_headers, complete_draw_data):
    """
    Anforderung: Admin kann Auslosung durchführen.

    Testfall:
    - Given: Admin-User, gültige Daten für Jahr 2025
    - When: POST /api/draws/2025
    - Then: 201 Created, DrawResult mit Assignments
    """
    year = complete_draw_data["year"]

    response = client.post(f"/api/draws/{year}", headers=admin_headers, json={})

    assert response.status_code == 201
    data = response.get_json()

    # Verify response structure
    assert "id" in data
    assert data["year"] == year
    assert "draw_at" in data
    assert "results" in data

    # Verify results
    results = data["results"]
    assert results["year"] == year
    assert results["total_items"] == len(complete_draw_data["items"])
    assert len(results["assignments"]) > 0
    assert "statistics" in results


def test_execute_draw_forbidden_for_normal_user(
    client, user_headers, complete_draw_data
):
    """
    Anforderung: Normale User dürfen Auslosung durchführen.

    Testfall:
    - Given: Normal-User (non-admin)
    - When: POST /api/draws/2025
    - Then: 201 Success
    """
    year = complete_draw_data["year"]

    response = client.post(f"/api/draws/{year}", headers=user_headers, json={})

    assert response.status_code == 201
    data = response.get_json()
    assert "id" in data
    assert data["year"] == year


def test_execute_draw_unauthorized_without_token(client, complete_draw_data):
    """
    Anforderung: Auslosung erfordert Authentication.

    Testfall:
    - Given: Kein JWT Token
    - When: POST /api/draws/2025
    - Then: 401 Unauthorized
    """
    year = complete_draw_data["year"]

    response = client.post(f"/api/draws/{year}", json={})

    assert response.status_code == 401


def test_execute_draw_fails_without_items(
    client, admin_headers, year_context, year_metadata, customers, winning_numbers
):
    """
    Anforderung: Auslosung schlägt fehl wenn keine Items vorhanden.

    Testfall:
    - Given: Jahr ohne Items
    - When: POST /api/draws/2025
    - Then: 400 Bad Request "No items found"
    """
    response = client.post(
        f"/api/draws/{year_context}", headers=admin_headers, json={}
    )

    assert response.status_code == 400
    data = response.get_json()
    assert "No items found" in data["error"]


def test_execute_draw_fails_without_winning_numbers(
    client, admin_headers, year_context, year_metadata, items
):
    """
    Anforderung: Auslosung funktioniert auch ohne Gewinnnummern.

    Testfall:
    - Given: Jahr ohne Gewinnnummern
    - When: POST /api/draws/2025
    - Then: 201 Success
    """
    response = client.post(
        f"/api/draws/{year_context}", headers=admin_headers, json={}
    )

    assert response.status_code == 201
    data = response.get_json()
    assert "id" in data
    assert data["year"] == year_context


def test_execute_draw_fails_for_year_with_no_data(client, admin_headers):
    """
    Anforderung: Auslosung schlägt fehl für ein Jahr ohne jegliche Daten.

    Testfall:
    - Given: Jahr ohne Items UND ohne YearMetadata (AT-142: "Jahr" ist ein
      reiner Parameter, es gibt keine separate "YearContext"-Existenzprüfung
      mehr)
    - When: POST /api/draws/2099
    - Then: 400 Bad Request, error_code "draw.year_metadata_missing" (AT-136:
      seit der Metadaten-Pflicht ist das der erste Blocker, noch vor der
      Items-Prüfung — separat abgedeckt durch test_execute_draw_fails_without_items)
    """
    response = client.post("/api/draws/2099", headers=admin_headers, json={})

    assert response.status_code == 400
    data = response.get_json()
    assert data["error_code"] == "draw.year_metadata_missing"


def test_execute_draw_prevents_duplicate_without_force(
    client, admin_headers, complete_draw_data
):
    """
    Anforderung: Auslosung verhindert Duplikate ohne force=true.

    Testfall:
    - Given: Auslosung bereits durchgeführt
    - When: POST /api/draws/2025 ohne force
    - Then: 409 Conflict "already exists"
    """
    year = complete_draw_data["year"]

    # First draw
    response1 = client.post(f"/api/draws/{year}", headers=admin_headers, json={})
    assert response1.status_code == 201

    # Second draw without force
    response2 = client.post(
        f"/api/draws/{year}", headers=admin_headers, json={"force": False}
    )

    assert response2.status_code == 409
    data = response2.get_json()
    assert "already exists" in data["error"]


def test_execute_draw_allows_rerun_with_force(
    client, admin_headers, complete_draw_data
):
    """
    Anforderung: Auslosung erlaubt Wiederholung mit force=true.

    Testfall:
    - Given: Auslosung bereits durchgeführt
    - When: POST /api/draws/2025 mit force=true
    - Then: 201 Created, neue Auslosung gespeichert
    """
    year = complete_draw_data["year"]

    # First draw
    response1 = client.post(f"/api/draws/{year}", headers=admin_headers, json={})
    assert response1.status_code == 201
    first_id = response1.get_json()["id"]

    # Second draw with force
    response2 = client.post(
        f"/api/draws/{year}", headers=admin_headers, json={"force": True}
    )

    assert response2.status_code == 201
    second_id = response2.get_json()["id"]

    # Verify different IDs
    assert first_id != second_id


# ============================================================================
# TEST SUITE: GET /api/draws/{year}/latest - Get Latest Draw
# ============================================================================


def test_get_latest_draw_success(client, admin_headers, complete_draw_data):
    """
    Anforderung: API kann neueste Auslosung abrufen.

    Testfall:
    - Given: Auslosung durchgeführt
    - When: GET /api/draws/2025/latest
    - Then: 200 OK, DrawResult zurückgegeben
    """
    year = complete_draw_data["year"]

    # Execute draw
    draw_response = client.post(f"/api/draws/{year}", headers=admin_headers, json={})
    assert draw_response.status_code == 201
    draw_id = draw_response.get_json()["id"]

    # Get latest
    response = client.get(f"/api/draws/{year}/latest", headers=admin_headers)

    assert response.status_code == 200
    data = response.get_json()
    assert data["id"] == draw_id
    assert data["year"] == year


def test_get_latest_draw_returns_404_if_no_draw(client, admin_headers, year_context):
    """
    Anforderung: API gibt 404 zurück wenn keine Auslosung existiert.

    Testfall:
    - Given: Kein Draw für Jahr 2025
    - When: GET /api/draws/2025/latest
    - Then: 404 Not Found
    """
    response = client.get(
        f"/api/draws/{year_context}/latest", headers=admin_headers
    )

    assert response.status_code == 404
    data = response.get_json()
    assert "No draw found" in data["error"]


def test_get_latest_draw_returns_newest_when_multiple_exist(
    client, admin_headers, complete_draw_data
):
    """
    Anforderung: API gibt neueste Auslosung bei mehreren zurück.

    Testfall:
    - Given: Mehrere Auslosungen für Jahr
    - When: GET /api/draws/2025/latest
    - Then: Neueste Auslosung zurückgegeben
    """
    year = complete_draw_data["year"]

    # Execute multiple draws
    client.post(f"/api/draws/{year}", headers=admin_headers, json={})
    client.post(f"/api/draws/{year}", headers=admin_headers, json={"force": True})
    response3 = client.post(
        f"/api/draws/{year}", headers=admin_headers, json={"force": True}
    )

    latest_id = response3.get_json()["id"]

    # Get latest
    response = client.get(f"/api/draws/{year}/latest", headers=admin_headers)

    assert response.status_code == 200
    data = response.get_json()
    assert data["id"] == latest_id


def test_get_latest_draw_requires_auth(client, complete_draw_data):
    """
    Anforderung: GET latest draw erfordert Authentication.

    Testfall:
    - Given: Kein JWT Token
    - When: GET /api/draws/2025/latest
    - Then: 401 Unauthorized
    """
    year = complete_draw_data["year"]

    response = client.get(f"/api/draws/{year}/latest")

    assert response.status_code == 401


# ============================================================================
# TEST SUITE: GET /api/draws/{year}/all - Get All Draws
# ============================================================================


def test_get_all_draws_returns_all_draws(client, admin_headers, complete_draw_data):
    """
    Anforderung: API kann alle Auslosungen für Jahr abrufen.

    Testfall:
    - Given: 3 Auslosungen für Jahr
    - When: GET /api/draws/2025/all
    - Then: 200 OK, 3 Draws zurückgegeben
    """
    year = complete_draw_data["year"]

    # Execute 3 draws
    client.post(f"/api/draws/{year}", headers=admin_headers, json={})
    client.post(f"/api/draws/{year}", headers=admin_headers, json={"force": True})
    client.post(f"/api/draws/{year}", headers=admin_headers, json={"force": True})

    # Get all
    response = client.get(f"/api/draws/{year}/all", headers=admin_headers)

    assert response.status_code == 200
    data = response.get_json()
    assert "draws" in data
    assert "total" in data
    assert len(data["draws"]) == 3
    assert data["total"] == 3


def test_get_all_draws_returns_empty_list_if_no_draws(
    client, admin_headers, year_context
):
    """
    Anforderung: API gibt leere Liste zurück wenn keine Draws existieren.
    """
    response = client.get(
        f"/api/draws/{year_context}/all", headers=admin_headers
    )

    assert response.status_code == 200
    data = response.get_json()
    assert data["draws"] == []
    assert data["total"] == 0


# ============================================================================
# TEST SUITE: GET /api/draws/id/{draw_id} - Get Draw by ID
# ============================================================================


def test_get_draw_by_id_success(client, admin_headers, complete_draw_data):
    """
    Anforderung: API kann spezifischen Draw by ID abrufen.
    """
    year = complete_draw_data["year"]

    # Execute draw
    draw_response = client.post(f"/api/draws/{year}", headers=admin_headers, json={})
    draw_id = draw_response.get_json()["id"]

    # Get by ID
    response = client.get(f"/api/draws/id/{draw_id}", headers=admin_headers)

    assert response.status_code == 200
    data = response.get_json()
    assert data["id"] == draw_id


def test_get_draw_by_id_returns_404_if_not_found(client, admin_headers):
    """
    Anforderung: API gibt 404 zurück wenn Draw ID nicht existiert.
    """
    response = client.get("/api/draws/id/99999", headers=admin_headers)

    assert response.status_code == 404


# ============================================================================
# TEST SUITE: DELETE /api/draws/id/{draw_id} - Delete Draw
# ============================================================================


def test_execute_draw_without_draws_permission_is_forbidden(
    client, app, test_organization, complete_draw_data
):
    """Test that a non-admin User with no 'draws' grant gets 403."""
    from flask_jwt_extended import create_access_token

    from app.features.membership.auth.domain.user_model import User

    with app.app_context():
        user = User(
            username="ungranted_draws_user",
            email="ungranted_draws_user@example.com",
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

    year = complete_draw_data["year"]
    response = client.post(
        f"/api/draws/{year}",
        headers={"Authorization": f"Bearer {token}"},
        json={},
    )

    assert response.status_code == 403
    assert response.get_json()["error_code"] == "auth.feature_permission_required"
