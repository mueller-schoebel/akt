"""Tests for auth_first_validation: the JWT is checked before payload validation on protected routes."""

from flask_jwt_extended import jwt_required
from flask_restx import Resource

from app.core.shared.utils.auth_first_validation import (
    _validate_payload_auth_first,
    install_auth_first_validation,
    jwt_verify_kwargs,
    requires_jwt,
)


class TestRequiresJwt:
    """Detection of a flask-jwt-extended wrapper in the decorator chain."""

    def test_plain_function_is_not_protected(self):
        def view():
            return None

        assert requires_jwt(view) is False

    def test_jwt_required_function_is_protected(self):
        @jwt_required()
        def view():
            return None

        assert requires_jwt(view) is True

    def test_jwt_wrapper_below_another_decorator_is_found(self):
        import functools

        def outer(func):
            @functools.wraps(func)
            def wrapper(*args, **kwargs):
                return func(*args, **kwargs)

            return wrapper

        @outer
        @jwt_required()
        def view():
            return None

        assert requires_jwt(view) is True


def test_install_is_idempotent(app):
    """The app factory installs the hook; installing again keeps the same function."""
    assert Resource.validate_payload is _validate_payload_auth_first
    install_auth_first_validation()
    assert Resource.validate_payload is _validate_payload_auth_first


class TestProtectedRoutes:
    """Protected routes with @expect(validate=True) answer 401 before validating the body."""

    def test_anonymous_empty_body_gets_401_not_400(self, client):
        response = client.post("/api/items", json={})

        assert response.status_code == 401
        assert response.get_json()["error_code"] == "auth.token_missing"

    def test_anonymous_malformed_body_does_not_reveal_the_schema(self, client):
        response = client.post("/api/customers", json={"unexpected": 1})

        assert response.status_code == 401
        assert "errors" not in (response.get_json() or {})

    def test_anonymous_put_gets_401(self, client):
        response = client.put("/api/years/2026/metadata", json={})

        assert response.status_code == 401

    def test_invalid_token_gets_401(self, client):
        response = client.post("/api/items", json={}, headers={"Authorization": "Bearer not-a-jwt"})

        assert response.status_code in (401, 422)
        assert response.status_code != 400

    def test_authenticated_invalid_body_still_gets_400(self, client, auth_headers):
        """With a valid token the payload is still validated as before."""
        response = client.post("/api/items", json={}, headers=auth_headers)

        assert response.status_code == 400


class TestPublicRoutesUnchanged:
    """Routes without a JWT decorator keep validating the body for anonymous callers."""

    def test_login_with_empty_body_is_a_validation_error(self, client):
        response = client.post("/api/auth/login", json={})

        assert response.status_code == 400

    def test_customer_account_login_with_empty_body_is_a_validation_error(self, client):
        response = client.post("/api/public/customer-portal/account/login", json={})

        assert response.status_code == 400

    def test_refresh_without_expect_still_reports_missing_refresh_cookie(self, client):
        """Refresh uses jwt_required(refresh=True) and has no @expect, so the hook leaves it alone."""
        response = client.post("/api/auth/refresh")

        assert response.status_code == 401


def test_without_the_hook_an_anonymous_empty_body_got_400(client, monkeypatch):
    """Regression guard: flask-restx alone validates first, which is what the hook fixes."""
    from app.core.shared.utils import auth_first_validation

    monkeypatch.setattr(Resource, "validate_payload", auth_first_validation._original_validate_payload)

    response = client.post("/api/items", json={})

    assert response.status_code == 400


def _expect_routes(app):
    """Yield (method, rule, func) for every /api resource method that declares @expect."""
    for rule in app.url_map.iter_rules():
        if not rule.rule.startswith("/api/"):
            continue
        view_class = getattr(app.view_functions.get(rule.endpoint), "view_class", None)
        if view_class is None:
            continue
        for method in sorted(rule.methods - {"HEAD", "OPTIONS"}):
            func = getattr(view_class, method.lower(), None)
            if func is not None and "expect" in (getattr(func, "__apidoc__", None) or {}):
                yield method, rule.rule, func


def test_every_protected_expect_route_answers_401_to_an_anonymous_empty_body(app, client):
    """Fail-open guard: no protected @expect route validates the body before the JWT."""
    from app.core.shared.utils.unauthenticated_api_audit_test import _concrete

    checked, leaks = 0, []
    for method, rule, func in _expect_routes(app):
        if not requires_jwt(func) or jwt_verify_kwargs(func).get("optional"):
            continue
        checked += 1
        response = client.open(_concrete(rule, "sample"), method=method, json={})
        if response.status_code not in (401, 404):
            leaks.append((method, rule, response.status_code))

    assert checked > 10, "the url_map scan found suspiciously few protected @expect routes"
    assert leaks == []


def test_every_unprotected_expect_route_is_a_reviewed_public_route(app):
    """An @expect route without a detected JWT decorator must be pinned as public in the audit."""
    from app.core.shared.utils.unauthenticated_api_audit_test import (
        EXPECTED_UNAUTHENTICATED,
    )

    unprotected = sorted((method, rule) for method, rule, func in _expect_routes(app) if not requires_jwt(func))

    assert [key for key in unprotected if key not in EXPECTED_UNAUTHENTICATED] == []


class TestDecoratorArgumentsAreMirrored:
    """The early check uses the decorator's own arguments (optional, refresh, ...)."""

    @staticmethod
    def _mini_app(decorator):
        from flask import Flask
        from flask_jwt_extended import JWTManager
        from flask_restx import Api, Namespace, fields

        mini = Flask("auth_first_mini")
        mini.config.update(JWT_SECRET_KEY="mini-secret-key-for-tests-only-0123456789", TESTING=True)
        JWTManager(mini)
        api = Api(mini)
        ns = Namespace("mini")
        model = ns.model("Mini", {"name": fields.String(required=True)})

        @ns.route("/thing")
        class Thing(Resource):
            @ns.expect(model, validate=True)
            @decorator
            def post(self):
                return {"ok": True}

        api.add_namespace(ns, path="/mini")
        return mini

    def test_optional_jwt_route_still_validates_anonymous_bodies(self):
        install_auth_first_validation()
        mini = self._mini_app(jwt_required(optional=True))

        with mini.test_client() as mini_client:
            assert mini_client.post("/mini/thing", json={}).status_code == 400
            assert mini_client.post("/mini/thing", json={"name": "x"}).status_code == 200

    def test_required_jwt_route_rejects_anonymous_first(self):
        install_auth_first_validation()
        mini = self._mini_app(jwt_required())

        with mini.test_client() as mini_client:
            assert mini_client.post("/mini/thing", json={}).status_code == 401

    def test_kwargs_are_read_from_the_decorator(self):
        @jwt_required(optional=True, refresh=True, locations=["cookies"])
        def view():
            return None

        kwargs = jwt_verify_kwargs(view)

        assert kwargs["optional"] is True
        assert kwargs["refresh"] is True
        assert kwargs["locations"] == ["cookies"]
