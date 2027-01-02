"""Tests for the client IP log (short-lived full IPs, masked elsewhere)."""

import logging
import stat
from datetime import UTC, datetime

import pytest

from app.core.shared.utils import client_ip_log
from app.core.shared.utils.client_ip_log import (
    ClientIpFileHandler,
    MaskClientIpFilter,
    SecurityEventFileHandler,
    mask_client_ip,
)

NOW = datetime(2026, 12, 29, 13, 30, tzinfo=UTC)


def _record(**extra) -> logging.LogRecord:
    record = logging.LogRecord("app", logging.WARNING, __file__, 1, "msg", (), None)
    record.__dict__.update(extra)
    return record


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("203.0.113.77", "203.0.113.0"),
        ("2001:db8:1:2::3", "2001:db8:1::"),
        ("::ffff:203.0.113.77", "203.0.113.0"),
        ("fe80::1%eth0", "fe80::"),
        ("not-an-ip", None),
        ("", None),
        (None, None),
    ],
)
def test_mask_client_ip(value, expected):
    assert mask_client_ip(value) == expected


def test_mask_filter_masks_a_copy_and_keeps_the_original():
    record = _record(client_ip="203.0.113.77", user_id="u1")

    masked = MaskClientIpFilter().filter(record)

    assert (masked.client_ip, masked.user_id) == ("203.0.113.0", "u1")
    assert record.client_ip == "203.0.113.77"


def test_mask_filter_leaves_records_without_client_ip_alone():
    record = _record()
    assert MaskClientIpFilter().filter(record) is record


def test_file_handler_writes_only_records_with_client_ip(tmp_path):
    handler = ClientIpFileHandler(tmp_path / "ips", now=lambda: NOW)
    handler.setFormatter(logging.Formatter("%(message)s"))
    logger = logging.Logger("client-ip-test")
    logger.addHandler(handler)

    logger.warning("with", extra={"client_ip": "203.0.113.77"})
    logger.warning("without")
    logger.warning("null", extra={"client_ip": None})

    [path] = (tmp_path / "ips").iterdir()
    assert path.name == "client-ip-2026-12-29T13.jsonl"
    assert path.read_text() == "with\n"
    assert stat.S_IMODE(path.stat().st_mode) == 0o600


def test_security_event_handler_writes_only_security_events_without_client_ip(tmp_path):
    """Together with ClientIpFileHandler every security event is in exactly one file."""
    handler = SecurityEventFileHandler(tmp_path, now=lambda: NOW)
    handler.setFormatter(logging.Formatter("%(event)s"))
    for extra in (
        {"event": "audit.admin_reauth_failed"},
        {"event": "config.trusted_proxies_unset", "client_ip": None},
        {"event": "auth.login_failed", "client_ip": "203.0.113.77"},
        {"event": "api.request"},
        {"event": "customer_claim.late"},
        {"event": None},
        {},
    ):
        handler.emit(_record(**extra))

    [path] = tmp_path.iterdir()
    assert path.name == "security-2026-12-29T13.jsonl"
    assert path.read_text() == "audit.admin_reauth_failed\nconfig.trusted_proxies_unset\n"
    assert stat.S_IMODE(path.stat().st_mode) == 0o600


def test_file_handler_stops_at_the_size_limit(tmp_path, monkeypatch):
    """Anyone can trigger these events without a login, so the volume must not fill the disk."""
    monkeypatch.setattr(client_ip_log, "MAX_FILE_BYTES", 5)
    handler = ClientIpFileHandler(tmp_path, now=lambda: NOW)
    handler.setFormatter(logging.Formatter("%(message)s"))
    for _ in range(3):
        handler.emit(_record(client_ip="203.0.113.77"))
    [path] = tmp_path.iterdir()
    assert path.read_text() == "msg\nmsg\n"


def test_with_a_collector_a_full_file_is_marked_and_keeps_room_for_logins(tmp_path, monkeypatch):
    """A flood of events without a rate limit must neither hide the gap nor push out logins."""
    monkeypatch.setattr(client_ip_log, "MAX_FILE_BYTES", 60)
    monkeypatch.setattr(client_ip_log, "RESERVED_BYTES", 100)
    handler = ClientIpFileHandler(tmp_path, now=lambda: NOW, for_collector=True)
    handler.setFormatter(logging.Formatter("%(event)s"))
    for event in ["jwt.token_missing"] * 9 + ["auth.login_failed"] * 9 + ["jwt.refresh_reuse"]:
        handler.emit(_record(client_ip="203.0.113.77", event=event))

    [path] = tmp_path.iterdir()
    lines = path.read_text().splitlines()
    assert lines[:5] == ["jwt.token_missing"] * 4 + ["audit.log_file_full"]
    assert lines[5:] == ["auth.login_failed"] * 4 + ["audit.log_file_full"]
