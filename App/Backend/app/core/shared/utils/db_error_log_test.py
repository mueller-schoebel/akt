"""Database errors are logged with type, SQLSTATE, constraint and stack.

The errors come from a real Postgres connection and pass the registered API
error handlers; the assertions read everything the configured log handler wrote.
"""

import io
import json
import logging
import os
import socket

import pytest
from flask import Flask
from flask_restx import Api, Resource
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError, OperationalError, PendingRollbackError

from app.core.config.logging import configure_logging
from app.core.shared.exceptions import AlreadyExistsError, DatabaseError
from app.core.shared.utils.db_error_log import describe_db_error, log_text
from app.core.shared.utils.errors import register_api_error_handlers

SUBMITTED = "qzx-submitted@example.com"
DATABASE_URL = os.getenv("TEST_DATABASE_URL", "postgresql://tombola@localhost:5432/tombola_test")
INSERT = text("INSERT INTO log_probe (email, amount) VALUES (:email, :amount)")


@pytest.fixture(params=[True, False], ids=["hide-parameters", "show-parameters"])
def connection(request):
    """A connection with a temporary table that already holds ``SUBMITTED``."""
    engine = create_engine(DATABASE_URL, hide_parameters=request.param)
    with engine.connect() as conn:
        conn.execute(
            text(
                "CREATE TEMP TABLE log_probe (email varchar(40) NOT NULL "
                "CONSTRAINT uq_log_probe_email UNIQUE, amount integer NOT NULL)"
            )
        )
        conn.execute(INSERT, {"email": SUBMITTED, "amount": 1})
        conn.commit()
        yield conn
    engine.dispose()


def _insert_duplicate(conn):
    conn.execute(INSERT, {"email": SUBMITTED, "amount": 1})


def _insert_null(conn):
    conn.execute(INSERT, {"email": f"2{SUBMITTED}", "amount": None})


def _insert_too_long(conn):
    conn.execute(INSERT, {"email": SUBMITTED * 2, "amount": 1})


def _cast_invalid(conn):
    conn.execute(text("SELECT CAST(:value AS integer)"), {"value": SUBMITTED})


def _missing_column(conn):
    conn.execute(text("SELECT missing_column FROM log_probe WHERE email = :email"), {"email": SUBMITTED})


def _missing_table(conn):
    conn.execute(text("SELECT 1 FROM missing_table WHERE email = :email"), {"email": SUBMITTED})


def _terminated_by_server(conn):
    conn.execute(text("SELECT pg_terminate_backend(pg_backend_pid()), :email"), {"email": SUBMITTED})


def _dropped_connection(conn):
    with socket.socket(fileno=os.dup(conn.connection.driver_connection.fileno())) as sock:
        sock.shutdown(socket.SHUT_RDWR)
    _insert_duplicate(conn)


def _wrapped(conn):
    try:
        _insert_duplicate(conn)
    except IntegrityError as error:
        raise DatabaseError(f"Failed to create: {error!s}", error_code="probe.create_failed") from error


def _wrapped_without_cause(conn):
    try:
        _insert_duplicate(conn)
    except IntegrityError as error:
        raise DatabaseError(f"Failed to create: {error!s}", error_code="probe.create_failed") from None


def _while_handling(conn):
    try:
        _insert_duplicate(conn)
    finally:
        {}[SUBMITTED]


def _conflict(conn):
    try:
        _insert_duplicate(conn)
    except IntegrityError as error:
        raise AlreadyExistsError(f"Exists: {error!s}", error_code="probe.exists") from error


def _request_log(log_format, action, conn):
    """Run ``action`` in a request and return the response and the complete log output."""
    app = Flask("db_error_log_probe")
    app.config.update(LOG_FORMAT=log_format, LOG_LEVEL="DEBUG")
    configure_logging(app, "testing")
    stream = io.StringIO()
    app.logger.handlers[0].setStream(stream)
    api = Api(app)
    register_api_error_handlers(api)

    @api.route("/probe")
    class Probe(Resource):
        def get(self):
            action(conn)

    return app.test_client().get("/probe"), stream.getvalue()


