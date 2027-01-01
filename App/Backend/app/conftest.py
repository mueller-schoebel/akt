"""
Pytest configuration and fixtures for AdventskalenderTombola tests.
"""

# ruff: noqa: E402 — the sys.path adjustment below must run before the
# `app.*`/`scripts.*` imports it enables, which necessarily places it
# between two import blocks.

import os
import sys
import uuid
from datetime import UTC, datetime
from functools import partial
from pathlib import Path

import bcrypt
import pytest
from flask import g
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

# Ensure the Backend directory is in sys.path so scripts module can be imported
backend_dir = Path(__file__).parent.parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

# Every test user needs a password hash, at about 0.2 s each with the default cost of 12.
# Tests use the lowest cost (#74). Set before the app import, because the dummy hash for
# unknown accounts is computed there and must have the same cost as real hashes.
bcrypt.gensalt = partial(bcrypt.gensalt, rounds=4)

# Import all models to ensure they are registered with SQLAlchemy
from app import create_app, db, limiter
from app.core.anonymize.template_db_fixture import (
    RUN_ID_VAR,
    drop_run_databases,
    new_run_id,
)
from app.core.shared.db.org_engine import (
    dispose_org_engine,
    get_org_engine,
    get_org_session,
)
from app.core.shared.db.org_migrations import apply_org_migrations
from app.features.membership.auth.domain.token_blacklist_model import (
    TokenBlacklist,  # noqa: F401
)
from app.features.membership.auth.domain.user_model import User
from app.features.membership.auth.domain.user_permission_model import UserPermission
from app.features.membership.customer.domain.models import (  # noqa: F401
    Customer,
    WinningNumber,
)
from app.features.membership.donator.domain.models import Donator  # noqa: F401
from app.features.membership.organization.domain.app_setting_model import (
    AppSetting,  # noqa: F401
)
from app.features.membership.organization.domain.organization_model import (
    Organization,  # noqa: F401
)
from app.features.membership.super_admin.domain.super_admin_model import (
    SuperAdmin,  # noqa: F401
)
from app.features.tombola.draw.domain.draw_assignment_model import (
    DrawAssignment,  # noqa: F401
)
from app.features.tombola.draw.domain.draw_model import DrawResult  # noqa: F401
from app.features.tombola.item.domain.block_model import Block  # noqa: F401
from app.features.tombola.item.domain.item_block_assignment_model import (  # noqa: F401
    ItemBlockAssignment,
)
from app.features.tombola.item.domain.item_model import Item  # noqa: F401
from app.features.tombola.year.domain.year_metadata_model import (
    YearMetadata,  # noqa: F401
)

_owns_run_id = pytest.StashKey[bool]()


def pytest_configure(config):
    """Give the run an id that the pytest-xdist workers inherit (issue #100)."""
    if RUN_ID_VAR not in os.environ:
        os.environ[RUN_ID_VAR] = new_run_id()
        config.stash[_owns_run_id] = True


def pytest_unconfigure(config):
    """Drop the run's staging databases in the process that started the run."""
    if not config.stash.get(_owns_run_id, False):
        return
    run_id = os.environ.pop(RUN_ID_VAR)
    if config.option.collectonly:
        return
    try:
        drop_run_databases(run_id)
    except OperationalError as exc:
        print(f"Staging databases of run {run_id} were not dropped: {exc.orig}")


# Counter for generating unique winning numbers across tests
_winning_number_counter = 1000


@pytest.fixture(scope="function")
def unique_winning_number():
    """
    Generate a unique winning number for each test.

    This fixture ensures that each test gets a unique winning number
    to avoid UNIQUE constraint violations on (number, year).

    Returns:
        int: A unique winning number starting from 1001
    """
    global _winning_number_counter
    _winning_number_counter += 1
    return _winning_number_counter


