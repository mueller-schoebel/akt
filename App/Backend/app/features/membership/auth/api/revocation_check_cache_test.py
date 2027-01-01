"""The revocation lookup runs once per token and request, and never outlives the request."""

from contextlib import contextmanager
from datetime import UTC, datetime, timedelta

import pytest
from flask_jwt_extended import decode_token
from sqlalchemy import event

from app import db
from app.core.shared.utils.auth import check_if_token_revoked
from app.features.membership.auth.domain.auth_service import AuthService
from app.features.membership.auth.domain.token_blacklist_model import TokenBlacklist
from app.features.membership.auth.domain.token_family import revoke_family
from app.features.membership.auth.domain.user_model import User

PROFILE = "/api/auth/profile"


@pytest.fixture
def access_token(app, test_user):
    return AuthService.generate_tokens(db.session.get(User, test_user["id"]))["access_token"]


def _bearer(token):
    return {"Authorization": f"Bearer {token}"}


def _expiry():
    return datetime.now(UTC) + timedelta(hours=1)


@contextmanager
def _blacklist_lookups():
    """Collect the SELECTs on ``token_blacklist`` that run inside the block."""
    statements = []

    def record(_conn, _cursor, statement, *_args):
        if statement.startswith("SELECT") and "FROM token_blacklist" in statement:
            statements.append(statement)

    event.listen(db.engine, "after_cursor_execute", record)
    try:
        yield statements
    finally:
        event.remove(db.engine, "after_cursor_execute", record)


@pytest.mark.parametrize("method", ["get", "put"])
def test_one_lookup_per_request(client, access_token, method):
    with _blacklist_lookups() as lookups:
        response = getattr(client, method)(PROFILE, headers=_bearer(access_token), **({"json": {}} if method == "put" else {}))
    assert response.status_code == (200 if method == "get" else 400)
    assert len(lookups) == 1


@pytest.mark.parametrize("method", ["get", "put"])
def test_revoked_token_is_rejected_with_one_lookup(client, access_token, method):
    claims = decode_token(access_token)
    AuthService.revoke_token(jti=claims["jti"], token_type="access", expires_at=_expiry())
    with _blacklist_lookups() as lookups:
        response = getattr(client, method)(PROFILE, headers=_bearer(access_token))
    assert response.status_code == 401
    assert response.get_json()["error_code"] == "auth.token_revoked"
    assert len(lookups) == 1


def test_token_revoked_after_a_successful_request_is_rejected_next_time(client, access_token):
    assert client.get(PROFILE, headers=_bearer(access_token)).status_code == 200
    revoke_family(decode_token(access_token)["fid"], _expiry())
    response = client.get(PROFILE, headers=_bearer(access_token))
    assert response.status_code == 401
    assert response.get_json()["error_code"] == "auth.token_revoked"


def test_tokens_in_one_request_do_not_share_a_result(app, db_session):
    db.session.add(TokenBlacklist(jti="revoked-jti", token_type="access", expires_at=_expiry()))
    db.session.commit()
    revoke_family("revoked-family", _expiry())
    with app.test_request_context():
        assert not check_if_token_revoked({}, {"jti": "valid-jti"})
        assert check_if_token_revoked({}, {"jti": "revoked-jti"})
        assert check_if_token_revoked({}, {"jti": "valid-jti", "fid": "revoked-family"})
        assert not check_if_token_revoked({}, {"jti": "valid-jti"})
