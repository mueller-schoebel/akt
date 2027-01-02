"""Tests for the per-organization Engine/Session factory."""

import threading
import uuid
from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import text
from sqlalchemy.pool import QueuePool

from app.core.shared.db.org_engine import (
    dispose_org_engine,
    get_org_engine,
    get_org_session,
)


class TestOrgEngineFactory:
    """Test cases for the per-org Engine/Session factory."""

    def test_get_org_engine_uses_queue_pool(self, app):
        """Test that a per-org engine uses QueuePool as its connection pool."""
        with app.app_context():
            org_id = uuid.uuid4()
            engine = get_org_engine(org_id)

            assert isinstance(engine.pool, QueuePool)

            dispose_org_engine(org_id)

    def test_get_org_engine_pings_and_recycles_connections(self, app):
        """Per-org engines validate idle connections and recycle them (AT-222)."""
        with app.app_context():
            org_id = uuid.uuid4()
            engine = get_org_engine(org_id)

            assert engine.pool._pre_ping is True
            assert engine.pool._recycle > 0
            assert engine.hide_parameters is True

            dispose_org_engine(org_id)

    def test_get_org_engine_is_cached_per_org(self, app):
        """Test that calling get_org_engine twice for the same org returns the same Engine."""
        with app.app_context():
            org_id = uuid.uuid4()
            engine1 = get_org_engine(org_id)
            engine2 = get_org_engine(org_id)

            assert engine1 is engine2

            dispose_org_engine(org_id)

    def test_get_org_engine_differs_per_org(self, app):
        """Test that two different orgs get two different Engine instances."""
        with app.app_context():
            org_id_a = uuid.uuid4()
            org_id_b = uuid.uuid4()

            engine_a = get_org_engine(org_id_a)
            engine_b = get_org_engine(org_id_b)

            assert engine_a is not engine_b

            dispose_org_engine(org_id_a)
            dispose_org_engine(org_id_b)

    def test_schema_translate_map_targets_org_schema(self, app):
        """Test that queries through the org engine resolve to the org's own schema."""
        with app.app_context():
            org_id = uuid.uuid4()
            schema_name = f"org_{str(org_id).replace('-', '_')}"
            engine = get_org_engine(org_id)

            with engine.connect() as conn:
                conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {schema_name}"))
                conn.execute(
                    text(f"CREATE TABLE IF NOT EXISTS {schema_name}.probe (id int)")
                )
                conn.commit()

                # Unqualified table name resolves to the org's schema, not public.
                result = conn.execute(text("SELECT COUNT(*) FROM probe"))
                assert result.scalar() == 0

                conn.execute(text(f"DROP SCHEMA {schema_name} CASCADE"))
                conn.commit()

            dispose_org_engine(org_id)

    def test_get_org_engine_is_thread_safe_for_concurrent_first_access(self, app):
        """Test that concurrent first-access calls for a new org id all get the same Engine.

        Production runs this app under gunicorn with multiple threads per
        worker (``--workers 2 --threads 4``), so two concurrent requests can
        genuinely race to create the Engine for the same brand-new org id.
        Without a lock around the cache-miss branch, both could pass the
        ``organization_id not in _org_engines`` check before either writes,
        each creating its own Engine/QueuePool — one would silently
        overwrite the other, leaking the loser's connections. A
        ``threading.Barrier`` lines every thread up so they hit the
        cache-miss branch at (as close to) the same instant as possible,
        maximizing the chance of exposing the race if the lock were absent.
        """
        org_id = uuid.uuid4()
        thread_count = 8
        barrier = threading.Barrier(thread_count)

        def _get_engine_from_thread():
            barrier.wait()
            with app.app_context():
                return get_org_engine(org_id)

        with ThreadPoolExecutor(max_workers=thread_count) as executor:
            futures = [
                executor.submit(_get_engine_from_thread)
                for _ in range(thread_count)
            ]
            engines = [future.result() for future in futures]

        first_engine = engines[0]
        assert all(engine is first_engine for engine in engines)

        with app.app_context():
            dispose_org_engine(org_id)

    def test_get_org_session_returns_working_session(self, app):
        """Test that get_org_session returns a Session bound to the org's engine."""
        with app.app_context():
            org_id = uuid.uuid4()
            schema_name = f"org_{str(org_id).replace('-', '_')}"
            engine = get_org_engine(org_id)

            with engine.connect() as conn:
                conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {schema_name}"))
                conn.commit()

            session = get_org_session(org_id)
            try:
                result = session.execute(text("SELECT 1"))
                assert result.scalar() == 1
            finally:
                session.close()
                with engine.connect() as conn:
                    conn.execute(text(f"DROP SCHEMA {schema_name} CASCADE"))
                    conn.commit()
                dispose_org_engine(org_id)