def _worker_schema_name(worker_id: str, suffix: str = "") -> str | None:
    """Return this pytest-xdist worker's dedicated Postgres schema name, or None.

    Args:
        worker_id: The ``worker_id`` fixture's value — ``"master"`` when not
            running under pytest-xdist, otherwise ``"gw0"``, ``"gw1"``, ...
        suffix: Distinguishes schemas for callers that need their own,
            independent create/drop lifecycle within the same worker (see
            ``_build_test_app``'s ``suffix`` parameter).

    Returns:
        ``f"test_{worker_id}{suffix}"``, or ``None`` when not running under
        xdist (in which case callers should fall back to the original,
        un-isolated ``public``-schema behavior).
    """
    return f"test_{worker_id}{suffix}" if worker_id != "master" else None


def _build_test_app(worker_id: str, schema_suffix: str = ""):
    """Create and configure a test Flask application instance.

    Uses the local Postgres test database (tombola_test) for testing.
    Shared by both the session-scoped ``app`` fixture below and
    ``draw_service_test.py``'s own function-scoped override of it (that
    module needs per-test isolation instead of per-session, so it can't
    just reuse this fixture directly, but still needs the exact same
    worker-schema handling — see the Note below for why skipping it isn't
    an option).

    Args:
        worker_id: Provided by pytest-xdist; ``"master"`` when running as a
            single process (xdist not active or not installed), otherwise
            the worker's id (``"gw0"``, ``"gw1"``, ...).
        schema_suffix: Appended to the worker schema name (see
            ``_worker_schema_name``). Callers whose fixture lifecycle
            differs from the session-scoped ``app`` fixture below (e.g. a
            function-scoped override that creates *and drops* its schema
            on every single test, like ``draw_service_test.py``'s) must
            pass a distinct suffix — otherwise, once that fixture's
            per-test teardown runs a ``DROP SCHEMA ... CASCADE`` against
            the *same* schema name the session-scoped fixture is using for
            every other test in that worker, it takes the whole worker's
            shared schema out from under whatever test happens to run
            next, which fails with Postgres's "no schema has been selected
            to create in" (confirmed empirically — this is not
            theoretical).

    Returns:
        A ``(app, worker_schema)`` tuple. ``worker_schema`` is the name of
        the Postgres schema the caller must ``CREATE SCHEMA``/``DROP
        SCHEMA ... CASCADE`` around its own ``db.create_all()``/
        ``db.drop_all()`` calls (see the session-scoped ``app`` fixture
        below for the exact pattern), or ``None`` when not running under
        pytest-xdist, in which case the caller should skip that and use
        the original unscoped behavior.

    Note:
        Under pytest-xdist, each worker is a separate process with its own
        instance of this session-scoped fixture, but all workers share the
        same physical Postgres database (``tombola_test``). Org-scoped
        business data (Item, Customer, Donator, ...) needs no cross-worker
        coordination at all: it lives in a fresh ``org_<uuid>`` schema per
        test (see ``test_organization``), and each test mints its own UUID
        regardless of which worker runs it.

        Both bound-to-``public`` bind's tables are a real problem for
        parallel workers, though, and for two different reasons:

        - The default-bind tables (``Organization``, ``User``,
          ``SuperAdmin``, ``TokenBlacklist``, ``AppSetting``) are the ones
          actually written to directly via ``db.session``. They'd
          otherwise all share the same ``public`` schema across every
          worker, and the autouse ``cleanup_database`` fixture runs an
          unscoped ``DELETE FROM <table>`` on every one of them after
          *every single test* — under real parallelism this would wipe
          out another worker's in-flight Organization/User rows mid-test,
          not just at session boundaries, causing intermittent failures
          that look like unrelated bugs.
        - The "org" bind's same-named tables (``SQLALCHEMY_BINDS`` in
          ``app/core/config/config.py``) are schema-definition-only —
          nothing ever writes to them directly, real org-scoped queries
          resolve through ``org_engine.py`` instead — so they don't have
          the ``cleanup_database`` hazard. But ``db.create_all()`` for
          *this* bind still issues real DDL against ``public``, and two
          workers both calling it concurrently can race on that DDL
          itself (confirmed empirically: ``CREATE TABLE customer``/
          ``CREATE TABLE app_settings`` failing with Postgres's
          ``pg_type_typname_nsp_index`` unique-constraint violation —
          two workers both trying to create the same table's row type in
          the same schema's namespace at once).

        Both are solved the same way this codebase already solves the
        equivalent problem for org data: give each worker its own Postgres
        schema (``test_<worker_id>``, e.g. ``test_gw0``) for *both* binds,
        created by the caller and dropped at session end. With no shared
        schema, there's nothing left to race or cross-contaminate on
        either bind, for the whole session, not just at setup.
    """
    os.environ["FLASK_ENV"] = "testing"
    os.environ["JWT_SECRET_KEY"] = "test-secret-key-do-not-use-in-production"

    app = create_app()
    database_uri = os.getenv(
        "TEST_DATABASE_URL",
        "postgresql://tombola@localhost:5432/tombola_test",
    )
    config_update = {
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI": database_uri,
        "JWT_SECRET_KEY": "test-secret-key-do-not-use-in-production",
        "WTF_CSRF_ENABLED": False,
        "JWT_ACCESS_TOKEN_EXPIRES": 3600,
        "JWT_REFRESH_TOKEN_EXPIRES": 86400,
        # Dummy VAPID key pair (HAP-27): tests must not depend on a local
        # .env or CI secret being present — the same reasoning as
        # JWT_SECRET_KEY above.
        "VAPID_PUBLIC_KEY": "test-vapid-public-key",
        "VAPID_PRIVATE_KEY": "test-vapid-private-key",
    }

    worker_schema = _worker_schema_name(worker_id, schema_suffix)
    if worker_schema:
        search_path_connect_args = {
            "connect_args": {"options": f"-csearch_path={worker_schema}"},
            # Each worker holds two of these engines open for its entire
            # session (this one, default bind, plus the "org" bind copy
            # below) — the production QueuePool default (pool_size=5,
            # max_overflow=10, 15 connections max per engine) sizes for a
            # single long-running server process, not N short-lived test
            # workers each opening their own pair. Measured empirically
            # (2026-08-18): a 12-worker run pushed Postgres's own backend
            # processes to ~3.9 GB RSS combined — a real, worker-count-
            # scaling cost distinct from the Python-side memory this
            # module's other worker-isolation logic addresses. 3/5 (8 max)
            # keeps the ceiling far below that while still comfortably
            # covering demo_org_service_test.py's 5-thread concurrent
            # test (the one caller that genuinely needs more than 1-2
            # connections against the default bind at once). See
            # scripts/run_tests.py's MAX_WORKER_COUNT for the connection-
            # count math this feeds into (worker_count x 2 engines x 8).
            "pool_size": 3,
            "max_overflow": 5,
        }
        # SQLALCHEMY_ENGINE_OPTIONS only applies to the default (None-keyed)
        # bind — named binds specified as a bare URL string (as "org" is,
        # see config.py) don't inherit it, so the "org" bind needs its own
        # explicit engine_options dict (a bind value that isn't a bare
        # string is treated as one by Flask-SQLAlchemy: {"url": ..., **any
        # other engine kwargs}).
        config_update["SQLALCHEMY_ENGINE_OPTIONS"] = search_path_connect_args
        config_update["SQLALCHEMY_BINDS"] = {
            "org": {"url": database_uri, **search_path_connect_args}
        }
    app.config.update(config_update)

    # db.init_app() (already called once inside create_app()) builds every
    # bind's Engine *eagerly*, reading SQLALCHEMY_DATABASE_URI/
    # SQLALCHEMY_ENGINE_OPTIONS/SQLALCHEMY_BINDS at that exact moment — per
    # its own docstring, "changes to application config after this call
    # will not be reflected." The config_update above always overrides
    # SQLALCHEMY_DATABASE_URI (TEST_DATABASE_URL, not TestingConfig's own
    # DATABASE_URL-based default) and, under xdist, also the per-worker
    # SQLALCHEMY_ENGINE_OPTIONS/BINDS search_path — none of that takes
    # effect without rebuilding the engine: without this re-init, every run
    # (not just xdist workers) would silently keep using the engine built
    # from create_app()'s *original* config, i.e. TestingConfig's own
    # DATABASE_URL default — the shared dev database, not tombola_test
    # (confirmed empirically: a plain non-xdist `pytest` run had db.session
    # writing to the dev "tombola" database until this fix; under xdist it
    # additionally meant no per-worker search_path override at all, every
    # worker writing to the same shared `public` schema). Re-calling
    # db.init_app(app) disposes the stale engines and rebuilds them from the
    # now-current config. It refuses to run a second time on the same app
    # ("A 'SQLAlchemy' instance has already been registered"), so the
    # extension registration has to be cleared first — there's no public
    # API for "rebuild the engines," this is what one has to do instead.
    del app.extensions["sqlalchemy"]
    db.init_app(app)

    return app, worker_schema


