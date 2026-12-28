"""Tests for provisioning test-environment accounts across organizations (AT-262)."""

from datetime import UTC, datetime

import bcrypt
import pytest
from click import ClickException

from app import db
from app.core.cli.env_accounts_guard import load_credentials
from app.core.cli.env_accounts_service import provision_test_accounts
from app.features.membership.auth.domain.user_model import User
from app.features.membership.organization.domain.organization_model import Organization
from app.features.membership.super_admin.domain.super_admin_model import SuperAdmin

CREDS = load_credentials({
    "TEST_SUPER_ADMIN_USERNAME": "test-super",
    "TEST_SUPER_ADMIN_EMAIL": "super@test.example",
    "TEST_SUPER_ADMIN_PASSWORD": "Super-Secret-Pw-1!",
    "TEST_ORG_ADMIN_USERNAME": "test-admin",
    "TEST_ORG_ADMIN_EMAIL": "admin@test.example",
    "TEST_ORG_ADMIN_PASSWORD": "Org-Secret-Pw-1!",
})


def make_org(slug, *, is_demo=False, deleted=False):
    """Persist a bare organization row (no org schema needed: users live in the shared bind)."""
    org = Organization(name=slug, slug=slug, is_demo=is_demo)
    if deleted:
        org.deleted_at = datetime.now(UTC)
    db.session.add(org)
    db.session.commit()
    return org


def prod_like_hash():
    """Return a valid bcrypt hash standing in for a production credential."""
    return bcrypt.hashpw(b"prod-password-123", bcrypt.gensalt()).decode()


@pytest.fixture
def orgs(app):
    """Two ordinary organizations in an otherwise empty DB."""
    with app.app_context():
        yield [make_org("alpha"), make_org("beta")]


def test_creates_super_admin_in_empty_db(app, orgs):
    with app.app_context():
        result = provision_test_accounts(CREDS)
        admin = SuperAdmin.query.filter_by(username="test-super").one()
        assert admin.check_password("Super-Secret-Pw-1!")
        assert result.super_admin_created is True


def test_creates_org_admin_in_every_organization(app, orgs):
    with app.app_context():
        provision_test_accounts(CREDS)
        for org in orgs:
            user = User.query.filter_by(organization_id=org.id, username="test-admin").one()
            assert user.role == "admin" and user.is_active
            assert user.check_password("Org-Secret-Pw-1!")


def test_org_filter_only_touches_given_org(app, orgs):
    with app.app_context():
        provision_test_accounts(CREDS, org_slug="alpha")
        assert User.query.filter_by(username="test-admin").count() == 1
        assert User.query.filter_by(organization_id=orgs[0].id).count() == 1


def test_unknown_org_slug_raises(app, orgs):
    with app.app_context(), pytest.raises(ClickException, match="nope"):
        provision_test_accounts(CREDS, org_slug="nope")


def test_skips_demo_and_deleted_orgs(app, orgs):
    with app.app_context():
        make_org("demo", is_demo=True)
        make_org("gone", deleted=True)
        provision_test_accounts(CREDS)
        assert User.query.filter_by(username="test-admin").count() == 2


def test_rerun_is_idempotent_and_updates_password_hash(app, orgs):
    with app.app_context():
        provision_test_accounts(CREDS)
        old_hash = SuperAdmin.query.one().password_hash
        rotated = load_credentials({
            **{k: getattr(CREDS, f) for k, f in _MAP.items()},
            "TEST_SUPER_ADMIN_PASSWORD": "Rotated-Pw-2222!",
            "TEST_ORG_ADMIN_PASSWORD": "Rotated-Org-2222!",
        })
        result = provision_test_accounts(rotated)
        assert result.super_admin_created is False
        assert SuperAdmin.query.count() == 1
        assert User.query.filter_by(username="test-admin").count() == 2
        assert SuperAdmin.query.one().password_hash != old_hash
        assert SuperAdmin.query.one().check_password("Rotated-Pw-2222!")
        assert all(u.check_password("Rotated-Org-2222!") for u in User.query.all())


def test_existing_user_with_same_username_is_taken_over(app, orgs):
    with app.app_context():
        prod = User(organization_id=orgs[0].id, username="test-admin", email="x@prod.example",
                    role="user", is_active=False, password_hash=prod_like_hash())
        db.session.add(prod)
        db.session.commit()
        provision_test_accounts(CREDS)
        user = User.query.filter_by(organization_id=orgs[0].id, username="test-admin").one()
        assert (user.role, user.is_active, user.email) == ("admin", True, "admin@test.example")
        assert user.check_password("Org-Secret-Pw-1!")


