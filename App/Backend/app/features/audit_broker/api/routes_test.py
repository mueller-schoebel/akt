"""Security tests for the audit token broker endpoints (AT-310)."""

from datetime import UTC, datetime

import pytest
from flask import Flask
from flask_jwt_extended import decode_token

from app import db
from app.features.audit_broker.api.routes import (
    BROKER_KEY_HEADER,
    register_audit_broker,
)
from app.features.audit_broker.domain import audit_window
from app.features.audit_broker.domain.audit_test_utils import (
    patch_marker,
)
from app.features.membership.auth.domain.token_version import (
    VERSION_CLAIM,
    revoke_principal_tokens,
)
from app.features.membership.auth.domain.user_model import User

TOKEN_URL = "/api/audit/token"
REVOKE_URL = "/api/audit/revoke"


def _token(client, key, persona="organisator", org_slug="audit-org-a"):
    return client.post(
        TOKEN_URL, json={"persona": persona, "org_slug": org_slug}, headers={BROKER_KEY_HEADER: key}
    )


def test_issues_short_lived_access_token_only(client, broker):
    resp = _token(client, broker)
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["org_slug"] == "audit-org-a"
    assert set(body) == {"access_token", "token_type", "expires_in", "persona", "org_slug"}
    assert body["expires_in"] <= 15 * 60
    assert "Set-Cookie" not in resp.headers
    claims = decode_token(body["access_token"])
    assert claims["audit"] is True and claims["role"] == "admin" and claims["type"] == "access"
    assert claims["exp"] - datetime.now(UTC).timestamp() <= 15 * 60
    assert claims["fid"] == audit_window.current_family_id()


def test_token_authenticates_against_the_api(client, broker):
    token = _token(client, broker).get_json()["access_token"]
    profile = client.get("/api/auth/profile", headers={"Authorization": f"Bearer {token}"})
    assert profile.status_code == 200


def test_logout_with_audit_token_revokes_only_that_token(client, broker):
    """#847 review 1: all audit tokens share one ``fid``; logout must not kill the whole window."""
    first = _token(client, broker).get_json()["access_token"]
    other = _token(client, broker, persona="helfer", org_slug="audit-org-b").get_json()["access_token"]
    assert decode_token(first)["fid"] == decode_token(other)["fid"]

    assert client.post("/api/auth/logout", headers={"Authorization": f"Bearer {first}"}).status_code == 200

    revoked = client.get("/api/auth/profile", headers={"Authorization": f"Bearer {first}"})
    assert revoked.status_code == 401 and revoked.get_json()["error_code"] == "auth.token_revoked"
    assert client.get("/api/auth/profile", headers={"Authorization": f"Bearer {other}"}).status_code == 200
    later = _token(client, broker).get_json()["access_token"]
    assert client.get("/api/auth/profile", headers={"Authorization": f"Bearer {later}"}).status_code == 200


def test_token_carries_token_version_and_is_revoked_by_a_bump(client, broker):
    """AT-310 x AT-348: a broker token is revoked like a login token when token_version moves."""
    token = _token(client, broker).get_json()["access_token"]
    claims = decode_token(token)
    user = db.session.get(User, int(claims["sub"]))
    assert claims[VERSION_CLAIM] == (user.token_version or 0)
    revoke_principal_tokens(user)
    db.session.commit()
    profile = client.get("/api/auth/profile", headers={"Authorization": f"Bearer {token}"})
    assert profile.status_code == 401
    assert profile.get_json()["error_code"] == "auth.token_revoked"

@pytest.mark.parametrize(
    ("persona", "org_slug"),
    [("helfer", "audit-org-b"), ("super-admin", None), ("kunde", None)],
)
def test_every_persona_can_get_a_token(client, broker, persona, org_slug):
    assert _token(client, broker, persona, org_slug).status_code == 200


@pytest.mark.parametrize(
    ("persona", "url"),
    [("super-admin", "/api/auth/profile"), ("kunde", "/api/public/customer-portal/account/organizations")],
)
def test_global_persona_tokens_work_on_their_api(client, broker, persona, url):
    token = _token(client, broker, persona, None).get_json()["access_token"]
    assert client.get(url, headers={"Authorization": f"Bearer {token}"}).status_code == 200


def test_revoke_invalidates_issued_tokens(client, broker):
    token = _token(client, broker).get_json()["access_token"]
    assert client.post(REVOKE_URL, headers={BROKER_KEY_HEADER: broker}).status_code == 200
    profile = client.get("/api/auth/profile", headers={"Authorization": f"Bearer {token}"})
    assert profile.status_code == 401
    assert _token(client, broker).status_code == 200  # window still open, new family


def test_disable_invalidates_tokens_and_refuses_new_ones(client, broker):
    token = _token(client, broker).get_json()["access_token"]
    audit_window.close_window()
    profile = client.get("/api/auth/profile", headers={"Authorization": f"Bearer {token}"})
    assert profile.status_code == 401
    resp = _token(client, broker)
    assert resp.status_code == 403 and resp.get_json()["error_code"] == "audit.window_closed"