@pytest.fixture(scope="session")
def app(worker_id):
    """
    Create and configure a test Flask application instance.

    Uses the local Postgres test database (tombola_test) for testing, in
    its own dedicated schema per pytest-xdist worker — see
    ``_build_test_app``'s docstring for why that's necessary.

    Args:
        worker_id: Provided by pytest-xdist; ``"master"`` when running as a
            single process (xdist not active or not installed), otherwise
            the worker's id (``"gw0"``, ``"gw1"``, ...).
    """
    app, worker_schema = _build_test_app(worker_id)

    with app.app_context():
        if worker_schema:
            with db.engine.connect() as conn:
                conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {worker_schema}"))
                conn.commit()
            db.create_all()
            yield app
            db.session.remove()
            _drop_org_template(worker_id)
            with db.engine.connect() as conn:
                conn.execute(text(f"DROP SCHEMA IF EXISTS {worker_schema} CASCADE"))
                conn.commit()
        else:
            # Not running under pytest-xdist: single process owns the
            # whole session lifecycle, exactly as before.
            db.create_all()
            yield app
            db.session.remove()
            _drop_org_template(worker_id)
            db.drop_all()


@pytest.fixture(scope="function")
def client(app):
    """
    Create a test client for the Flask application.

    Args:
        app: Flask application fixture

    Returns:
        FlaskClient: Test client for making requests
    """
    return app.test_client()


