"""Structured JSON logging configuration for the Flask backend.

Configures `app.logger` (the sink every `app.logger`/`current_app.logger`
call in the codebase writes to) so each log line is a single JSON object —
timestamp, level, logger name, message, plus per-request correlation fields
(`request_id`, `method`, `path`, `user_id`, `organization_id`) attached by
`RequestContextFilter`. Any `extra={...}` passed to a log call (e.g.
`event`, `error_code`) is merged in automatically by `python-json-logger`.

This is the format Splunk's default `_json` sourcetype field-extracts
without any custom `props.conf`/`transforms.conf`. `LOG_FORMAT=console`
(the local-dev default, see `app/core/config/config.py`) switches to plain
text instead, since JSON lines are hard to read in a terminal.

A `client_ip` is masked on this stream. The full address goes only to the hourly
files in `CLIENT_IP_LOG_DIR`, see `app/core/shared/utils/client_ip_log.py`.
Database errors are formatted by `app/core/shared/utils/db_error_log.py`.
"""

import logging
import time
import uuid
from pathlib import Path
from typing import Any

from flask import Flask, Response, g, has_request_context, request
from flask_jwt_extended import get_jwt

from app.core.config.constants import LOG_EVENT_API_REQUEST, RETENTION_AUDIT_LOGGER
from app.core.shared.utils.client_ip_log import (
    ClientIpFileHandler,
    MaskClientIpFilter,
    SecurityEventFileHandler,
)
from app.core.shared.utils.db_error_log import ConsoleLogFormatter, JsonLogFormatter

_CONSOLE_FORMAT = "%(asctime)s %(levelname)s %(name)s: %(message)s"
_JSON_FMT = "%(asctime)s %(levelname)s %(name)s %(message)s"


def _safe_get_jwt_claims() -> dict[str, Any] | None:
    """Return already-verified JWT claims for the current request, if any.

    Never triggers verification itself — only reads claims a route's own
    `@jwt_required()`/`login_required` decorator has already established.

    Returns:
        dict[str, Any] | None: The decoded JWT payload, or None if this
            request has no verified JWT (unauthenticated or unprotected
            route).
    """
    try:
        return get_jwt()
    except RuntimeError:
        return None


class RequestContextFilter(logging.Filter):
    """Attach per-request correlation fields to every log record.

    Enriches records with `request_id` (propagated from/generated in
    `register_request_logging_hooks`), `method`, `path`, and — when a JWT
    has already been verified for this request — `user_id`/
    `organization_id`. Outside a request context (startup logs, APScheduler
    jobs) all fields are `None`.
    """

    def filter(self, record: logging.LogRecord) -> bool:
        """Inject request/user correlation fields into a log record.

        Args:
            record: The log record about to be emitted.

        Returns:
            bool: Always True — this filter only enriches records.
        """
        explicit = {
            key: record.__dict__[key]
            for key in ("user_id", "organization_id")
            if record.__dict__.get(key) is not None
        }
        if has_request_context():
            record.request_id = getattr(g, "request_id", None)
            record.method = request.method
            record.path = request.path
            claims = _safe_get_jwt_claims() or {}
            record.user_id = claims.get("sub")
            record.organization_id = claims.get("organization_id")
        else:
            record.request_id = None
            record.method = None
            record.path = None
            record.user_id = None
            record.organization_id = None
        # An explicit `extra=` value wins (#1069): a login or super-admin event names the
        # organization before any JWT exists or that the JWT does not carry.
        record.__dict__.update(explicit)
        return True


def configure_logging(app: Flask, config_name: str | None) -> None:
    """Configure structured logging on `app.logger`.

    Replaces Flask's default handler with one JSON (or console) formatter,
    reading `LOG_LEVEL`/`LOG_FORMAT` from `app.config`. Must run early in
    `create_app()` so subsequent startup logging (admin seeding, migrations)
    is already structured.

    Args:
        app: The Flask application instance to configure.
        config_name: The active config name ("development", "testing",
            "production"), recorded on every log line as `environment`.
    """
    from app import __version__

    log_level = app.config.get("LOG_LEVEL", "INFO")
    log_format = app.config.get("LOG_FORMAT", "json")

    json_formatter = JsonLogFormatter(
        _JSON_FMT,
        rename_fields={
            "asctime": "timestamp",
            "levelname": "level",
            "name": "logger",
        },
        static_fields={
            "service": "tombola-backend",
            "environment": config_name,
            "version": __version__,
        },
    )
    handler = logging.StreamHandler()
    handler.setFormatter(ConsoleLogFormatter(_CONSOLE_FORMAT) if log_format == "console" else json_formatter)
    handler.addFilter(RequestContextFilter())
    handler.addFilter(MaskClientIpFilter())
    handlers: list[logging.Handler] = [handler]

    client_ip_log_error: OSError | None = None
    if directory := app.config.get("CLIENT_IP_LOG_DIR"):
        try:
            collector = bool(app.config.get("SECURITY_EVENT_LOG"))
            file_handlers = [ClientIpFileHandler(Path(directory), for_collector=collector)]
            if collector:
                file_handlers.append(SecurityEventFileHandler(Path(directory), for_collector=True))
        except OSError as error:  # a broken volume must not stop the app
            client_ip_log_error = error
        else:
            for file_handler in file_handlers:
                file_handler.setFormatter(json_formatter)
                file_handler.addFilter(RequestContextFilter())
                handlers.append(file_handler)

    # `retention.audit` (deletion/retention runs, ids only) sits outside the `app`
    # tree; without its own handler and level its INFO lines were lost (SD-20, #1069).
    for logger in (app.logger, logging.getLogger(RETENTION_AUDIT_LOGGER)):
        logger.handlers = list(handlers)
        logger.setLevel(log_level)
        logger.propagate = False

    # APScheduler logs errors that escape a job; same handlers, without its INFO line per run.
    scheduler_logger = logging.getLogger("apscheduler")
    scheduler_logger.handlers = list(handlers)
    scheduler_logger.setLevel(logging.WARNING)
    scheduler_logger.propagate = False

    if client_ip_log_error is not None:
        app.logger.error("CLIENT_IP_LOG_DIR is not usable, full client IPs are not logged: %s", client_ip_log_error)


def register_request_logging_hooks(app: Flask) -> None:
    """Emit one structured access-log line per request.

    Generates (or forwards) an `X-Request-ID`, echoes it back in the
    response header for client-side correlation, and logs method, path,
    status_code, and duration_ms as a single `api.request` event — this is
    the backend's access log; Gunicorn's own is left disabled (no
    `--access-logfile` is passed) to avoid a second, unstructured log
    stream for the same requests.

    Args:
        app: The Flask application instance to attach the hooks to.
    """

    @app.before_request
    def _start_request_context() -> None:
        g.request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        g.request_start = time.monotonic()

    @app.after_request
    def _log_request(response: Response) -> Response:
        duration_ms = (
            round((time.monotonic() - g.request_start) * 1000, 2)
            if hasattr(g, "request_start")
            else None
        )
        response.headers["X-Request-ID"] = getattr(g, "request_id", "")
        app.logger.info(
            "request completed",
            extra={
                "event": LOG_EVENT_API_REQUEST,
                "status_code": response.status_code,
                "duration_ms": duration_ms,
            },
        )
        return response