def test_revoke_works_with_closed_window(client, broker):
    audit_window.close_window()
    assert client.post(REVOKE_URL, headers={BROKER_KEY_HEADER: broker}).status_code == 200


@pytest.mark.parametrize("key", [None, "", "wrong-key-" + "x" * 40])
def test_wrong_or_missing_key_is_refused(client, broker, key):
    headers = {BROKER_KEY_HEADER: key} if key is not None else {}
    for url in (TOKEN_URL, REVOKE_URL):
        resp = client.post(url, json={"persona": "organisator", "org_slug": "audit-org-a"}, headers=headers)
        assert resp.status_code == 401 and resp.get_json()["error_code"] == "audit.broker_key_invalid"


def test_well_formed_wrong_keys_revoke_tokens_but_keep_window(client, broker):
    token = _token(client, broker).get_json()["access_token"]
    for _ in range(audit_window.MAX_FAILED_KEY_ATTEMPTS):
        _token(client, "w" * 43)
    assert client.get("/api/auth/profile", headers={"Authorization": f"Bearer {token}"}).status_code == 401
    assert _token(client, broker).status_code == 200


def test_missing_or_malformed_keys_do_not_count(client, broker):
    for _ in range(audit_window.MAX_FAILED_KEY_ATTEMPTS + 2):
        client.post(TOKEN_URL, json={})
        _token(client, "short")
    assert audit_window.failed_attempts() == 0


def test_super_admin_needs_allow_flag(client, broker):
    audit_window.open_window(30)
    resp = _token(client, broker, "super-admin", None)
    assert resp.status_code == 403 and resp.get_json()["error_code"] == "audit.super_admin_not_allowed"


def test_token_never_outlives_the_window(client, broker):
    from datetime import timedelta

    audit_window.open_window(1)
    claims = decode_token(_token(client, broker).get_json()["access_token"])
    assert claims["exp"] <= (audit_window.window_until() + timedelta(seconds=1)).timestamp()


@pytest.mark.parametrize("body", [[1, 2], "x", {"persona": ["organisator"]}, {"persona": "helfer", "org_slug": 5}])
def test_malformed_bodies_are_refused(client, broker, body):
    resp = client.post(TOKEN_URL, json=body, headers={BROKER_KEY_HEADER: broker})
    assert resp.status_code == 400 and resp.get_json()["error_code"] == "audit.persona_invalid"


def test_refused_without_test_database_marker(client, broker, monkeypatch):
    patch_marker(monkeypatch, None)
    resp = _token(client, broker)
    assert resp.status_code == 404 and resp.get_json()["error_code"] == "audit.broker_unavailable"


def test_refused_with_other_marker(client, broker, monkeypatch):
    patch_marker(monkeypatch, "anonymize-staging")
    assert _token(client, broker).status_code == 404


def test_refused_when_disabled_by_config(app, client, broker):
    app.config["AUDIT_BROKER_ENABLED"] = False
    try:
        assert _token(client, broker).status_code == 404
    finally:
        app.config["AUDIT_BROKER_ENABLED"] = True


@pytest.mark.parametrize(
    ("persona", "org_slug"),
    [("spender", "audit-org-a"), ("organisator", "some-real-org"), ("helfer", None), (None, None)],
)
def test_only_audit_personas_in_audit_orgs(client, broker, persona, org_slug):
    resp = _token(client, broker, persona, org_slug)
    assert resp.status_code == 400 and resp.get_json()["error_code"] == "audit.persona_invalid"


def test_unprovisioned_account_is_refused(client, broker):
    from app import db
    from app.features.membership.super_admin.domain.super_admin_model import SuperAdmin

    SuperAdmin.query.delete()
    db.session.commit()
    resp = _token(client, broker, "super-admin", None)
    assert resp.status_code == 404 and resp.get_json()["error_code"] == "audit.account_not_provisioned"


@pytest.mark.parametrize(("enabled", "registered"), [(False, False), (True, True)])
def test_routes_are_registered_only_when_enabled(enabled, registered):
    bare = Flask("audit-broker-registration")
    bare.config["AUDIT_BROKER_ENABLED"] = enabled
    register_audit_broker(bare)
    rules = {rule.rule for rule in bare.url_map.iter_rules()}
    assert (TOKEN_URL in rules) is registered and (REVOKE_URL in rules) is registered


def test_production_config_defaults_to_disabled(monkeypatch):
    import importlib

    from app.core.config import auth_session_settings

    monkeypatch.delenv("AUDIT_BROKER_ENABLED", raising=False)
    try:
        assert importlib.reload(auth_session_settings).AuditBrokerSettings.AUDIT_BROKER_ENABLED is False
        monkeypatch.setenv("AUDIT_BROKER_ENABLED", "true")
        assert importlib.reload(auth_session_settings).AuditBrokerSettings.AUDIT_BROKER_ENABLED is True
    finally:
        monkeypatch.delenv("AUDIT_BROKER_ENABLED", raising=False)
        importlib.reload(auth_session_settings)