@pytest.fixture(scope="function")
def db_session(app):
    """
    Create a SQLAlchemy session for direct database operations in tests.

    This fixture provides a database session that can be used for direct
    SQLAlchemy operations in tests that need more control over database
    transactions.

    Args:
        app: Flask application fixture

    Returns:
        SQLAlchemy session: Database session for direct operations
    """
    # Deliberately do NOT push a new `app.app_context()` here: the `app`
    # fixture this depends on already has one active for the full duration
    # of the test (pytest only starts this fixture after that context is
    # pushed). Flask-SQLAlchemy scopes `db.session` per AppContext *instance*
    # (see flask_sqlalchemy.extension._app_ctx_id), so pushing a second,
    # separate context here would hand back a different session than the one
    # `client` requests use in the same test — any writes made via `client`
    # would be invisible to assertions made via this fixture, and vice versa.
    session = db.session
    yield session
    # Cleanup after test
    session.rollback()
    session.remove()


@pytest.fixture(scope="function", autouse=True)
def _reset_rate_limiter():
    """Reset Flask-Limiter's in-memory counters before every test in the suite.

    The session-scoped `app` fixture means Limiter's in-memory storage
    persists across every test in the whole pytest run — a global, low
    limit like DSGVO-32-03's "5 per 15 minutes" on POST /api/auth/login
    would otherwise accumulate across unrelated test files (which finish
    well within that 15-minute window) rather than resetting per test, as
    a real client's own IP-scoped window would. Per-file fixtures of the
    same name exist for files that call a rate-limited endpoint often
    enough to matter on their own; this one is the safety net for every
    other file that just happens to log in once or twice.
    """
    limiter.storage.reset()
    yield
    limiter.storage.reset()


