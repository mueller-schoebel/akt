"""Applies the org-bind Alembic migration branch to a specific organization's schema.

Reuses the exact same migration scripts as the default bind's tooling
(``migrations/versions/``, branch label ``org``) — the only difference per
organization is which Postgres schema the connection's
``schema_translate_map`` points at. See
``Docs/documentation/specs/platform/multi-org/multi-org-db-model.md`` §0.1 and §5.
"""

import threading
import uuid
from argparse import Namespace
from pathlib import Path

from alembic import command
from alembic.config import Config
from flask import current_app
from sqlalchemy import text

from app.core.shared.db.org_engine import _schema_name, get_org_engine

# Alembic's programmatic `command.upgrade()` is not safe to invoke from two
# threads at once in the same process: it drives a global/thread-shared
# `EnvironmentContext` (module-level state in `alembic.runtime.environment`),
# not a per-call-isolated one — confirmed empirically (AT-152 Task 4) by
# running two concurrent `apply_org_migrations` calls for two different,
# unrelated organizations and observing both `KeyError: 'config'` and
# `DuplicateTable` errors, i.e. one thread's migration run interfering with
# another's regardless of which org/schema each targets. This is a
# pre-existing gap (present since AT-149's per-org schema provisioning was
# introduced, not something this lock changes the intent of), only exposed
# now that a real concurrent-org-creation test (AT-152's demo-org race test)
# exercises it for the first time. Serializing migration *runs* process-wide
# is safe and cheap here: each run is a short, one-time schema bootstrap, and
# gunicorn's multi-threads-per-worker deployment (see `org_engine.py`) makes
# two orgs being created at the same instant a real, not theoretical, case.
_migration_lock = threading.Lock()


def _alembic_config() -> Config:
    """Build an in-memory Alembic Config pointed at this project's migrations directory.

    No ``alembic.ini`` file is read — this project's ``migrations/env.py``
    guards its ``fileConfig()`` call for exactly this case. ``cmd_opts.x``
    is set to ``bind=org`` so ``migrations/env.py``'s ``get_metadata()`` /
    ``include_object`` / version-table selection resolve to the org bind,
    matching how ``flask db upgrade -x bind=org`` would behave.

    Returns:
        A Config object whose ``script_location`` points at this app's
        ``migrations/`` directory, with the ``org`` bind selected via the
        ``-x bind=org`` mechanism.
    """
    # `current_app.root_path` is `App/Backend/app` (the Flask app package
    # directory); `migrations/` lives one level up, at `App/Backend/migrations`.
    backend_dir = Path(current_app.root_path).parent
    config = Config()
    config.set_main_option("script_location", str(backend_dir / "migrations"))
    config.cmd_opts = Namespace(x=["bind=org"])
    return config


def apply_org_migrations(organization_id: uuid.UUID) -> None:
    """Create (if needed) and migrate an organization's Postgres schema to the org-bind head.

    Creates the organization's ``org_<uuid>`` Postgres schema if it does not
    already exist, then replays every migration on the org bind's Alembic
    branch (``branch_labels=('org',)``) against it up to head — using the
    same migration scripts as the default bind's tooling, via the org
    engine's ``schema_translate_map``/``search_path`` routing (see
    ``app.core.shared.db.org_engine.get_org_engine``). Safe to call
    repeatedly for the same organization: once the schema is at head,
    subsequent calls are no-ops.

    Args:
        organization_id: The organization's UUID.

    Note:
        Serialized process-wide via ``_migration_lock``: Alembic's
        programmatic ``command.upgrade()`` drives global environment-context
        state that is not safe to touch from two threads at once, regardless
        of which organization/schema each call targets (verified empirically
        — see ``_migration_lock``'s comment). Two organizations being created
        at the same instant is a real case under gunicorn's
        multi-threads-per-worker deployment, not just a test artifact.
    """
    schema_name = _schema_name(organization_id)
    engine = get_org_engine(organization_id)
    alembic_cfg = _alembic_config()

    with _migration_lock, engine.connect() as connection:
        connection.execute(text(f"CREATE SCHEMA IF NOT EXISTS {schema_name}"))
        connection.commit()

        alembic_cfg.attributes["connection"] = connection
        command.upgrade(alembic_cfg, "org@head")
