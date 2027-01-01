"""Per-organization SQLAlchemy Engine/Session factory.

Each organization gets its own dedicated Engine (Engine-per-Org, per the
AT-66-DB scaling rule) whose connections are transparently rewritten to
that organization's Postgres schema via ``schema_translate_map`` — business
models (``__bind_key__ = "org"``) stay schema-agnostic; this module is the
only place that knows about ``org_<uuid>`` schema names at the connection
level. See ``Docs/documentation/specs/platform/multi-org/multi-org-db-model.md`` §1.
"""

import threading
import uuid

from flask import current_app
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import QueuePool

from app.core.config.constants import (
    DB_HIDE_PARAMETERS,
    DB_POOL_PRE_PING,
    DB_POOL_RECYCLE_SECONDS,
)

_org_engines: dict[uuid.UUID, Engine] = {}
_org_engines_lock = threading.Lock()


def _schema_name(organization_id: uuid.UUID) -> str:
    """Return the Postgres schema name for an organization id."""
    return f"org_{str(organization_id).replace('-', '_')}"


def get_org_engine(organization_id: uuid.UUID) -> Engine:
    """Get (or create and cache) the dedicated Engine for an organization.

    Args:
        organization_id: The organization's UUID.

    Returns:
        A SQLAlchemy Engine whose connections resolve unqualified table
        names to this organization's ``org_<uuid>`` schema.

    Note:
        ``schema_translate_map`` alone only rewrites schema-qualified Core
        constructs (e.g. ``Table`` objects with ``schema=None``) at compile
        time — it does not affect raw literal SQL run via ``text()``, which
        Postgres resolves through the connection's ``search_path`` (verified
        empirically against a real Postgres instance). Both mechanisms are
        applied here so unqualified names resolve to the org schema whether
        they come from ORM/Core queries or raw SQL (e.g. Alembic's
        migration runner in Task 4): ``connect_args`` sets the Postgres
        session's ``search_path`` at connection time, and
        ``schema_translate_map`` covers compiled Core/DDL constructs.

        Cache access uses double-checked locking: gunicorn runs this app
        with multiple threads per worker (``--workers 2 --threads 4``, see
        ``App/Backend/Dockerfile``), so two concurrent requests for the
        same brand-new org id could otherwise both pass the initial
        membership check before either writes to ``_org_engines``, each
        creating its own Engine/QueuePool — one would silently overwrite
        the other in the cache with its connections never disposed (a
        connection leak on every "first hit" for a new org under
        concurrent load). The lock serializes engine creation; the
        re-check inside the lock avoids a second thread re-creating the
        engine after losing the race to acquire it.
    """
    if organization_id not in _org_engines:
        with _org_engines_lock:
            # Re-check inside the lock: another thread may have created
            # and cached the engine while this one was waiting to acquire
            # the lock (double-checked locking).
            if organization_id not in _org_engines:
                database_uri = current_app.config["SQLALCHEMY_DATABASE_URI"]
                schema_name = _schema_name(organization_id)
                engine = create_engine(
                    database_uri,
                    poolclass=QueuePool,
                    pool_pre_ping=DB_POOL_PRE_PING,
                    pool_recycle=DB_POOL_RECYCLE_SECONDS,
                    hide_parameters=DB_HIDE_PARAMETERS,
                    connect_args={"options": f"-csearch_path={schema_name}"},
                )
                engine = engine.execution_options(
                    schema_translate_map={None: schema_name}
                )
                _org_engines[organization_id] = engine
    return _org_engines[organization_id]


def get_org_session(organization_id: uuid.UUID) -> Session:
    """Get a new Session bound to an organization's dedicated Engine.

    Args:
        organization_id: The organization's UUID.

    Returns:
        A new SQLAlchemy Session. Callers are responsible for closing it.
    """
    return Session(bind=get_org_engine(organization_id))


def dispose_org_engine(organization_id: uuid.UUID) -> None:
    """Dispose of and forget a cached org Engine (test/cleanup helper).

    Args:
        organization_id: The organization's UUID.

    Note:
        Takes ``_org_engines_lock`` for the same reason ``get_org_engine``
        does: without it, this dict-mutating ``pop`` can race with another
        thread's locked check-then-create in ``get_org_engine``, corrupting
        or losing entries under concurrent load (e.g. several callers
        racing to create and then unwind demo/test orgs at once).
    """
    with _org_engines_lock:
        engine = _org_engines.pop(organization_id, None)
    if engine is not None:
        engine.dispose()


def drop_org_schema(organization_id: uuid.UUID) -> None:
    """Best-effort removal of an org schema whose organization was rolled back.

    Used when creating an organization fails after ``apply_org_migrations``:
    the schema lives outside the session transaction, so a rollback alone
    would leave an orphan ``org_<uuid>`` schema behind. A failure here is
    logged and swallowed, so it never hides the original error.

    Args:
        organization_id: The UUID of the organization that was not created.
    """
    try:
        with get_org_engine(organization_id).connect() as conn:
            conn.execute(text(f"DROP SCHEMA IF EXISTS {_schema_name(organization_id)} CASCADE"))
            conn.commit()
    except Exception:  # noqa: BLE001 - cleanup must never mask the original error
        current_app.logger.warning("Dropping orphan org schema failed", exc_info=True)
    finally:
        dispose_org_engine(organization_id)
