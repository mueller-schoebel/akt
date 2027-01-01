"""Error responses must not leak internals: no route hints on 404s (F-8), no library text (F-9)."""

import jwt as pyjwt
import pytest
from flask import Flask
from flask_restx import Api, Resource
from sqlalchemy.exc import IntegrityError

from app.core.config.config import Config, DevelopmentConfig, ProductionConfig
from app.core.shared.exceptions import (
    AlreadyExistsError,
    DatabaseError,
    ValidationError,
)
from app.core.shared.utils.errors import register_api_error_handlers
from app.features.membership.auth.domain.user_integrity_errors import user_write_error
from app.features.membership.organization.domain.organization_service import (
    OrganizationService,
)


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


_PORTAL = "/api/public/customer-portal"


def _assert_static_message(response, caplog, submitted, error_code):
    """The response and its log line carry the error_code, but not the submitted value."""
    body = response.get_json()
    assert body["error_code"] == error_code
    records = [r for r in caplog.records if getattr(r, "error_code", None) == error_code]
    assert records
    for text in (body["error"], body["message"], *(r.getMessage() for r in records)):
        assert text
        assert submitted.lower() not in text.lower()


class TestStaticDomainMessages:
    """Domain messages are static; the ``error_code`` identifies the case."""

    @pytest.mark.parametrize(
        ("method", "path", "payload", "submitted", "error_code"),
        [
            (
                "post",
                "/api/auth/register",
                {"username": "testuser", "email": "other@example.com", "password": "NewPass123!"},
                "testuser",
                "user.username_exists",
            ),
            (
                "post",
                "/api/auth/register",
                {"username": "other", "email": "testuser@example.com", "password": "NewPass123!"},
                "testuser@example.com",
                "user.email_exists",
            ),
            ("get", "/api/auth/users?role=qzxrole", None, "qzxrole", "user.invalid_role_filter"),
            ("get", "/api/customers?sort_by=qzxsort", None, "qzxsort", "pagination.invalid_sort_by"),
            ("get", "/api/customers/987654", None, "987654", "customer.not_found"),
            ("put", "/api/blocks/987654", {"name": "x"}, "987654", "block.not_found"),
            ("get", "/api/draws/2087/latest", None, "2087", "draw.not_found"),
            (
                "get",
                f"{_PORTAL}/calendar/qzx-unknown-org",
                None,
                "qzx-unknown-org",
                "organization.not_found",
            ),
        ],
    )
    def test_submitted_value_is_not_repeated(
        self, client, test_user, admin_auth_headers, caplog, method, path, payload, submitted, error_code
    ):
        """A rejected request keeps its error_code and gets a fixed message."""
        with caplog.at_level("WARNING"):
            response = client.open(path, method=method.upper(), json=payload, headers=admin_auth_headers)

        _assert_static_message(response, caplog, submitted, error_code)

    def test_duplicate_customer_account(self, client, caplog):
        """The second registration of an email answers with a fixed message."""
        payload = {
            "email": "buyer@example.com",
            "password": "NewPass123!",
            "first_name": "Test",
            "last_name": "Buyer",
        }
        client.post(f"{_PORTAL}/account/register", json=payload)

        with caplog.at_level("WARNING"):
            response = client.post(f"{_PORTAL}/account/register", json=payload)

        assert response.status_code == 409
        _assert_static_message(response, caplog, payload["email"], "customer_account.email_exists")

    def test_duplicate_block_name(self, client, admin_auth_headers, caplog):
        """A block name that is taken is not repeated in the message."""
        payload = {"name": "Qzx Block", "start_day": 1, "end_day": 5}
        client.post("/api/blocks", json=payload, headers=admin_auth_headers)

        with caplog.at_level("WARNING"):
            response = client.post("/api/blocks", json=payload, headers=admin_auth_headers)

        assert response.status_code == 409
        _assert_static_message(response, caplog, payload["name"], "block.already_exists")

    def test_duplicate_organization_slug(self, app, test_organization):
        """The slug check names the case, not the slug."""
        with app.app_context(), pytest.raises(AlreadyExistsError) as exc:
            OrganizationService.create_organization(
                name="Other",
                slug=test_organization["slug"],
                admin_username="otheradmin",
                admin_email="otheradmin@example.com",
                admin_password="NewPass123!",
            )

        assert exc.value.error_code == "organization.slug_exists"
        assert str(exc.value) == "Organization slug already exists"

    def test_database_error_message_has_no_statement_parameters(self):
        """A failed user write keeps the driver error as its cause, not in its message."""
        cause = IntegrityError("UPDATE user SET email=%s", {"email": "new@example.com"}, Exception("constraint"))

        error = user_write_error(cause, message="Failed to update user", error_code="user.update_failed")

        assert isinstance(error, DatabaseError)
        assert error.error_code == "user.update_failed"
        assert str(error) == "Failed to update user"
