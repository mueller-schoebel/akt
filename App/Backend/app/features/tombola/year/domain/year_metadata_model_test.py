"""
Tests für Jahres-Metadaten Feature - Anforderungsbasiert

Diese Tests prüfen die fachlichen Anforderungen, nicht nur die Implementierung:
- Metadaten können pro Jahr verwaltet werden
- Validierungsregeln werden eingehalten
- 0 ist als Wert erlaubt (Zurücksetzen-Funktion)
- Nicht-existierende Metadaten führen zu 404, nicht zu Fehler
- JWT-Authentifizierung ist erforderlich
"""

from datetime import datetime

import pytest

from app.core.shared.db.org_engine import get_org_session
from app.features.membership.customer.domain.models import WinningNumber
from app.features.tombola.year.domain.year_metadata_model import YearMetadata
from app.features.tombola.year.domain.year_metadata_service import YearMetadataService

# Grant test_user the 'draws' permission for every test in this module (AT-165).
#
# Tests in this file that hit the real API (see class docstring on
# TestYearMetadataRequirements) use either the auth_headers fixture
# directly, or their own client.post("/api/auth/login", ...) call with
# the same "testuser" credentials as the test_user fixture — both resolve
# to the same underlying User row by user_id, so this single grant
# covers both patterns.
pytestmark = pytest.mark.grant_permissions("draws")