@pytest.fixture(scope="function", autouse=True)
def cleanup_database(app):
    """
    Auto-cleanup database AFTER each test.

    This fixture automatically runs after every test function to ensure
    a clean database state for the next test. Using autouse=True means
    it runs automatically without being explicitly requested by tests.

    Args:
        app: Flask application fixture

    Note:
        This deliberately reuses the app context already pushed by the `app`
        fixture rather than opening a new `with app.app_context():` block.
        Flask-SQLAlchemy (3.x) scopes ``db.session`` per AppContext *instance*
        (``flask_sqlalchemy.extension._app_ctx_id``), not per Flask app or
        thread, so a second, separately-pushed context here would resolve to
        a *different* session than the one used by the test's own requests
        (e.g. via the `client` fixture). Under SQLite this went unnoticed;
        under Postgres it left the real session's last read query "idle in
        transaction" indefinitely, holding locks that later blocked DDL
        (e.g. ``DROP TABLE``) issued by a different connection/session.
    """
    # Setup: Ensure all tables exist before test runs
    # This ensures tables exist even if they were dropped or never created
    db.create_all()

    yield  # Test runs here

    # Teardown: cleanup after test
    # Delete all tables in reverse foreign-key dependency order (children first).
    # `db.metadata` only refers to the default (bind_key=None) metadata — since
    # business models now live on the separate "org" bind's own MetaData
    # (db.metadatas["org"]), iterate every bind's metadata here so those tables
    # get cleaned up too. Without this, business-model rows (Item, Customer,
    # Donator, ...) leak between tests, causing unique-constraint violations and
    # unexpected extra data in later tests.
    for metadata in db.metadatas.values():
        for table in reversed(metadata.sorted_tables):
            try:
                db.session.execute(table.delete())
            except Exception:
                db.session.rollback()

    try:
        db.session.commit()
    except Exception as e:
        # Rollback on any database error
        db.session.rollback()
        # Re-raise to make test failures visible
        raise RuntimeError(f"Database cleanup failed: {str(e)}") from e


def _org_template_id(worker_id: str) -> uuid.UUID:
    """Return the fixed organization id whose schema is this worker's template.

    Each pytest-xdist worker (``gw0``, ``gw1``, ... or ``master``) gets its own
    id, so workers never share an organization schema. The id is derived
    deterministically: a schema left behind by a killed run is replaced on first
    use instead of piling up under a new name.

    Args:
        worker_id: The ``worker_id`` fixture's value.

    Returns:
        The organization id the ``test_organization`` fixture uses for this worker.
    """
    return uuid.uuid5(uuid.NAMESPACE_URL, f"adventskalender-test-org-template/{worker_id}")


def _org_schema_name(org_id: uuid.UUID) -> str:
    """Return the org Postgres schema name for an organization id (same rule as org_engine)."""
    return f"org_{str(org_id).replace('-', '_')}"


# Template ids whose schema this process has already rebuilt from scratch.
_built_org_templates: set[uuid.UUID] = set()


def _ensure_org_template(org_id: uuid.UUID) -> None:
    """Make sure the template org schema exists and is migrated to ``org@head``.

    The first call in each process always drops and rebuilds the schema, which
    clears leftovers from a killed run or from an older migration set. Later
    calls rebuild only when a test has dropped the schema itself (the
    hard-delete tests in organization_service_test do this).

    Args:
        org_id: The template organization id (see ``_org_template_id``).
    """
    schema = _org_schema_name(org_id)
    with db.engine.connect() as conn:
        exists = conn.execute(
            text("SELECT 1 FROM pg_namespace WHERE nspname = :schema"),
            {"schema": schema},
        ).scalar()
        if org_id in _built_org_templates and exists:
            return
        conn.execute(text(f"DROP SCHEMA IF EXISTS {schema} CASCADE"))
        conn.commit()
    dispose_org_engine(org_id)
    apply_org_migrations(org_id)
    _built_org_templates.add(org_id)


