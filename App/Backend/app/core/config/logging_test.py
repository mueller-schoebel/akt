"""Tests for structured logging configuration (app/core/config/logging.py)."""

import io
import json
import logging

import pytest
from flask import Flask, g
from pythonjsonlogger.json import JsonFormatter

from app.core.config.constants import LOG_EVENT_API_REQUEST, RETENTION_AUDIT_LOGGER
from app.core.config.logging import RequestContextFilter, configure_logging


def _build_test_app(log_format: str) -> Flask:
    """Build a minimal Flask app with structured logging configured.

    Deliberately independent of the shared session-scoped `app` fixture
    (which reads `LOG_FORMAT` from the environment) so these tests aren't
    sensitive to whatever a developer's shell happens to export.
    """
    app = Flask(__name__)
    app.config["LOG_LEVEL"] = "INFO"
    app.config["LOG_FORMAT"] = log_format
    configure_logging(app, "testing")
    return app


def _make_record(msg: str = "test message", **extra) -> logging.LogRecord:
    record = logging.LogRecord(
        name="app.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg=msg,
        args=(),
        exc_info=None,
    )
    for key, value in extra.items():
        setattr(record, key, value)
    return record


def test_configure_logging_json_format_uses_json_formatter():
    """LOG_FORMAT=json (the non-development default) wires up JsonFormatter."""
    app = _build_test_app("json")
    handler = app.logger.handlers[0]
    assert isinstance(handler.formatter, JsonFormatter)


def test_configure_logging_console_format_uses_plain_formatter():
    """LOG_FORMAT=console (the local-dev default) wires up plain-text output."""
    app = _build_test_app("console")
    handler = app.logger.handlers[0]
    assert not isinstance(handler.formatter, JsonFormatter)


def test_json_formatter_output_is_valid_json_with_expected_fields():
    """A formatted record serializes to JSON with core + extra fields merged."""
    app = _build_test_app("json")
    handler = app.logger.handlers[0]
    record = _make_record(
        "something happened", event="test.event", error_code="test_error"
    )

    data = json.loads(handler.format(record))

    assert data["message"] == "something happened"
    assert data["level"] == "INFO"
    assert data["logger"] == "app.test"
    assert data["service"] == "tombola-backend"
    assert data["environment"] == "testing"
    assert data["event"] == "test.event"
    assert data["error_code"] == "test_error"
    assert "timestamp" in data


def test_request_context_filter_outside_request_context():
    """Outside a request (startup logs, APScheduler jobs) fields are None."""
    record = _make_record()
    RequestContextFilter().filter(record)
    assert record.request_id is None
    assert record.method is None
    assert record.path is None
    assert record.user_id is None
    assert record.organization_id is None


def test_request_context_filter_inside_request_context():
    """Inside a request, request_id/method/path are populated from g/request."""
    app = _build_test_app("json")
    with app.test_request_context("/api/health"):
        g.request_id = "abc-123"
        record = _make_record()
        RequestContextFilter().filter(record)
        assert record.request_id == "abc-123"
        assert record.method == "GET"
        assert record.path == "/api/health"
        # No JWT was verified in this bare request context.
        assert record.user_id is None
        assert record.organization_id is None


def test_request_logging_hooks_generate_and_echo_request_id(client):
    """A request without an incoming X-Request-ID gets one generated and echoed back."""
    response = client.get("/health")
    assert response.headers.get("X-Request-ID")


def test_request_logging_hooks_propagate_incoming_request_id(client):
    """An incoming X-Request-ID is forwarded unchanged in the response."""
    response = client.get("/health", headers={"X-Request-ID": "client-generated-id"})
    assert response.headers["X-Request-ID"] == "client-generated-id"


