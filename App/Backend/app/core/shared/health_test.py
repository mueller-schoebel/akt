"""
Tests for health check endpoints.
"""


def test_health_check_success(client):
    """Test standard health check endpoint returning 200."""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.get_json()
    assert data["status"] == "healthy"
    assert "environment" in data
    assert data["checks"]["database"] == "connected"


def test_health_check_db_failure(client, mocker):
    """Test standard health check endpoint returning 503 on database failure."""
    mocker.patch("app.db.session.execute", side_effect=Exception("Database down"))
    response = client.get("/health")
    assert response.status_code == 503
    data = response.get_json()
    assert data["status"] == "unhealthy"
    assert data["checks"]["database"] == "error"
    assert "Database down" not in response.get_data(as_text=True)


def test_api_health_check_success(client):
    """Test RESTX api health check endpoint returning 200."""
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.get_json()
    assert data["status"] == "healthy"


def test_api_health_check_db_failure(client, mocker):
    """Test RESTX api health check endpoint returning 503 on database failure."""
    mocker.patch("app.db.session.execute", side_effect=Exception("Database down"))
    response = client.get("/api/health")
    assert response.status_code == 503
    data = response.get_json()
    assert data["status"] == "unhealthy"


def test_missing_route_returns_json_404(client):
    """Test that a nonexistent route returns a unified JSON error payload with 404 status."""
    response = client.get("/api/nonexistent-route-path")
    assert response.status_code == 404
    data = response.get_json()
    assert data is not None
    assert data["error"] == "Not Found"
    assert "not found" in data["message"].lower()
    assert data["status"] == 404
    assert data["error_code"] == "http_404"
    assert "timestamp" in data


def test_wrong_method_returns_json_405(client):
    """Test that requesting a route with the wrong HTTP method returns a JSON 405 payload."""
    response = client.post("/health")
    assert response.status_code == 405
    data = response.get_json()
    assert data is not None
    assert data["error"] == "Method Not Allowed"
    assert data["status"] == 405
    assert data["error_code"] == "http_405"
    assert "timestamp" in data
