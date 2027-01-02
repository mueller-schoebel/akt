"""Tests for the client IP log (short-lived full IPs, masked elsewhere)."""

import json
import logging
import stat
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from app.core.shared.utils import client_ip_log
from app.core.shared.utils.client_ip_log import (
    CLIENT_IP_LOG_KEEP,
    ClientIpFileHandler,
    MaskClientIpFilter,
    SecurityEventFileHandler,
    mask_client_ip,
    purge_client_ip_logs,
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


@pytest.mark.parametrize("prefix", ["client-ip", "security"])
def test_purge_deletes_by_the_hour_in_the_name_and_keeps_other_files(tmp_path, prefix):
    def touch(age: timedelta):
        path = tmp_path / f"{prefix}-{NOW - age:%Y-%m-%dT%H}.jsonl"
        path.write_text(json.dumps({"client_ip": "203.0.113.77"}))
        return path

    # Freshly written files: the mtime must not matter.
    expired = touch(CLIENT_IP_LOG_KEEP)
    kept = touch(CLIENT_IP_LOG_KEEP - timedelta(hours=1))
    foreign = tmp_path / f"{prefix}-notes.jsonl"
    foreign.write_text("x")

    assert purge_client_ip_logs(tmp_path, now=NOW) == 1
    assert not expired.exists()
    assert kept.exists() and foreign.exists()


def test_purge_continues_after_a_file_that_cannot_be_deleted(tmp_path, monkeypatch, caplog):
    names = [f"client-ip-{NOW - timedelta(days=day):%Y-%m-%dT%H}.jsonl" for day in (7, 8, 9)]
    for name in names:
        (tmp_path / name).touch()
    unlink = Path.unlink

    def failing_unlink(path, missing_ok=False):
        if path.name == names[1]:
            raise PermissionError("read-only")
        unlink(path, missing_ok=missing_ok)

    monkeypatch.setattr(Path, "unlink", failing_unlink)

    assert purge_client_ip_logs(tmp_path, now=NOW) == 2
    assert [path.name for path in tmp_path.iterdir()] == [names[1]]
    [record] = [r for r in caplog.records if r.levelno == logging.ERROR]
    assert names[1] in record.getMessage()


def test_purge_without_directory_is_a_no_op(tmp_path):
    assert purge_client_ip_logs(tmp_path / "missing", now=NOW) == 0


def test_keep_time_leaves_room_below_seven_days():
    """The first line of a file is as old as its hour; the job runs hourly."""
    assert CLIENT_IP_LOG_KEEP + timedelta(hours=2) < timedelta(days=7)
