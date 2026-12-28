"""Error responses must not leak internals: no route hints on 404s (F-8), no library text (F-9)."""

import jwt as pyjwt
import pytest
from flask import Flask
from flask_restx import Api, Resource

from app.core.config.config import Config, DevelopmentConfig, ProductionConfig
from app.core.shared.exceptions import ValidationError
from app.core.shared.utils.errors import register_api_error_handlers


@pytest.fixture
def prod_client(app):
    """Test client with exception propagation off, as under gunicorn without debug."""
    app.config["PROPAGATE_EXCEPTIONS"] = False
    try:
        yield app.test_client()
    finally:
        app.config["PROPAGATE_EXCEPTIONS"] = None


class TestNotFoundHasNoRouteHints:
    """A domain 404 on an existing route must not append Flask-RESTX "did you mean" hints."""

    def test_domain_404_message_names_no_routes(self, prod_client, admin_auth_headers):
        """``NotFoundError`` keeps its own message and error_code, without route templates."""
        response = prod_client.get("/api/auth/users/999999", headers=admin_auth_headers)

        assert response.status_code == 404
        body = response.get_json()
        assert body["error_code"] == "user.not_found"
        assert "You have requested this URI" not in body["message"]
        assert "/api/" not in body["message"]

    @pytest.mark.parametrize("config_class", [Config, DevelopmentConfig, ProductionConfig])
    def test_404_help_is_off_in_every_config(self, config_class):
        """The hint is off in production too, not only in the testing config."""
        assert config_class.RESTX_ERROR_404_HELP is False


class TestNoLibraryTextInErrors:
    """JWT and bare ``ValueError`` responses carry a stable code and a fixed text (audit F-9)."""

    @pytest.mark.parametrize(
        ("key", "algorithm"),
        [("not-the-server-key-but-long-enough-0123456789", "HS256"), ("x" * 48, "HS512")],
    )
    def test_forged_token_gets_generic_message(self, prod_client, key, algorithm):
        """A token with a wrong signature or a refused alg must not echo PyJWT's text."""
        forged = pyjwt.encode({"sub": "1", "type": "access"}, key, algorithm=algorithm)

        response = prod_client.get("/api/auth/profile", headers={"Authorization": f"Bearer {forged}"})

        assert response.status_code == 401
        body = response.get_json()
        assert body["error_code"] == "auth.token_invalid"
        assert body["message"] == "Invalid token"
        assert body["error"] == "Invalid token"

    def test_bare_value_error_gets_generic_message(self):
        """An unexpected ``ValueError`` answers 400 ``validation_error`` without its own text."""
        flask_app = Flask(__name__)
        api = Api(flask_app)
        register_api_error_handlers(api)

        @api.route("/boom")
        class Boom(Resource):
            def get(self):
                raise ValueError("internal detail: column foo.bar is broken")

        response = flask_app.test_client().get("/boom")

        assert response.status_code == 400
        body = response.get_json()
        assert body["error_code"] == "validation_error"
        assert "internal detail" not in body["message"]
        assert "internal detail" not in body["error"]

    def test_domain_validation_error_keeps_its_message(self):
        """Domain exceptions keep their own (English, log-facing) message and code."""
        flask_app = Flask(__name__)
        api = Api(flask_app)
        register_api_error_handlers(api)

        @api.route("/domain")
        class Domain(Resource):
            def get(self):
                raise ValidationError("Name is required", error_code="item.name_required")

        body = flask_app.test_client().get("/domain").get_json()

        assert body["error_code"] == "item.name_required"
        assert body["message"] == "Name is required"