def _reset_org_template(org_id: uuid.UUID) -> None:
    """Return the template schema to its freshly migrated, empty state.

    Only what a test actually changed is touched, because TRUNCATE costs about
    12 ms per table on this setup (every org table at once: about 144 ms), while
    the checks below cost about 1 ms each:

    - One ``EXISTS`` probe, in a single round trip, finds the tables that hold rows.
    - Those tables are emptied with ``DELETE`` in foreign-key order (children
      first), using the model metadata's FK-sorted table list.
    - Sequences whose value moved are restarted. Sequences do not roll back, so
      a rolled-back insert leaves an empty table whose next id is not 1. The
      sequence check covers that case.

    ``alembic_version_org`` is excluded because it is migration bookkeeping,
    not test data. If the schema contains a table the models do not know (schema
    drift), the reset falls back to one TRUNCATE of every table.

    Args:
        org_id: The template organization id (see ``_org_template_id``).
    """
    schema = _org_schema_name(org_id)
    engine = get_org_engine(org_id)
    preparer = engine.dialect.identifier_preparer
    qschema = preparer.quote_schema(schema)
    with engine.connect() as conn:
        names = (
            conn.execute(
                text(
                    "SELECT tablename FROM pg_tables "
                    "WHERE schemaname = :schema AND tablename <> 'alembic_version_org'"
                ),
                {"schema": schema},
            )
            .scalars()
            .all()
        )
        if not names:
            conn.commit()
            return

        probe = " UNION ALL ".join(
            f"SELECT {i} WHERE EXISTS (SELECT 1 FROM {qschema}.{preparer.quote(name)})"
            for i, name in enumerate(names)
        )
        dirty_index = {row[0] for row in conn.execute(text(probe))}
        dirty = {names[i] for i in dirty_index}

        fk_order = [table.name for table in db.metadatas["org"].sorted_tables]
        rank = {name: position for position, name in enumerate(fk_order)}
        if dirty - set(rank):
            all_tables = ", ".join(f"{qschema}.{preparer.quote(name)}" for name in names)
            conn.execute(text(f"TRUNCATE {all_tables} RESTART IDENTITY"))
            conn.commit()
            return

        for name in sorted(dirty, key=rank.__getitem__, reverse=True):
            conn.execute(text(f"DELETE FROM {qschema}.{preparer.quote(name)}"))

        advanced = (
            conn.execute(
                text(
                    "SELECT sequencename FROM pg_sequences "
                    "WHERE schemaname = :schema AND last_value IS NOT NULL"
                ),
                {"schema": schema},
            )
            .scalars()
            .all()
        )
        for sequence in advanced:
            conn.execute(
                text(f"ALTER SEQUENCE {qschema}.{preparer.quote(sequence)} RESTART")
            )
        conn.commit()


def _drop_org_template(worker_id: str) -> None:
    """Drop this worker's template schema at session end (called from the ``app`` fixture).

    Args:
        worker_id: The ``worker_id`` fixture's value.
    """
    org_id = _org_template_id(worker_id)
    dispose_org_engine(org_id)
    _built_org_templates.discard(org_id)
    with db.engine.connect() as conn:
        conn.execute(text(f"DROP SCHEMA IF EXISTS {_org_schema_name(org_id)} CASCADE"))
        conn.commit()


@pytest.fixture(scope="function")
def test_organization(app, worker_id):
    """
    Provide a test organization whose per-org Postgres schema is migrated and empty.

    Args:
        app: Flask application fixture
        worker_id: Provided by pytest-xdist (``"master"`` without xdist).

    Yields:
        dict: Organization data dictionary (id, name, slug)

    Note:
        Business-model reads/writes resolve through ``g.org_session``, a Session
        bound to the organization's own ``org_<uuid>`` Postgres schema (see
        ``app/core/shared/db/org_context.py``), not through ``db.session``.
        Running ``apply_org_migrations`` for every test cost about 0.3 s, so
        each xdist worker migrates one template schema (fixed organization id,
        see ``_org_template_id``) and reuses it. Between tests only the tables
        and sequences that the test changed are reset (see
        ``_reset_org_template``), which gives the same starting state as a
        freshly migrated schema. A test that drops the schema itself is
        covered: the next setup or teardown rebuilds it.
    """
    org_id = _org_template_id(worker_id)
    with app.app_context():
        _ensure_org_template(org_id)
        # pwa_enabled=True: this fixture backs most of the suite, including
        # every customer-portal/PWA test that resolves the org via
        # resolve_public_org (HAP-49 defaults new orgs to disabled) —
        # dedicated org_context_test.py cases cover the disabled path.
        org = Organization(
            id=org_id,
            name="Test Organization",
            slug="test-organization",
            pwa_enabled=True,
        )
        db.session.add(org)
        db.session.commit()

        org_data = {"id": org.id, "name": org.name, "slug": org.slug}

    yield org_data

    with app.app_context():
        _ensure_org_template(org_id)
        _reset_org_template(org_id)


