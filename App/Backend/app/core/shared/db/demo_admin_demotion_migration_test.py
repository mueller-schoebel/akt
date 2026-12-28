"""Legacy demo-org admins lose admin access regardless of DEMO_ENABLED (AT-152).

Covers the data migration ``c8e2a4f6d913`` (demote and revoke) and the
principal lookup, which refuses any non-demo-role user of a demo org.
"""

import importlib.util
from pathlib import Path
from types import ModuleType

from alembic.migration import MigrationContext
from alembic.operations import Operations
from flask_jwt_extended import create_access_token

from app import db
from app.core.config.constants import DEMO_ROLE
from app.features.membership.auth.domain.user_model import User
from app.features.membership.organization.domain.organization_model import Organization

# `App/Backend` — four levels up from this file (db/ -> shared/ -> core/ -> app/).
_MIGRATION_PATH = (
    Path(__file__).resolve().parents[4] / "migrations" / "versions" / "c8e2a4f6d913_demote_legacy_demo_org_admins.py"
)


def _load_migration() -> ModuleType:
    """Import the migration module from its file path."""
    spec = importlib.util.spec_from_file_location("at152_demo_demotion", _MIGRATION_PATH)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _upgrade() -> None:
    """Run the migration's ``upgrade`` on the test database."""
    migration = _load_migration()
    db.session.commit()
    with db.engine.begin() as connection:
        context = MigrationContext.configure(connection)
        with Operations.context(context):
            migration.upgrade()
    db.session.expire_all()


def _make_demo_org(org_id) -> None:
    organization = db.session.get(Organization, org_id)
    organization.is_demo = True
    db.session.commit()


def _token(user: User) -> str:
    return create_access_token(
        identity=str(user.id),
        additional_claims={
            "username": user.username,
            "role": user.role,
            "organization_id": str(user.organization_id),
            "tv": user.token_version or 0,
        },
    )


def test_upgrade_demotes_and_revokes_legacy_demo_admin(app, admin_user, test_organization):
    """The demo org's admin becomes a demo visitor and its token_version is bumped."""
    with app.app_context():
        _make_demo_org(test_organization["id"])
        before = db.session.get(User, admin_user["id"]).token_version or 0

        _upgrade()

        user = db.session.get(User, admin_user["id"])
        assert user.role == DEMO_ROLE
        assert user.token_version == before + 1


def test_upgrade_leaves_regular_orgs_untouched(app, admin_user):
    """An admin of a normal organization keeps role and token_version."""
    with app.app_context():
        before = db.session.get(User, admin_user["id"]).token_version or 0

        _upgrade()

        user = db.session.get(User, admin_user["id"])
        assert user.role == "admin"
        assert (user.token_version or 0) == before


def test_upgrade_is_idempotent_for_demo_users(app, admin_user, test_organization):
    """A second run does not bump an already-demoted visitor again."""
    with app.app_context():
        _make_demo_org(test_organization["id"])
        _upgrade()
        once = db.session.get(User, admin_user["id"]).token_version

        _upgrade()

        assert db.session.get(User, admin_user["id"]).token_version == once


def test_admin_token_of_a_demo_org_is_rejected_without_the_migration(
    app, client, admin_user, test_organization, monkeypatch
):
    """Defence in depth: the principal lookup refuses an admin row in a demo org, with the flag off."""
    monkeypatch.setitem(app.config, "DEMO_ENABLED", False)
    with app.app_context():
        _make_demo_org(test_organization["id"])
        token = _token(db.session.get(User, admin_user["id"]))

    response = client.get("/api/auth/profile", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 401
    assert response.get_json()["error_code"] == "auth.user_not_found_or_inactive"


def test_demo_role_user_of_a_demo_org_still_authenticates(app, client, admin_user, test_organization):
    """The visitor principal itself is unaffected by the lookup rule."""
    with app.app_context():
        _make_demo_org(test_organization["id"])
        user = db.session.get(User, admin_user["id"])
        user.role = DEMO_ROLE
        db.session.commit()
        token = _token(user)

    response = client.get("/api/auth/profile", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