def test_after_request_logs_structured_api_request_event(app, client):
    """Every request emits one `api.request` log event with status/duration."""
    records: list[logging.LogRecord] = []

    class _CollectHandler(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            records.append(record)

    collector = _CollectHandler()
    app.logger.addHandler(collector)
    try:
        client.get("/health")
    finally:
        app.logger.removeHandler(collector)

    api_request_records = [
        r for r in records if getattr(r, "event", None) == LOG_EVENT_API_REQUEST
    ]
    assert api_request_records
    assert api_request_records[-1].status_code == 200
    assert api_request_records[-1].duration_ms is not None


@pytest.fixture
def retention_logger():
    """Restore the process-global ``retention.audit`` logger after the test."""
    logger = logging.getLogger(RETENTION_AUDIT_LOGGER)
    handlers, level, propagate = logger.handlers[:], logger.level, logger.propagate
    yield logger
    logger.handlers, logger.level, logger.propagate = handlers, level, propagate


def test_retention_audit_info_line_reaches_json_log(retention_logger):
    """SD-20 (#1069): INFO from `retention.audit` is written as one JSON line with its ids."""
    _build_test_app("json")
    stream = io.StringIO()
    [handler] = retention_logger.handlers
    handler.setStream(stream)

    retention_logger.info("retention applied", extra={"organization_id": "org-1", "customers_deleted": 3})

    data = json.loads(stream.getvalue().strip())
    assert data["logger"] == RETENTION_AUDIT_LOGGER
    assert data["level"] == "INFO"
    assert data["message"] == "retention applied"
    assert data["service"] == "tombola-backend"
    assert data["organization_id"] == "org-1"
    assert data["customers_deleted"] == 3
    assert retention_logger.propagate is False


def test_reconfiguring_does_not_duplicate_retention_handlers(retention_logger):
    """Every create_app() replaces the handler instead of stacking one more."""
    _build_test_app("json")
    _build_test_app("json")
    assert len(retention_logger.handlers) == 1


def test_explicit_organization_id_survives_request_context_filter(app):
    """A login or super-admin event names an organization the request JWT does not carry (#1069)."""
    with app.test_request_context("/api/auth/login"):
        record = _make_record(organization_id="org-explicit")
        RequestContextFilter().filter(record)
    assert record.organization_id == "org-explicit"
    assert record.user_id is None


def test_request_context_filter_is_stable_over_several_handlers(app):
    """One record passes the filter once per handler (app handler, test capture): same result each time."""
    with app.test_request_context("/api/auth/login"):
        explicit = _make_record(organization_id="org-explicit")
        plain = _make_record()
        for _ in range(3):
            RequestContextFilter().filter(explicit)
            RequestContextFilter().filter(plain)
    assert explicit.organization_id == "org-explicit"
    assert plain.organization_id is None
    assert plain.user_id is None
    assert plain.path == "/api/auth/login"


def _log_with_client_ip(tmp_path, client_ip_log_dir) -> tuple[Flask, dict]:
    """Log one event with a client IP; return the app and the line of the main stream."""
    app = Flask(__name__)
    app.config.update(LOG_LEVEL="INFO", LOG_FORMAT="json", CLIENT_IP_LOG_DIR=str(client_ip_log_dir))
    configure_logging(app, "testing")
    stream = io.StringIO()
    main = next(h for h in app.logger.handlers if type(h) is logging.StreamHandler)
    main.setStream(stream)
    app.logger.warning("failed", extra={"event": "x", "client_ip": "203.0.113.77", "user_id": "u1"})
    return app, json.loads(stream.getvalue().splitlines()[-1])


def test_main_stream_has_the_masked_ip_and_the_file_the_full_one(tmp_path):
    directory = tmp_path / "ips"
    _app, line = _log_with_client_ip(tmp_path, directory)

    assert (line["client_ip"], line["user_id"]) == ("203.0.113.0", "u1")
    [path] = directory.iterdir()
    full = json.loads(path.read_text())
    assert (full["client_ip"], full["user_id"]) == ("203.0.113.77", "u1")


def test_without_directory_only_the_masked_ip_is_logged(tmp_path):
    app, line = _log_with_client_ip(tmp_path, "")
    assert line["client_ip"] == "203.0.113.0"
    assert len(app.logger.handlers) == 1


@pytest.mark.parametrize(("enabled", "expected"), [(True, ["security"]), (False, [])])
def test_security_event_files_are_opt_in(tmp_path, enabled, expected):
    app = Flask(__name__)
    app.config.update(LOG_FORMAT="json", CLIENT_IP_LOG_DIR=str(tmp_path), SECURITY_EVENT_LOG=enabled)
    configure_logging(app, "production")
    app.logger.warning("x", extra={"event": "audit.admin_reauth_failed", "actor_id": "a1"})

    assert [path.name.split("-")[0] for path in tmp_path.iterdir()] == expected
    for path in tmp_path.iterdir():
        line = json.loads(path.read_text())
        assert (line["event"], line["actor_id"], line["environment"]) == ("audit.admin_reauth_failed", "a1", "production")


def test_unusable_directory_does_not_stop_the_app(tmp_path):
    """The main stream must stay up, and still masked, if the volume is broken."""
    blocker = tmp_path / "file"
    blocker.write_text("")
    app, line = _log_with_client_ip(tmp_path, blocker / "ips")
    assert line["client_ip"] == "203.0.113.0"
    assert len(app.logger.handlers) == 1
