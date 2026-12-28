"""A read-only donors grant shows the area but rejects every write (AT-353).

Representative end-to-end check of the read/write split through a real CRUD
area; the decorator itself is unit-tested in feature_permission_required_test.py.
"""

import pytest

pytestmark = pytest.mark.grant_permissions("donors:read")

WRITE_ERROR = "auth.write_permission_required"


@pytest.fixture
def donator_id(client, admin_auth_headers):
    """Create a donator as admin and return its id."""
    response = client.post("/api/donators/", json={"name": "Firma Lesen"}, headers=admin_auth_headers)
    assert response.status_code == 201, response.get_data(as_text=True)
    return response.get_json()["id"]


def test_read_only_user_can_list_and_view(client, auth_headers, donator_id):
    """Test that read access serves the list and the detail."""
    assert client.get("/api/donators/", headers=auth_headers).status_code == 200
    assert client.get(f"/api/donators/{donator_id}", headers=auth_headers).status_code == 200


def test_read_only_user_cannot_create(client, auth_headers):
    """Test that create is rejected with the write error code."""
    response = client.post("/api/donators/", json={"name": "Neu"}, headers=auth_headers)

    assert response.status_code == 403
    assert response.get_json()["error_code"] == WRITE_ERROR


def test_read_only_user_cannot_update_or_delete(client, auth_headers, admin_auth_headers, donator_id):
    """Test that update and delete are rejected and leave the donator unchanged."""
    update = client.put(f"/api/donators/{donator_id}", json={"name": "Geändert"}, headers=auth_headers)
    delete = client.delete(f"/api/donators/{donator_id}", headers=auth_headers)

    assert update.status_code == 403
    assert update.get_json()["error_code"] == WRITE_ERROR
    assert delete.status_code == 403
    assert delete.get_json()["error_code"] == WRITE_ERROR
    current = client.get(f"/api/donators/{donator_id}", headers=admin_auth_headers).get_json()
    assert current["name"] == "Firma Lesen"
