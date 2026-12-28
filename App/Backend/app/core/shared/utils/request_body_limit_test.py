"""Tests for the request-body size limit (F-5 of the 2026-12-05 security audit)."""

from flask import Flask, request

from app.core.config.constants import DEFAULT_MAX_CONTENT_LENGTH_BYTES
from app.core.shared.utils.request_body_limit import (
    register_413_handler,
    request_body_limit,
)


def _tiny_app() -> Flask:
    """A bare Flask app with a 1 KiB global limit and one raised-limit route."""
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 1024

    @app.post("/default")
    def default_route():
        return {"size": len(request.get_data())}

    @app.post("/raised")
    @request_body_limit(4096)
    def raised_route():
        return {"size": len(request.get_data())}

    return app


def test_decorator_raises_the_limit_for_its_route_only():
    """A body over the global but under the route limit passes only on the decorated route."""
    client = _tiny_app().test_client()

    assert client.post("/default", data=b"x" * 2048).status_code == 413
    response = client.post("/raised", data=b"x" * 2048)
    assert response.status_code == 200
    assert response.get_json() == {"size": 2048}


def test_decorator_still_rejects_bodies_over_the_route_limit():
    client = _tiny_app().test_client()

    assert client.post("/raised", data=b"x" * 4097).status_code == 413


def test_default_limit_is_one_mebibyte():
    assert DEFAULT_MAX_CONTENT_LENGTH_BYTES == 1024 * 1024


def test_app_config_sets_the_global_limit(app):
    assert app.config["MAX_CONTENT_LENGTH"] == DEFAULT_MAX_CONTENT_LENGTH_BYTES


def test_oversized_json_returns_413_with_error_code(client):
    """A JSON body over the global limit is refused before the route sees it."""
    padding = "x" * (DEFAULT_MAX_CONTENT_LENGTH_BYTES + 1)

    response = client.post(
        "/api/auth/login",
        json={"username": "nobody", "password": padding},
    )

    assert response.status_code == 413
    body = response.get_json()
    assert body["error_code"] == "request.too_large"
    assert "nobody" not in body["message"]


def test_normal_json_request_is_not_affected(client):
    response = client.post("/api/auth/login", json={"username": "nobody", "password": "x"})

    assert response.status_code == 401


def test_flask_level_413_handler_uses_the_same_error_code():
    """Requests outside Flask-RESTX get the same body shape and code."""
    app = _tiny_app()
    register_413_handler(app)

    response = app.test_client().post("/default", data=b"x" * 2048)

    assert response.status_code == 413
    assert response.get_json()["error_code"] == "request.too_large"


def test_error_code_is_visible_to_the_translation_check():
    """scripts/check_error_code_translations.py only sees error_code="..." literals."""
    import importlib.util
    from pathlib import Path

    script = Path(__file__).resolve().parents[4] / "scripts" / "check_error_code_translations.py"
    spec = importlib.util.spec_from_file_location("check_error_code_translations", script)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    assert "request.too_large" in module.collect_backend_codes()