@pytest.mark.parametrize("log_format", ["json", "console"])
@pytest.mark.parametrize(
    ("action", "status", "expected"),
    [
        (_insert_duplicate, 500, ["IntegrityError", "sqlstate=23505", "constraint=uq_log_probe_email"]),
        (_insert_null, 500, ["IntegrityError", "sqlstate=23502", "table=log_probe", "column=amount"]),
        (_insert_too_long, 400, ["DataError", "sqlstate=22001"]),
        (_cast_invalid, 400, ["DataError", "sqlstate=22P02"]),
        (_missing_column, 500, ["sqlstate=42703", 'reason=column "missing_column" does not exist']),
        (_missing_table, 500, ["sqlstate=42P01", 'reason=relation "missing_table" does not exist']),
        (_terminated_by_server, 500, ["sqlstate=57P01", "reason=terminating connection"]),
        (_dropped_connection, 500, ["OperationalError", "sqlalchemy_code=e3q8", "reason="]),
        (
            _wrapped,
            500,
            ["DatabaseError", "error_code=probe.create_failed", "sqlstate=23505", "constraint=uq_log_probe_email"],
        ),
        (_wrapped_without_cause, 500, ["DatabaseError", "error_code=probe.create_failed"]),
        (_while_handling, 500, ["KeyError", "sqlstate=23505", "constraint=uq_log_probe_email"]),
    ],
)
def test_logged_request_names_the_error(connection, log_format, action, status, expected):
    """Type, SQLSTATE, constraint and stack are logged, in every record of the request."""
    response, output = _request_log(log_format, action, connection)
    if log_format == "json":
        output = output.replace('\\"', '"')

    assert response.status_code == status
    assert SUBMITTED not in output
    assert SUBMITTED not in response.get_data(as_text=True)
    for part in expected:
        assert part in output
    assert "Traceback (most recent call last)" in output
    assert action.__name__ in output
    assert __file__ in output


def test_conflict_response_logs_the_constraint(connection):
    """A 4xx domain error caused by a constraint is one warning that names it."""
    response, output = _request_log("json", _conflict, connection)

    assert response.status_code == 409
    record = json.loads(output)
    assert record["level"] == "WARNING"
    assert record["error_code"] == "probe.exists"
    assert "constraint=uq_log_probe_email" in record["message"]
    assert SUBMITTED not in output


def test_scheduler_errors_use_the_configured_handler(connection):
    """An error that escapes a background job is formatted like any other."""
    app = Flask("db_error_log_probe")
    app.config.update(LOG_FORMAT="json", LOG_LEVEL="INFO")
    scheduler_logger = logging.getLogger("apscheduler")
    before = (scheduler_logger.handlers, scheduler_logger.level, scheduler_logger.propagate)
    try:
        configure_logging(app, "testing")
        stream = io.StringIO()
        app.logger.handlers[0].setStream(stream)
        job_logger = logging.getLogger("apscheduler.executors.default")
        job_logger.info("Running job")
        try:
            _insert_duplicate(connection)
        except IntegrityError:
            job_logger.exception("Job raised an exception")
    finally:
        scheduler_logger.handlers, scheduler_logger.level, scheduler_logger.propagate = before

    record = json.loads(stream.getvalue())
    assert record["message"] == "Job raised an exception"
    assert "constraint=uq_log_probe_email" in record["exc_info"]
    assert SUBMITTED not in stream.getvalue()


def test_cached_exception_text_is_not_reused():
    """A text another formatter stored on the record is replaced in both formats."""
    for log_format in ("json", "console"):
        app = Flask("db_error_log_probe")
        app.config.update(LOG_FORMAT=log_format, LOG_LEVEL="INFO")
        configure_logging(app, "testing")
        error = IntegrityError("INSERT", {"email": SUBMITTED}, Exception(SUBMITTED))
        record = logging.LogRecord("app", logging.ERROR, __file__, 1, "failed", (), (type(error), error, None))
        logging.Formatter().format(record)
        assert SUBMITTED in record.exc_text

        assert SUBMITTED not in app.logger.handlers[0].format(record)


def test_other_errors_keep_their_text():
    """Without a database error in the chain, message and traceback stay complete."""
    _, output = _request_log("json", lambda _conn: int("not-a-number"), None)
    assert "invalid literal for int()" in output

    error = DatabaseError("Scanner not reachable", error_code="clamav.unreachable")
    assert log_text(error) == "Scanner not reachable"


def test_failed_connection_keeps_the_reason():
    """Connection failures have no SQLSTATE; the driver's reason is the useful part."""
    engine = create_engine("postgresql://probe@127.0.0.1:1/probe", hide_parameters=True)

    with pytest.raises(OperationalError) as exc:
        engine.connect()

    assert "OperationalError" in log_text(exc.value)
    assert "refused" in log_text(exc.value)


def test_session_state_error_is_described_by_its_code():
    """SQLAlchemy errors without a driver error name the documented error code."""
    error = PendingRollbackError(f"rolled back: {SUBMITTED}", code="7s2a")

    assert describe_db_error(error) == "sqlalchemy.exc.PendingRollbackError sqlalchemy_code=7s2a"


def test_cyclic_chain_ends():
    """A chain that refers to itself is described once."""
    first, second = ValueError("a"), IntegrityError("INSERT", {}, Exception("b"))
    first.__context__, second.__context__ = second, first

    assert log_text(first).count("IntegrityError") == 1
