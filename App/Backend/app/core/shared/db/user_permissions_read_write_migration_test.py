"""Tests for the AT-353 data migration splitting grants into read and write levels.

Runs the real ``upgrade()``/``downgrade()`` functions of revision
``b5d2f8a1c364`` through Alembic's ``Operations`` against the test schema,
then proves through the API that every converted grant still works.
"""

import importlib.util
from pathlib import Path
from types import ModuleType

from alembic.migration import MigrationContext
from alembic.operations import Operations

from app import db
from app.features.membership.auth.domain.user_permission_model import UserPermission

# `App/Backend` — four levels up from this file (db/ -> shared/ -> core/ -> app/).
_MIGRATION_PATH = (
    Path(__file__).resolve().parents[4]
    / "migrations"
    / "versions"
    / "b5d2f8a1c364_split_user_permissions_read_write.py"
)


def _load_migration() -> ModuleType:
    """Import the migration module from its file path."""
    spec = importlib.util.spec_from_file_location("at353_migration", _MIGRATION_PATH)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _run(step: str) -> None:
    """Run ``upgrade`` or ``downgrade`` of the migration on the test database."""
    migration = _load_migration()
    db.session.commit()
    with db.engine.begin() as connection:
        context = MigrationContext.configure(connection)
        with Operations.context(context):
            getattr(migration, step)()
    db.session.expire_all()


def _grants(user_id: int) -> set[str]:
    """Return the stored grant keys of one user."""
    return {p.feature for p in UserPermission.query.filter_by(user_id=user_id).all()}


def _seed(user_id: int, *features: str) -> None:
    """Store raw grant rows, bypassing the service validation."""
    for feature in features:
        db.session.add(UserPermission(user_id=user_id, feature=feature))
    db.session.commit()


def test_upgrade_converts_every_legacy_grant_to_read_and_write(app, test_user):
    """Test that each legacy area grant becomes a read and a write grant."""
    _seed(test_user["id"], "items", "donors", "reports")

    _run("upgrade")

    assert _grants(test_user["id"]) == {
        "items:read",
        "items:write",
        "donors:read",
        "donors:write",
        "reports:read",
        "reports:write",
    }


def test_upgrade_drops_unwired_legacy_users_grant(app, test_user):
    """Test that the never-enforced legacy users grant is not turned into real rights."""
    _seed(test_user["id"], "users", "draws")

    _run("upgrade")

    assert _grants(test_user["id"]) == {"draws:read", "draws:write"}


def test_upgrade_is_idempotent_for_already_split_rows(app, test_user):
    """Test that existing level rows are kept and not duplicated."""
    _seed(test_user["id"], "items", "items:read", "customers:read")

    _run("upgrade")
    _run("upgrade")

    assert _grants(test_user["id"]) == {"items:read", "items:write", "customers:read"}


def test_migrated_grants_stay_effective_through_the_api(app, client, test_user, auth_headers):
    """Test that a migrated user can still read and write the area they had."""
    _seed(test_user["id"], "items")
    _run("upgrade")

    read = client.get("/api/blocks", headers=auth_headers)
    write = client.post(
        "/api/blocks",
        json={"name": "Migrated", "start_day": 1, "end_day": 24},
        headers=auth_headers,
    )
    forbidden = client.get("/api/customers", headers=auth_headers)

    assert read.status_code == 200
    assert write.status_code == 201, write.get_data(as_text=True)
    assert forbidden.status_code == 403


def test_downgrade_keeps_write_grants_and_drops_read_only_ones(app, test_user):
    """Test that downgrade never widens a read-only grant to full access."""
    _seed(test_user["id"], "items:read", "items:write", "donors:read")

    _run("downgrade")

    assert _grants(test_user["id"]) == {"items"}