class TestYearMetadataRequirements:
    """Tests für fachliche Anforderungen der Jahres-Metadaten.

    Tests that read/write metadata exercise YearMetadataService only through
    the real API (client + auth_headers), never by calling the service class
    directly. create_metadata/update_metadata/delete_metadata/get_metadata
    (and validate_metadata when a year is given) resolve their session via
    get_current_org_session(), which requires a real request context
    carrying the JWT's organization_id claim (set up by the before_request
    hook in app/core/shared/db/org_context.py) — a bare app.app_context()
    has no such request, so direct service calls would raise
    PermissionError("auth.organization_required") outside of a request.
    Pure validation checks that never pass a `year` (so never touch the
    database) still call validate_metadata directly.
    """

    def test_metadata_must_be_unique_per_year(self, client, auth_headers):
        """
        Anforderung: Pro Jahr können nur einmalige Metadaten existieren.
        Versuch, zweite Metadaten für dasselbe Jahr zu erstellen, muss fehlschlagen.
        """
        # Erste Metadaten für 2025 erstellen
        response = client.post(
            "/api/years/2025/metadata",
            json={
                "highest_ticket_number": 5,
                "max_double_winners": 3,
                "max_triple_winners": 1,
            },
            headers=auth_headers,
        )
        assert response.status_code == 201
        assert response.get_json()["year"] == 2025

        # Versuch, zweite Metadaten für 2025 zu erstellen
        response = client.post(
            "/api/years/2025/metadata",
            json={
                "highest_ticket_number": 6,
                "max_double_winners": 2,
                "max_triple_winners": 0,
            },
            headers=auth_headers,
        )
        assert response.status_code == 409

    def test_highest_ticket_number_must_allow_zero(self, client, auth_headers):
        """
        Anforderung: highest_ticket_number muss 0 erlauben (für Zurücksetzen).
        Wert 0 bedeutet: Noch keine Gewinnnummern vergeben.
        """
        response = client.post(
            "/api/years/2025/metadata",
            json={
                "highest_ticket_number": 0,  # Muss erlaubt sein!
                "max_double_winners": 0,
                "max_triple_winners": 0,
            },
            headers=auth_headers,
        )

        assert response.status_code == 201
        assert response.get_json()["highest_ticket_number"] == 0

        # Validierung sollte keinen Fehler haben
        errors = YearMetadataService.validate_metadata(
            {
                "highest_ticket_number": 0,
                "max_double_winners": 0,
                "max_triple_winners": 0,
            }
        )
        assert len(errors) == 0

    def test_negative_values_must_be_rejected(self, app):
        """
        Anforderung: Negative Werte dürfen nicht erlaubt sein.
        Alle Zahlen müssen >= 0 sein.
        """
        with app.app_context():
            # Test negative highest_ticket_number
            errors = YearMetadataService.validate_metadata(
                {
                    "highest_ticket_number": -1,
                    "max_double_winners": 0,
                    "max_triple_winners": 0,
                }
            )
            assert "highest_ticket_number" in errors
            assert ">= 0" in errors["highest_ticket_number"]

            # Test negative max_double_winners
            errors = YearMetadataService.validate_metadata(
                {
                    "highest_ticket_number": 100,
                    "max_double_winners": -5,
                    "max_triple_winners": 0,
                }
            )
            assert "max_double_winners" in errors

            # Test negative max_triple_winners
            errors = YearMetadataService.validate_metadata(
                {
                    "highest_ticket_number": 100,
                    "max_double_winners": 0,
                    "max_triple_winners": -2,
                }
            )
            assert "max_triple_winners" in errors

    def test_metadata_for_different_years_are_independent(self, client, auth_headers):
        """
        Anforderung: Metadaten verschiedener Jahre sind unabhängig.
        Jedes Jahr kann eigene Metadaten haben.
        """
        # Metadaten für 2024
        client.post(
            "/api/years/2024/metadata",
            json={
                "highest_ticket_number": 3,
                "max_double_winners": 2,
                "max_triple_winners": 1,
            },
            headers=auth_headers,
        )

        # Metadaten für 2025
        client.post(
            "/api/years/2025/metadata",
            json={
                "highest_ticket_number": 5,
                "max_double_winners": 4,
                "max_triple_winners": 2,
            },
            headers=auth_headers,
        )

        # Beide existieren unabhängig
        loaded_2024 = client.get("/api/years/2024/metadata", headers=auth_headers).get_json()
        loaded_2025 = client.get("/api/years/2025/metadata", headers=auth_headers).get_json()

        assert loaded_2024["highest_ticket_number"] == 3
        assert loaded_2025["highest_ticket_number"] == 5
        assert loaded_2024["max_double_winners"] == 2
        assert loaded_2025["max_double_winners"] == 4

    def test_metadata_can_be_updated(self, client, auth_headers):
        """
        Anforderung: Metadaten müssen aktualisierbar sein.
        Update muss bestehende Werte überschreiben.

        Erstellt mit highest_ticket_number: 0 (statt eines Werts > 0),
        damit keine Gewinnnummern generiert werden — sonst würde das
        anschließende Zurücksetzen auf 0 gegen die "highest_ticket_number
        darf nicht unter die höchste bereits existierende Nummer fallen"
        Validierung verstoßen.
        """
        # Erstellen
        create_response = client.post(
            "/api/years/2025/metadata",
            json={
                "highest_ticket_number": 0,
                "max_double_winners": 3,
                "max_triple_winners": 1,
            },
            headers=auth_headers,
        )
        original_id = create_response.get_json()["id"]

        # Aktualisieren (inkl. Zurücksetzen auf 0)
        response = client.put(
            "/api/years/2025/metadata",
            json={
                "highest_ticket_number": 0,
                "max_double_winners": 0,
                "max_triple_winners": 0,
            },
            headers=auth_headers,
        )
        updated = response.get_json()

        # Gleiche ID, neue Werte
        assert updated["id"] == original_id
        assert updated["highest_ticket_number"] == 0
        assert updated["max_double_winners"] == 0
        assert updated["max_triple_winners"] == 0

    def test_metadata_can_be_deleted(self, client, auth_headers):
        """
        Anforderung: Metadaten müssen löschbar sein.
        Nach Löschen sollte GET 404 zurückgeben.
        """
        # Erstellen
        client.post(
            "/api/years/2025/metadata",
            json={
                "highest_ticket_number": 5,
                "max_double_winners": 3,
                "max_triple_winners": 1,
            },
            headers=auth_headers,
        )

        # Existiert
        assert client.get("/api/years/2025/metadata", headers=auth_headers).status_code == 200

        # Löschen
        response = client.delete("/api/years/2025/metadata", headers=auth_headers)
        assert response.status_code == 204

        # Existiert nicht mehr
        assert client.get("/api/years/2025/metadata", headers=auth_headers).status_code == 404

    def test_get_nonexistent_metadata_returns_none(self, client, auth_headers):
        """
        Anforderung: Abruf nicht-existierender Metadaten gibt 404 zurück.
        Dies ist kein Fehler, sondern normaler Zustand für neue Jahre.
        """
        # Jahr 2099 hat keine Metadaten
        response = client.get("/api/years/2099/metadata", headers=auth_headers)
        assert response.status_code == 404

    def test_all_fields_are_required(self, app):
        """
        Anforderung: Alle drei Felder sind Pflicht.
        Fehlende Felder müssen Validierungsfehler auslösen.
        """
        with app.app_context():
            # Fehlendes highest_ticket_number
            errors = YearMetadataService.validate_metadata(
                {"max_double_winners": 3, "max_triple_winners": 1}
            )
            assert "highest_ticket_number" in errors
            assert "required" in errors["highest_ticket_number"].lower()

            # Fehlendes max_double_winners
            errors = YearMetadataService.validate_metadata(
                {"highest_ticket_number": 5, "max_triple_winners": 1}
            )
            assert "max_double_winners" in errors

            # Fehlendes max_triple_winners
            errors = YearMetadataService.validate_metadata(
                {"highest_ticket_number": 5, "max_double_winners": 3}
            )
            assert "max_triple_winners" in errors

    def test_year_range_validation(self, client, auth_headers):
        """
        Anforderung: Jahr sollte im vernünftigen Bereich liegen.
        Service akzeptiert alle Jahre, zeigt aber Warnung für unplausible Werte.
        """
        # Gültige Jahre sollten OK sein (kein Validierungsfehler -> 201 Created)
        for year in [2020, 2024, 2025, 2050, 2100]:
            response = client.post(
                f"/api/years/{year}/metadata",
                json={
                    "highest_ticket_number": 5,
                    "max_double_winners": 3,
                    "max_triple_winners": 1,
                },
                headers=auth_headers,
            )
            assert response.status_code == 201


    def test_create_metadata_auto_generates_blank_winning_numbers(
        self, client, auth_headers, test_organization
    ):
        """Creating year metadata auto-generates highest_ticket_number blank tickets.

        Removes the separate manual bulk-generate step from the normal
        flow: a clean-state raffle should get every winning number (and
        its claim_secret) generated the moment the year is set up.
        """
        response = client.post(
            "/api/years/2026/metadata",
            json={
                "highest_ticket_number": 5,
                "max_double_winners": 0,
                "max_triple_winners": 0,
            },
            headers=auth_headers,
        )
        assert response.status_code == 201

        session = get_org_session(test_organization["id"])
        generated = (
            session.query(WinningNumber).filter_by(year=2026).order_by(WinningNumber.number).all()
        )
        session.close()

        assert [wn.number for wn in generated] == [1, 2, 3, 4, 5]
        assert all(wn.customer_id is None for wn in generated)
        assert len({wn.claim_secret for wn in generated}) == 5

    def test_create_metadata_with_zero_tickets_generates_none(
        self, client, auth_headers, test_organization
    ):
        """highest_ticket_number: 0 (the reset value) generates no rows, no error."""
        response = client.post(
            "/api/years/2026/metadata",
            json={
                "highest_ticket_number": 0,
                "max_double_winners": 0,
                "max_triple_winners": 0,
            },
            headers=auth_headers,
        )
        assert response.status_code == 201

        session = get_org_session(test_organization["id"])
        count = session.query(WinningNumber).filter_by(year=2026).count()
        session.close()

        assert count == 0


