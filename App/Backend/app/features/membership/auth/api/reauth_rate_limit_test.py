"""Limiter predicate and verifier share one parsing rule for ``current_password`` (#868 review finding 5)."""

import pytest

from app.core.shared.exceptions import InvalidTypeError
from app.features.membership.auth.api.reauth_rate_limit import (
    carries_no_current_password,
    submitted_current_password,
)


@pytest.mark.parametrize(
    ("kwargs", "expected"),
    [
        ({"json": {"current_password": "Secret123!"}}, "Secret123!"),
        ({"json": {"current_password": ""}}, None),
        ({"json": {"current_password": None}}, None),
        ({"json": {"password": "x"}}, None),
        ({"json": ["current_password"]}, None),
        ({"data": '{"current_password": "Secret123!"}', "content_type": "text/plain"}, None),
        ({"data": "not json", "content_type": "application/json"}, None),
    ],
)
def test_submitted_current_password(app, kwargs, expected):
    with app.test_request_context("/", method="POST", **kwargs):
        assert submitted_current_password() == expected
        assert carries_no_current_password() is (expected is None)


@pytest.mark.parametrize("value", [123, ["Secret123!"], {"x": 1}, True])
def test_non_string_value_is_rejected_by_the_verifier_and_counted_by_the_limiter(app, value):
    with app.test_request_context("/", method="POST", json={"current_password": value}):
        with pytest.raises(InvalidTypeError) as exc:
            submitted_current_password()
        assert exc.value.error_code == "auth.reauth_invalid"
        assert carries_no_current_password() is False


class TestIsWrongReauth:
    """Only a 403 ``auth.reauth_invalid`` drains the 15-minute budget (#991 review)."""

    @pytest.mark.parametrize(
        ("status", "body", "expected"),
        [
            (403, {"error_code": "auth.reauth_invalid"}, True),
            (403, {"error_code": "auth.admin_required"}, False),
            (400, {"error_code": "auth.reauth_required"}, False),
            (200, {"message": "ok"}, False),
        ],
    )
    def test_cases(self, app, status, body, expected):
        from flask import jsonify

        from app.features.membership.auth.api.reauth_rate_limit import is_wrong_reauth

        with app.test_request_context():
            response = jsonify(body)
            response.status_code = status
            assert is_wrong_reauth(response) is expected

    def test_non_json_403_is_not_counted(self, app):
        from flask import Response

        from app.features.membership.auth.api.reauth_rate_limit import is_wrong_reauth

        with app.test_request_context():
            assert is_wrong_reauth(Response("forbidden", status=403)) is False