def test_default_leaves_other_accounts_untouched(app, orgs):
    with app.app_context():
        prod_hash = prod_like_hash()
        db.session.add(User(organization_id=orgs[0].id, username="prod-admin",
                            email="p@prod.example", role="admin", password_hash=prod_hash))
        db.session.add(SuperAdmin(username="prod-super", email="ps@prod.example",
                                  password_hash=prod_hash))
        db.session.commit()
        result = provision_test_accounts(CREDS)
        assert User.query.filter_by(username="prod-admin").one().password_hash == prod_hash
        assert SuperAdmin.query.filter_by(username="prod-super").count() == 1
        assert result.foreign_accounts == 2


def test_replace_existing_removes_prod_credentials(app, orgs):
    with app.app_context():
        prod_hash = prod_like_hash()
        for org in orgs:
            db.session.add(User(organization_id=org.id, username="prod-admin",
                                email="p@prod.example", role="admin", password_hash=prod_hash))
        db.session.add(SuperAdmin(username="prod-super", email="ps@prod.example",
                                  password_hash=prod_hash))
        db.session.commit()

        result = provision_test_accounts(CREDS, replace_existing=True)

        assert SuperAdmin.query.filter_by(username="prod-super").count() == 0
        assert [s.username for s in SuperAdmin.query.all()] == ["test-super"]
        prod_users = User.query.filter_by(username="prod-admin").all()
        assert len(prod_users) == 2
        for user in prod_users:
            assert user.password_hash != prod_hash
            assert not user.is_active
            assert not user.check_password("anything-at-all")
        assert prod_hash not in {u.password_hash for u in User.query.all()}
        assert prod_hash not in {s.password_hash for s in SuperAdmin.query.all()}
        assert result.deactivated_users == 2 and result.removed_super_admins == 1


def test_replace_existing_respects_org_filter(app, orgs):
    with app.app_context():
        prod_hash = prod_like_hash()
        db.session.add(User(organization_id=orgs[1].id, username="prod-admin",
                            email="p@prod.example", role="admin", password_hash=prod_hash))
        db.session.commit()
        provision_test_accounts(CREDS, org_slug="alpha", replace_existing=True)
        assert User.query.filter_by(username="prod-admin").one().password_hash == prod_hash


_MAP = {
    "TEST_SUPER_ADMIN_USERNAME": "super_admin_username",
    "TEST_SUPER_ADMIN_EMAIL": "super_admin_email",
    "TEST_SUPER_ADMIN_PASSWORD": "super_admin_password",
    "TEST_ORG_ADMIN_USERNAME": "org_admin_username",
    "TEST_ORG_ADMIN_EMAIL": "org_admin_email",
    "TEST_ORG_ADMIN_PASSWORD": "org_admin_password",
}


def test_audit_orgs_and_audit_super_admin_are_left_alone(app, orgs):
    """AT-310: replace-existing must not neutralise the audit personas."""
    with app.app_context():
        audit_org = make_org("audit-org-a")
        auditor = User(organization_id=audit_org.id, username="audit-helfer", email="h@audit.example.org")
        auditor.password_hash = prod_like_hash()
        audit_super = SuperAdmin(username="audit-superadmin", email="s@audit.example.org")
        audit_super.password_hash = prod_like_hash()
        db.session.add_all([auditor, audit_super])
        db.session.commit()

        result = provision_test_accounts(CREDS, replace_existing=True)

        assert "audit-org-a" not in result.orgs_created
        assert User.query.filter_by(organization_id=audit_org.id, username="test-admin").count() == 0
        assert db.session.get(User, auditor.id).is_active is True
        assert SuperAdmin.query.filter_by(username="audit-superadmin").count() == 1


def test_rerun_revokes_existing_super_admin_and_org_admin_sessions(app, orgs):
    """A credential rotation must end sessions opened with the old password (AT-348)."""
    with app.app_context():
        provision_test_accounts(CREDS)
        super_before = SuperAdmin.query.one().token_version
        admin_before = {u.id: u.token_version for u in User.query.all()}
        provision_test_accounts(CREDS)
        assert SuperAdmin.query.one().token_version == super_before + 1
        assert all(u.token_version == admin_before[u.id] + 1 for u in User.query.all())


def test_replace_existing_revokes_foreign_user_sessions(app, orgs):
    with app.app_context():
        db.session.add(User(organization_id=orgs[0].id, username="prod-admin",
                            email="p@prod.example", role="admin", password_hash=prod_like_hash()))
        db.session.commit()
        provision_test_accounts(CREDS, replace_existing=True)
        assert User.query.filter_by(username="prod-admin").one().token_version == 1


def test_legacy_mixed_case_admin_is_taken_over_not_twinned(app, orgs):
    """A legacy "Test-Admin" row is the test admin; no lowercase twin is created (PR #1009 review)."""
    with app.app_context():
        legacy = User(organization_id=orgs[0].id, username="Test-Admin", email="legacy@test.example")
        legacy.password_hash = prod_like_hash()
        db.session.add(legacy)
        db.session.commit()

        provision_test_accounts(CREDS)

        rows = User.query.filter(User.organization_id == orgs[0].id).all()
        assert [row.id for row in rows] == [legacy.id]
        assert rows[0].email == "admin@test.example"
