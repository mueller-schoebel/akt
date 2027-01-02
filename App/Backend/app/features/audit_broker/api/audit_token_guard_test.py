"""Tests for the audit-token request guard (AT-310 review findings 1 and 2)."""

import pytest

from app.features.membership.auth.domain.user_model import User
from app.features.membership.organization.domain.organization_model import Organization


def _bearer(token):
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.parametrize(
    ("method", "url", "body"),
    [
        ("put", "/api/auth/profile", {"password": "New-Password-123!"}),
        ("put", "/api/auth/profile", {"email": "me@evil.example"}),
        ("post", "/api/auth/users", {"username": "x", "email": "x@x.example.com", "password": "Pw-123456!"}),
    ],
)
def test_organisator_token_cannot_change_credentials_or_create_users(client, get_token, method, url, body):
    resp = getattr(client, method)(url, json=body, headers=_bearer(get_token()))
    assert resp.status_code == 403 and resp.get_json()["error_code"] == "audit.action_forbidden"


def test_organisator_token_cannot_reset_or_edit_users(client, get_token):
    helper = User.query.filter_by(username="audit-helfer").first()
    token = get_token()
    for method, url, body in (
        ("post", f"/api/auth/users/{helper.id}/reset-password", {"new_password": "Pw-12345678!"}),
        ("put", f"/api/auth/users/{helper.id}", {"role": "admin"}),
        ("put", f"/api/auth/users/{helper.id}/permissions", {"features": ["users"]}),
    ):
        resp = getattr(client, method)(url, json=body, headers=_bearer(token))
        assert resp.status_code == 403, url


def test_organisator_token_still_reads(client, get_token):
    assert client.get("/api/auth/profile", headers=_bearer(get_token())).status_code == 200


@pytest.mark.parametrize(
    ("method", "url", "body"),
    [
        ("post", "/api/admin/organizations", {"name": "X", "slug": "x-org", "admin_username": "a", "admin_email": "a@x.example.com"}),
        ("put", "/api/admin/settings/demo-feature", {"enabled": False}),
        ("post", "/api/platform/clamav/restart", {}),
    ],
)
def test_super_admin_token_cannot_write_globally(client, get_token, method, url, body):
    resp = getattr(client, method)(url, json=body, headers=_bearer(get_token("super-admin", None)))
    assert resp.status_code == 403 and resp.get_json()["error_code"] == "audit.action_forbidden"
    assert Organization.query.filter_by(slug="x-org").first() is None


def test_super_admin_token_writes_only_audit_orgs(client, get_token):
    token = get_token("super-admin", None)
    assert client.get("/api/admin/organizations", headers=_bearer(token)).status_code == 200
    audit_org = Organization.query.filter_by(slug="audit-org-a").one()
    other = Organization(name="Real", slug="real-org")
    from app import db

    db.session.add(other)
    db.session.commit()
    ok = client.put(f"/api/admin/organizations/{audit_org.id}/pwa-enabled", json={"enabled": True}, headers=_bearer(token))
    assert ok.status_code == 200
    refused = client.put(f"/api/admin/organizations/{other.id}/pwa-enabled", json={"enabled": True}, headers=_bearer(token))
    assert refused.status_code == 403


def test_normal_tokens_are_not_affected(client, admin_auth_headers):
    resp = client.put(
        "/api/auth/profile",
        json={"email": "new-admin@example.com", "current_password": "AdminPass123!"},
        headers=admin_auth_headers,
    )
    assert resp.status_code == 200, resp.get_json()


# --- Token-extraction bypasses (AT-310 re-review finding 1) -----------------
# The guard must see the token exactly where flask-jwt-extended finds it.


@pytest.mark.parametrize(
    "header",
    ["Basic x, Bearer {tok}", "Bearer\t{tok}", "Bearer  {tok}", " Bearer {tok}", "Bearer {tok},"],
)
def test_header_variants_are_still_guarded(client, get_token, header):
    token = get_token()
    resp = client.put(
        "/api/auth/profile",
        json={"email": "me@evil.example"},
        headers={"Authorization": header.format(tok=token)},
    )
    assert resp.status_code in (401, 403), resp.get_json()
    assert User.query.filter_by(email="me@evil.example").first() is None


def test_access_cookie_with_csrf_is_still_guarded(app, client, get_token):
    from flask_jwt_extended import decode_token

    token = get_token("super-admin", None)
    with app.app_context():
        csrf = decode_token(token)["csrf"]
    client.set_cookie(app.config["JWT_ACCESS_COOKIE_NAME"], token)
    resp = client.post(
        "/api/admin/organizations",
        json={"name": "X", "slug": "x-org", "admin_username": "a", "admin_email": "a@x.example.com"},
        headers={app.config["JWT_ACCESS_CSRF_HEADER_NAME"]: csrf},
    )
    assert resp.status_code == 403 and resp.get_json()["error_code"] == "audit.action_forbidden"
    assert Organization.query.filter_by(slug="x-org").first() is None


def test_unverifiable_audit_token_fails_closed(app, client, get_token):
    """A cookie audit token without CSRF header is rejected, never let through."""
    token = get_token()
    client.set_cookie(app.config["JWT_ACCESS_COOKIE_NAME"], token)
    resp = client.put("/api/auth/profile", json={"email": "me@evil.example"})
    assert resp.status_code in (401, 403)
    assert User.query.filter_by(email="me@evil.example").first() is None


def test_normal_cookie_requests_without_token_still_pass(client):
    """A stale non-audit cookie must not break public writes such as login."""
    client.set_cookie("access_token_cookie", "not-a-jwt")
    resp = client.post("/api/auth/login", json={"username": "nobody", "password": "x"})
    assert resp.status_code == 401
    assert resp.get_json()["error_code"] == "auth.invalid_credentials"


# --- Push subscriptions (AT-310 re-review finding 3) ------------------------


def test_customer_token_cannot_subscribe_to_push(client, get_token):
    from app.features.membership.customer_account.domain.push_subscription_model import (
        PushSubscription,
    )

    resp = client.post(
        "/api/public/customer-portal/account/push/subscribe",
        json={"endpoint": "https://push.example/x", "keys": {"p256dh": "a", "auth": "b"}},
        headers=_bearer(get_token("kunde", None)),
    )
    assert resp.status_code == 403 and resp.get_json()["error_code"] == "audit.action_forbidden"
    assert PushSubscription.query.count() == 0
