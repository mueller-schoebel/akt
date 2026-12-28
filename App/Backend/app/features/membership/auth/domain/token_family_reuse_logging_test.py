"""``jwt.refresh_*`` events carry principal type and client IP (#1069, SD-03)."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from flask_jwt_extended import decode_token

from app import db
from app.features.membership.auth.domain.auth_service import AuthService
from app.features.membership.auth.domain.token_blacklist_model import TokenBlacklist
from app.features.membership.auth.domain.token_family import handle_refresh_reuse
from app.features.membership.customer_account.domain.services import (
    CustomerAccountService,
)

CLIENT_IP = "203.0.113.7"

PRINCIPAL_CLAIMS = {
    "user": {"organization_id": str(uuid.uuid4()), "username": "secretname"},
    "super_admin": {"username": "secretroot"},
    "customer_account": {"principal_type": "customer_account"},
}


def _revoked_refresh(age_seconds):
    """Store a revoked refresh row ``age_seconds`` old; return claims presenting it."""
    jti, fid = str(uuid.uuid4()), str(uuid.uuid4())
    db.session.add(
        TokenBlacklist(
            jti=jti,
            token_type="refresh",
            family_id=fid,
            revoked_at=datetime.now(UTC) - timedelta(seconds=age_seconds),
            expires_at=datetime.now(UTC) + timedelta(days=1),
        )
    )
    db.session.commit()
    return {"jti": jti, "fid": fid, "type": "refresh", "sub": "42"}


def _events(caplog, event):
    return [r for r in caplog.records if getattr(r, "event", None) == event]


@pytest.mark.parametrize("principal_type", list(PRINCIPAL_CLAIMS))
def test_reuse_logs_principal_type_and_client_ip(app, caplog, principal_type):
    with app.test_request_context(environ_base={"REMOTE_ADDR": CLIENT_IP}):
        claims = {**_revoked_refresh(age_seconds=600), **PRINCIPAL_CLAIMS[principal_type]}
        with caplog.at_level("INFO"):
            assert handle_refresh_reuse(claims) is False

    [record] = _events(caplog, "jwt.refresh_reuse")
    assert record.principal_type == principal_type
    assert record.principal_type != "admin"  # #1069 split the old "admin" value into user/super_admin
    assert record.client_ip == CLIENT_IP
    assert record.family_id == claims["fid"]
    assert "secretname" not in str(record.__dict__)
    assert "secretroot" not in str(record.__dict__)


def test_race_and_blocked_events_carry_the_same_fields(app, caplog):
    with app.test_request_context(environ_base={"REMOTE_ADDR": CLIENT_IP}):
        race_claims = {**_revoked_refresh(age_seconds=0), **PRINCIPAL_CLAIMS["user"]}
        late_claims = {**_revoked_refresh(age_seconds=600), **PRINCIPAL_CLAIMS["super_admin"]}
        with caplog.at_level("INFO"):
            assert handle_refresh_reuse(race_claims) is True
            handle_refresh_reuse(late_claims)
            handle_refresh_reuse(late_claims)  # family already revoked -> blocked

    [race] = _events(caplog, "jwt.refresh_race")
    [blocked] = _events(caplog, "jwt.refresh_reuse_blocked")
    assert (race.principal_type, race.client_ip) == ("user", CLIENT_IP)
    assert (blocked.principal_type, blocked.client_ip) == ("super_admin", CLIENT_IP)


def test_revoked_customer_token_in_admin_cookie_logs_the_same_fields(app, client, caplog):
    """Legacy path (jwt_error_handlers): a customer refresh token in the admin cookie, already revoked."""
    with app.app_context():
        account = CustomerAccountService.register(email="cookie.mixup@example.com", password="SecurePass123!")
        refresh = AuthService.generate_tokens(account)["refresh_token"]
        claims = decode_token(refresh)
        AuthService.revoke_token(
            jti=claims["jti"],
            token_type="refresh",
            expires_at=datetime.fromtimestamp(claims["exp"], tz=UTC),
            customer_account_id=account.id,
            family_id=claims["fid"],
        )
    client.set_cookie("refresh_token_cookie", refresh, path="/api/auth")

    with caplog.at_level("WARNING"):
        response = client.post(
            "/api/auth/refresh",
            headers={"X-CSRF-TOKEN": claims["csrf"]},
            environ_base={"REMOTE_ADDR": CLIENT_IP},
        )

    assert response.status_code == 401
    assert response.get_json()["error_code"] == "auth.token_revoked"
    [record] = _events(caplog, "jwt.refresh_reuse")
    assert record.principal_type == "customer_account"
    assert record.family_id == claims["fid"]
    assert record.client_ip == CLIENT_IP
    assert "cookie.mixup@example.com" not in str(record.__dict__)