class TestYearMetadataAPIRequirements:
    """Tests für API-Anforderungen (REST-Endpunkte)"""

    def test_api_requires_jwt_authentication(self, client, test_user):
        """
        Anforderung: Alle API-Endpunkte erfordern JWT-Authentifizierung.
        Ohne Token: 401 Unauthorized.
        """
        # GET ohne Token
        response = client.get("/api/years/2025/metadata")
        assert response.status_code == 401

        # POST ohne Token
        response = client.post(
            "/api/years/2025/metadata",
            json={
                "highest_ticket_number": 5,
                "max_double_winners": 3,
                "max_triple_winners": 1,
            },
        )
        assert response.status_code == 401

        # PUT ohne Token
        response = client.put(
            "/api/years/2025/metadata",
            json={
                "highest_ticket_number": 6,
                "max_double_winners": 4,
                "max_triple_winners": 2,
            },
        )
        assert response.status_code == 401

        # DELETE ohne Token
        response = client.delete("/api/years/2025/metadata")
        assert response.status_code == 401

    def test_api_does_not_require_admin_role(self, client, test_user, test_organization):
        """
        Anforderung: Metadaten-API erfordert KEINEN Admin-Zugriff.
        Normaler Benutzer (nicht Admin) kann Metadaten verwalten.
        """
        # Login als normaler User
        login_response = client.post(
            "/api/auth/login",
            json={
                "username": "testuser",
                "password": "TestPass123!",
                "org_slug": test_organization["slug"],
            },
        )
        assert login_response.status_code == 200
        token = login_response.json["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # POST sollte funktionieren (nicht 403 Forbidden)
        response = client.post(
            "/api/years/2025/metadata",
            json={
                "highest_ticket_number": 5,
                "max_double_winners": 3,
                "max_triple_winners": 1,
            },
            headers=headers,
        )
        assert response.status_code == 201  # Created
        assert "id" in response.json

    def test_api_get_returns_404_for_nonexistent_metadata(self, client, test_user, test_organization):
        """
        Anforderung: GET auf nicht-existierende Metadaten gibt 404.
        Frontend behandelt 404 als "noch nicht erstellt" ohne Error-Message.
        """
        # Login
        login_response = client.post(
            "/api/auth/login",
            json={
                "username": "testuser",
                "password": "TestPass123!",
                "org_slug": test_organization["slug"],
            },
        )
        token = login_response.json["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # GET für Jahr ohne Metadaten
        response = client.get("/api/years/2099/metadata", headers=headers)
        assert response.status_code == 404

    def test_api_post_creates_metadata(self, client, test_user, test_organization):
        """
        Anforderung: POST erstellt neue Metadaten und gibt 201 Created zurück.
        Response enthält alle Felder inkl. id, year, timestamps.
        """
        # Login
        login_response = client.post(
            "/api/auth/login",
            json={
                "username": "testuser",
                "password": "TestPass123!",
                "org_slug": test_organization["slug"],
            },
        )
        token = login_response.json["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # POST
        response = client.post(
            "/api/years/2025/metadata",
            json={
                "highest_ticket_number": 5,
                "max_double_winners": 3,
                "max_triple_winners": 1,
            },
            headers=headers,
        )

        assert response.status_code == 201
        data = response.json
        assert data["year"] == 2025
        assert data["highest_ticket_number"] == 5
        assert data["max_double_winners"] == 3
        assert data["max_triple_winners"] == 1
        assert "id" in data
        assert "created_at" in data
        assert "updated_at" in data

    def test_api_put_updates_metadata(self, client, test_user, test_organization):
        """
        Anforderung: PUT aktualisiert bestehende Metadaten.
        Kann verwendet werden für Zurücksetzen auf 0,0,0.

        Erstellt mit highest_ticket_number: 0, damit keine Gewinnnummern
        generiert werden — sonst würde das Zurücksetzen auf 0 gegen die
        "nicht unter die höchste bereits existierende Nummer" Validierung
        verstoßen.
        """
        # Login
        login_response = client.post(
            "/api/auth/login",
            json={
                "username": "testuser",
                "password": "TestPass123!",
                "org_slug": test_organization["slug"],
            },
        )
        token = login_response.json["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # POST (erstellen)
        client.post(
            "/api/years/2025/metadata",
            json={
                "highest_ticket_number": 0,
                "max_double_winners": 3,
                "max_triple_winners": 1,
            },
            headers=headers,
        )

        # PUT (zurücksetzen auf 0)
        response = client.put(
            "/api/years/2025/metadata",
            json={
                "highest_ticket_number": 0,
                "max_double_winners": 0,
                "max_triple_winners": 0,
            },
            headers=headers,
        )

        assert response.status_code == 200
        data = response.json
        assert data["highest_ticket_number"] == 0
        assert data["max_double_winners"] == 0
        assert data["max_triple_winners"] == 0

    def test_api_delete_removes_metadata(self, client, test_user, test_organization):
        """
        Anforderung: DELETE entfernt Metadaten.
        Nachfolgendes GET sollte 404 zurückgeben.
        """
        # Login
        login_response = client.post(
            "/api/auth/login",
            json={
                "username": "testuser",
                "password": "TestPass123!",
                "org_slug": test_organization["slug"],
            },
        )
        token = login_response.json["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # POST (erstellen)
        client.post(
            "/api/years/2025/metadata",
            json={
                "highest_ticket_number": 5,
                "max_double_winners": 3,
                "max_triple_winners": 1,
            },
            headers=headers,
        )

        # DELETE
        response = client.delete("/api/years/2025/metadata", headers=headers)
        assert response.status_code == 204  # No Content

        # GET sollte jetzt 404 sein
        response = client.get("/api/years/2025/metadata", headers=headers)
        assert response.status_code == 404

    def test_api_rejects_invalid_data(self, client, test_user, test_organization):
        """
        Anforderung: API validiert Eingabedaten und gibt 400 bei Fehlern.
        Fehler-Response enthält Details zu ungültigen Feldern.
        """
        # Login
        login_response = client.post(
            "/api/auth/login",
            json={
                "username": "testuser",
                "password": "TestPass123!",
                "org_slug": test_organization["slug"],
            },
        )
        token = login_response.json["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # Negative Werte
        response = client.post(
            "/api/years/2025/metadata",
            json={
                "highest_ticket_number": -1,
                "max_double_winners": 3,
                "max_triple_winners": 1,
            },
            headers=headers,
        )
        assert response.status_code == 400

        # Fehlende Felder
        response = client.post(
            "/api/years/2025/metadata",
            json={
                "highest_ticket_number": 5
                # max_double_winners und max_triple_winners fehlen
            },
            headers=headers,
        )
        assert response.status_code == 400


def test_timestamps_carry_the_utc_offset(client, auth_headers, test_organization):
    """The stored UTC time reaches the client with an explicit offset."""
    with client.application.app_context():
        session = get_org_session(test_organization["id"])
        session.add(
            YearMetadata(
                year=2031,
                highest_ticket_number=5,
                created_at=datetime(2031, 6, 30, 23, 30),
                updated_at=datetime(2031, 12, 1, 23, 30),
            )
        )
        session.commit()
        session.close()

    data = client.get("/api/years/2031/metadata", headers=auth_headers).get_json()

    assert data["created_at"] == "2031-06-30T23:30:00+00:00"
    assert data["updated_at"] == "2031-12-01T23:30:00+00:00"
