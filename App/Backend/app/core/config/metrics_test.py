"""Tests for the Prometheus /metrics endpoint (app/core/config/metrics.py)."""

from prometheus_client import REGISTRY

from app import db
from app.features.membership.auth.domain.user_permission_model import UserPermission


def test_metrics_endpoint_exposes_prometheus_text_format(client):
    """GET /metrics returns 200 with the Prometheus text exposition format."""
    client.get("/health")  # generate at least one sample

    response = client.get("/metrics")

    assert response.status_code == 200
    assert "text/plain" in response.content_type
    body = response.get_data(as_text=True)
    assert "flask_http_request_total" in body
    assert "tombola_draw_runs_total" in body or "tombola_login_attempts_total" in body


def test_api_error_increments_api_errors_total(app, client, auth_headers, test_user):
    """A domain NotFoundError response increments tombola_api_errors_total{error_code=...}."""
    with app.app_context():
        db.session.add(UserPermission(user_id=test_user["id"], feature="donors:read"))
        db.session.commit()

    before = (
        REGISTRY.get_sample_value(
            "tombola_api_errors_total", {"error_code": "donator.not_found"}
        )
        or 0
    )

    response = client.get("/api/donators/999999999", headers=auth_headers)
    assert response.status_code == 404

    after = REGISTRY.get_sample_value(
        "tombola_api_errors_total", {"error_code": "donator.not_found"}
    )
    assert after == before + 1
