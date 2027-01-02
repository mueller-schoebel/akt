"""Tests for the deletion of the files with full client IPs."""

import json
import logging
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from app.core.shared.utils.client_ip_log_purge import (
    CLIENT_IP_LOG_KEEP,
    purge_client_ip_logs,
)

NOW = datetime(2026, 12, 29, 13, 30, tzinfo=UTC)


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