@pytest.fixture(scope="function")
def test_user(app, test_organization):
    """
    Create a test user in the database.

    Credentials:
        username: testuser
        email: testuser@example.com
        password: TestPass123!

    Args:
        app: Flask application fixture
        test_organization: Test organization fixture

    Returns:
        dict: User data dictionary (not the SQLAlchemy object to avoid DetachedInstanceError)
    """
    with app.app_context():
        user = User(
            username="testuser",
            email="testuser@example.com",
            organization_id=test_organization["id"],
        )
        user.set_password("TestPass123!")

        db.session.add(user)
        db.session.commit()

        # Return a dict instead of the object to avoid DetachedInstanceError
        return {
            "id": user.id,
            "organization_id": user.organization_id,
            "username": user.username,
            "email": user.email,
            "role": user.role,
            "is_active": user.is_active,
        }


@pytest.fixture(scope="function")
def admin_user(app, test_organization):
    """
    Create a test admin user in the database.

    Credentials:
        username: adminuser
        email: admin@example.com
        password: AdminPass123!
        role: admin

    Args:
        app: Flask application fixture
        test_organization: Test organization fixture

    Returns:
        dict: Admin user data dictionary (not the SQLAlchemy object to avoid DetachedInstanceError)
    """
    with app.app_context():
        user = User(
            username="adminuser",
            email="admin@example.com",
            role="admin",
            organization_id=test_organization["id"],
        )
        user.set_password("AdminPass123!")

        db.session.add(user)
        db.session.commit()

        # Return a dict instead of the object to avoid DetachedInstanceError
        return {
            "id": user.id,
            "organization_id": user.organization_id,
            "username": user.username,
            "email": user.email,
            "role": user.role,
            "is_active": user.is_active,
        }


@pytest.fixture(scope="function")
def test_customer(app, test_organization):
    """
    Create a test customer in the database.

    Args:
        app: Flask application fixture
        test_organization: Test organization fixture — its provisioned
            schema backs the ``CustomerService`` calls below, which resolve
            through an org-scoped session (see
            ``app/core/shared/db/org_context.py``) rather than ``db.session``.

    Returns:
        dict: Customer data dictionary (not the SQLAlchemy object to avoid DetachedInstanceError)
    """
    from app.features.membership.customer.domain.services import CustomerService

    # CustomerService.create_customer/add_winning_number resolve their
    # session via get_current_org_session(), which reads g.org_session
    # rather than db.session. This fixture doesn't run inside a real
    # request, so a request context is opened here purely to give those
    # calls access to one, and g.org_session is set by hand to this fixture's own
    # organization — mirroring what app/core/shared/db/org_context.py's
    # before_request hook would set for a real request carrying this org's
    # JWT claim. Every call that touches the org session must stay inside
    # this one `with` block: g is popped once it exits, and creating the
    # Customer via plain db.session here (a different schema than
    # get_org_session(...) resolves to) would make it invisible to the
    # org-scoped reads CustomerService performs elsewhere in the test.
    with app.app_context(), app.test_request_context("/"):
        g.org_session = get_org_session(test_organization["id"])

        customer = CustomerService.create_customer(
            first_name="Test",
            last_name="Customer",
            email="test.customer@example.com",
            phone="+1234567890",
            street="Test Street 123",
            city="Test City",
            postal_code="12345",
            notes="Test customer for unit tests",
        )

        # Add a winning number for the current year to ensure customer is
        # visible in year-filtered queries
        current_year = datetime.now(UTC).year
        CustomerService.add_winning_number(customer.id, 42, current_year)

        # Return a dict instead of the object to avoid DetachedInstanceError
        return {
            "id": customer.id,
            "first_name": customer.first_name,
            "last_name": customer.last_name,
            "email": customer.email,
            "phone": customer.phone,
            "street": customer.street,
            "city": customer.city,
            "postal_code": customer.postal_code,
            "notes": customer.notes,
        }


