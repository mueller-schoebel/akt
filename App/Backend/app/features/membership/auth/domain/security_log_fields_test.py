"""Shared security log fields and the safe emitter (#1069)."""

from unittest import mock

import pytest

from app.features.membership.auth.domain.security_log_fields import (
    client_ip,
    emit_safely,
    principal_type_of,
    safe_slug,
)


@pytest.mark.parametrize(
    ("claims", "expected"),
    [
        ({"principal_type": "customer_account"}, "customer_account"),
        ({"organization_id": "org-1", "role": "admin"}, "user"),
        ({}, "super_admin"),
    ],
)
def test_principal_type_never_reports_the_old_admin_value(claims, expected):
    assert principal_type_of(claims) == expected
    assert principal_type_of(claims) != "admin"


@pytest.mark.parametrize(
    ("remote_addr", "expected"),
    [
        ("203.0.113.9", "203.0.113.9"),
        ("2001:DB8::1", "2001:db8::1"),
        ("1.2.3.4\n{\"event\": \"forged\"}", None),
        ("1.2.3.4, 5.6.7.8", None),
        ("not-an-ip", None),
    ],
)
def test_client_ip_accepts_only_ip_addresses(app, remote_addr, expected):
    """A forged value passed on by a misconfigured proxy never reaches the log line."""
    with app.test_request_context(environ_base={"REMOTE_ADDR": remote_addr}):
        assert client_ip() == expected


def test_client_ip_outside_request_is_none(app):
    with app.app_context():
        assert client_ip() is None


def test_emit_safely_logs_the_failure_instead_of_raising(app, caplog):
    def broken():
        raise RuntimeError("boom")

    with app.app_context(), caplog.at_level("ERROR"):
        emit_safely(broken, "test.event")

    [record] = [r for r in caplog.records if getattr(r, "failed_event", None) == "test.event"]
    assert record.exc_info is not None


def test_emit_safely_survives_a_broken_logger(app):
    def broken():
        raise RuntimeError("boom")

    with app.app_context(), mock.patch.object(app.logger, "exception", side_effect=RuntimeError("logger down")):
        emit_safely(broken, "test.event")  # must not raise


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("verein-x", "verein-x"),
        ("Org_2026", "Org_2026"),
        ("a" * 200, "a" * 200),
        ("a" * 201, None),
        ("evil\n{\"event\": \"forged\"}", None),
        ("-leading-dash", None),
        ("", None),
        (None, None),
        (42, None),
    ],
)
def test_safe_slug_logs_only_slug_shaped_values(value, expected):
    assert safe_slug(value) == expected
