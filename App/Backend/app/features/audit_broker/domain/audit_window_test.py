"""Tests for the audit window, broker key and token family (AT-310)."""

from datetime import UTC, datetime, timedelta

import pytest

from app.core.shared.exceptions import ValidationError
from app.features.audit_broker.domain import audit_window
from app.features.membership.auth.domain.token_blacklist_model import TokenBlacklist
from app.features.membership.organization.domain.app_setting_model import AppSetting


def test_window_is_closed_by_default(app):
    assert audit_window.is_window_open() is False
    assert audit_window.window_until() is None


def test_open_window_sets_end_and_closes_after_it(app):
    now = datetime.now(UTC)
    until = audit_window.open_window(30, now=now)
    assert until == now + timedelta(minutes=30)
    assert audit_window.is_window_open(now + timedelta(minutes=29))
    assert not audit_window.is_window_open(now + timedelta(minutes=31))


@pytest.mark.parametrize("minutes", [0, -5, audit_window.MAX_WINDOW_MINUTES + 1])
def test_open_window_rejects_out_of_range_lengths(app, minutes):
    with pytest.raises(ValidationError) as exc:
        audit_window.open_window(minutes)
    assert exc.value.error_code == "audit.window_invalid"


def test_close_window_closes_and_revokes_current_family(app):
    audit_window.open_window(30)
    family = audit_window.current_family_id()
    audit_window.close_window()
    assert not audit_window.is_window_open()
    assert TokenBlacklist.is_revoked("some-jti", family)
    assert audit_window.current_family_id() != family


def test_revoke_starts_a_new_family_and_keeps_window(app):
    audit_window.open_window(30)
    family = audit_window.current_family_id()
    audit_window.revoke_audit_tokens()
    assert TokenBlacklist.is_revoked("x", family)
    new_family = audit_window.current_family_id()
    assert new_family != family and not TokenBlacklist.is_revoked("x", new_family)
    assert audit_window.is_window_open()


def test_reopening_revokes_tokens_of_the_previous_window(app):
    audit_window.open_window(30)
    family = audit_window.current_family_id()
    audit_window.open_window(30)
    assert TokenBlacklist.is_revoked("x", family)


def test_broker_key_is_stored_only_as_hash_and_verified(app):
    key = audit_window.generate_broker_key()
    assert audit_window.is_well_formed_key(key)
    assert all(key not in setting.value for setting in AppSetting.query.all())
    assert audit_window.verify_broker_key(key)
    assert not audit_window.verify_broker_key(key + "x")
    assert not audit_window.verify_broker_key(None)


def test_no_key_installed_verifies_nothing(app):
    assert not audit_window.verify_broker_key("a" * 40)
    assert not audit_window.verify_broker_key("")


@pytest.mark.parametrize("key", ["short", "a" * 42, "a" * 42 + "!", "x" * 129, "a b" * 20])
def test_install_rejects_keys_not_shaped_like_token_urlsafe(app, key):
    with pytest.raises(ValidationError) as exc:
        audit_window.install_broker_key(key)
    assert exc.value.error_code == "audit.broker_key_format"


def test_installing_a_new_key_invalidates_the_old_one(app):
    old = audit_window.generate_broker_key()
    audit_window.install_broker_key("n" * 43)
    assert not audit_window.verify_broker_key(old)
    assert audit_window.verify_broker_key("n" * 43)


def test_failed_attempts_per_ip_revoke_tokens_but_keep_window(app):
    audit_window.open_window(30)
    family = audit_window.current_family_id()
    for _ in range(audit_window.MAX_FAILED_KEY_ATTEMPTS - 1):
        assert audit_window.register_failed_attempt("10.0.0.1") is False
    assert audit_window.register_failed_attempt("10.0.0.2") is False  # other IP, own counter
    assert audit_window.register_failed_attempt("10.0.0.1") is True
    assert audit_window.is_window_open()
    assert TokenBlacklist.is_revoked("x", family)
    assert audit_window.failed_attempts() == audit_window.MAX_FAILED_KEY_ATTEMPTS + 1


def test_failed_attempts_count_with_closed_window(app):
    for _ in range(audit_window.MAX_FAILED_KEY_ATTEMPTS - 1):
        audit_window.register_failed_attempt("10.0.0.3")
    assert audit_window.register_failed_attempt("10.0.0.3") is True


def test_enable_resets_failed_attempts(app):
    audit_window.register_failed_attempt("10.0.0.1")
    audit_window.open_window(10)
    assert audit_window.failed_attempts() == 0


def test_super_admin_needs_explicit_window_flag(app):
    audit_window.open_window(10)
    assert audit_window.super_admin_allowed() is False
    audit_window.open_window(10, allow_super_admin=True)
    assert audit_window.super_admin_allowed() is True
    audit_window.close_window()
    assert audit_window.super_admin_allowed() is False


def test_window_remaining(app):
    now = datetime.now(UTC)
    audit_window.open_window(10, now=now)
    assert audit_window.window_remaining(now + timedelta(minutes=4)) == timedelta(minutes=6)


def test_revoke_deletes_the_audit_customers_push_subscriptions(app):
    """A push subscription must not outlive the audit window (AT-310 re-review finding 3)."""
    from app import db
    from app.features.audit_broker.domain.audit_personas import CUSTOMER_PERSONA
    from app.features.audit_broker.domain.audit_provisioning import (
        provision_audit_accounts,
    )
    from app.features.audit_broker.domain.audit_test_utils import cleanup_audit_orgs
    from app.features.membership.customer_account.domain.models import CustomerAccount
    from app.features.membership.customer_account.domain.push_subscription_model import (
        PushSubscription,
    )

    provision_audit_accounts(seed=False)
    try:
        audit = CustomerAccount.query.filter_by(email=CUSTOMER_PERSONA.email).one()
        other = CustomerAccount(email="real@example.com")
        other.set_password("Pw-12345678!")
        db.session.add(other)
        db.session.flush()
        for account, endpoint in ((audit, "https://push.example/a"), (other, "https://push.example/b")):
            db.session.add(PushSubscription(customer_account_id=account.id, endpoint=endpoint, p256dh="k", auth="a"))
        db.session.commit()
        audit_window.revoke_audit_tokens()
        assert [s.endpoint for s in PushSubscription.query.all()] == ["https://push.example/b"]
    finally:
        cleanup_audit_orgs()


def test_failed_attempts_do_not_store_the_client_ip(app):
    """The counter key has no expiry, so it must not contain the address."""
    audit_window.register_failed_attempt("203.0.113.77")
    audit_window.register_failed_attempt("203.0.113.77")
    audit_window.register_failed_attempt("203.0.113.78")
    rows = AppSetting.query.filter(AppSetting.key.startswith(audit_window.FAILED_PREFIX)).all()
    assert sorted(row.value for row in rows) == ["1", "2"]
    assert not any("203.0.113" in row.key for row in rows)