@pytest.fixture(scope="function")
def mark_year_drawn(app, test_organization):
    """Return a function that records a draw for a year in the test organization.

    Inserts a bare ``DrawResult`` row, which is all ``year_has_draw`` checks,
    so write paths that lock a drawn year (AT-146, #965) can be tested
    without running the draw algorithm.

    Args:
        app: Flask application fixture.
        test_organization: Test organization fixture whose schema gets the row.

    Returns:
        Callable[[int], None]: Marks the given year as drawn.
    """

    def _mark(year: int) -> None:
        with app.app_context(), app.test_request_context("/"):
            g.org_session = get_org_session(test_organization["id"])
            g.org_session.add(DrawResult(year=year))
            g.org_session.commit()

    return _mark


@pytest.fixture(scope="function", autouse=True)
def _grant_marked_permissions(request):
    """Grant ``test_user`` the feature permissions named by ``grant_permissions`` markers.

    Replaces the per-module ``_grant_*`` autouse fixtures (AT-352): a test
    module declares ``pytestmark = pytest.mark.grant_permissions("items", ...)``
    and every test in it runs with those ``UserPermission`` rows (a bare
    feature expands to ``<feature>:read`` + ``<feature>:write``) for
    ``test_user`` (the identity behind ``auth_headers``). Unmarked tests are
    untouched — ``test_user`` is only requested when a marker is present.

    Args:
        request: Pytest request object, used to read markers and fixtures.
    """
    features: list[str] = []
    for marker in request.node.iter_markers("grant_permissions"):
        for arg in marker.args:
            # A bare feature ("items") means full access, i.e. read + write
            # (AT-353); an explicit key ("items:read") grants just that level.
            keys = [arg] if ":" in arg else [f"{arg}:read", f"{arg}:write"]
            features.extend(k for k in keys if k not in features)
    if not features:
        return
    app = request.getfixturevalue("app")
    test_user = request.getfixturevalue("test_user")
    with app.app_context():
        for feature in features:
            db.session.add(UserPermission(user_id=test_user["id"], feature=feature))
        db.session.commit()


@pytest.fixture(scope="function")
def auth_headers(client, test_user):
    """
    Get authentication headers with valid JWT token.

    Args:
        client: Flask test client
        test_user: Test user fixture

    Returns:
        dict: Headers with Authorization Bearer token
    """
    # Generate token directly using fixture data to avoid DB/session issues
    from flask_jwt_extended import create_access_token

    # Use the test_user fixture dict's id and attributes
    with client.application.app_context():
        access_token = create_access_token(
            identity=str(test_user["id"]),
            additional_claims={
                "username": test_user["username"],
                "role": test_user["role"],
                "organization_id": str(test_user["organization_id"]),
            },
        )

    return {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json",
    }


@pytest.fixture(scope="function")
def admin_auth_headers(client, admin_user):
    """
    Get authentication headers with valid admin JWT token.

    Args:
        client: Flask test client
        admin_user: Admin user fixture

    Returns:
        dict: Headers with Authorization Bearer token for admin
    """
    # Generate token directly using fixture data to avoid DB/session issues
    from flask_jwt_extended import create_access_token

    with client.application.app_context():
        access_token = create_access_token(
            identity=str(admin_user["id"]),
            additional_claims={
                "username": admin_user["username"],
                "role": admin_user["role"],
                "organization_id": str(admin_user["organization_id"]),
            },
        )

    return {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json",
    }
