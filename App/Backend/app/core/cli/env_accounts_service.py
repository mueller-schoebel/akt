"""Idempotent provisioning of test-environment admin accounts (AT-262).

Users live in the shared (default-bind) ``user`` table keyed by
``organization_id`` and super admins in the shared ``super_admin`` table, so
no per-organization schema connection is needed to give every organization
an admin.
"""

import secrets
from dataclasses import dataclass

import bcrypt
from click import ClickException
from sqlalchemy import func

from app import db
from app.core.cli.env_accounts_guard import TestAccountCredentials
from app.features.audit_broker.domain.audit_personas import (
    AUDIT_ORG_SLUGS,
    SUPER_ADMIN_PERSONA,
)
from app.features.membership.auth.domain.token_version import revoke_user_tokens
from app.features.membership.auth.domain.user_model import User
from app.features.membership.organization.domain.organization_model import Organization
from app.features.membership.super_admin.domain.super_admin_model import SuperAdmin


@dataclass(frozen=True)
class ProvisionResult:
    """Counters describing what a provisioning run did (never any secret).

    Attributes:
        super_admin_created: True if the super admin was newly created.
        orgs_created: Slugs of organizations where the test admin was created.
        orgs_updated: Slugs of organizations where it already existed.
        foreign_accounts: Other accounts left untouched (no ``replace_existing``).
        deactivated_users: Other users deactivated and credential-scrubbed.
        removed_super_admins: Other super admins deleted.
    """

    super_admin_created: bool
    orgs_created: list[str]
    orgs_updated: list[str]
    foreign_accounts: int = 0
    deactivated_users: int = 0
    removed_super_admins: int = 0


def _unusable_hash() -> str:
    """Return a valid bcrypt hash of a discarded random secret (nobody can log in)."""
    return bcrypt.hashpw(secrets.token_urlsafe(32).encode(), bcrypt.gensalt()).decode()


def _select_orgs(org_slug: str | None) -> list[Organization]:
    """Return active, non-demo organizations, optionally narrowed to one slug."""
    query = Organization.query.filter(
        Organization.deleted_at.is_(None),
        Organization.is_demo.is_(False),
        # AT-310: the audit orgs have their own persona accounts.
        Organization.slug.notin_(AUDIT_ORG_SLUGS),
    )
    if org_slug:
        query = query.filter(Organization.slug == org_slug)
    orgs: list[Organization] = list(query.order_by(Organization.slug).all())
    if org_slug and not orgs:
        raise ClickException(f"No active, non-demo organization with slug '{org_slug}'")
    return orgs


def _upsert_super_admin(creds: TestAccountCredentials) -> bool:
    """Create or update the test super admin; return True if created."""
    admin = SuperAdmin.query.filter_by(username=creds.super_admin_username).first()
    created = admin is None
    clash = SuperAdmin.query.filter_by(email=creds.super_admin_email).first()
    if clash is not None and (admin is None or clash.id != admin.id):
        raise ClickException("Super admin email is already used by another account")
    if admin is None:
        admin = SuperAdmin(username=creds.super_admin_username, email=creds.super_admin_email)
        db.session.add(admin)
    admin.email = creds.super_admin_email
    admin.set_password(creds.super_admin_password)
    return created


def _upsert_org_admin(org: Organization, creds: TestAccountCredentials) -> bool:
    """Create or take over the test admin of one organization; return True if created."""
    email = User.validate_email_format(creds.org_admin_email)
    # Case-insensitive, so a legacy mixed-case row is taken over, not twinned.
    user = User.query.filter(
        User.organization_id == org.id, func.lower(User.username) == creds.org_admin_username
    ).first()
    clash = User.query.filter_by(organization_id=org.id, email=email).first()
    if clash is not None and (user is None or clash.id != user.id):
        raise ClickException(f"Test admin email already used by another user in '{org.slug}'")
    created = user is None
    if user is None:
        user = User(organization_id=org.id, username=creds.org_admin_username)
        db.session.add(user)
    user.email = email
    user.role = "admin"
    user.is_active = True
    user.set_password(creds.org_admin_password)
    return created


def _foreign_users(orgs: list[Organization], username: str) -> list[User]:
    """Return users of ``orgs`` other than the test admin."""
    return list(
        User.query.filter(
            User.organization_id.in_([org.id for org in orgs]), func.lower(User.username) != username
        ).all()
    )


def provision_test_accounts(
    creds: TestAccountCredentials,
    org_slug: str | None = None,
    replace_existing: bool = False,
) -> ProvisionResult:
    """Create or update the test super admin and one admin per organization.

    Re-running refreshes the password hashes (idempotent). Demo and
    soft-deleted organizations are skipped.

    With ``replace_existing`` every *other* account is neutralised so that
    credentials imported from production cannot work: other users of the
    targeted organizations are deactivated and get an unusable password
    hash (rows are kept, preserving foreign keys), and all other super
    admins (a global, non-org table) are deleted. Default is off.

    Args:
        creds: The test accounts' credentials.
        org_slug: Restrict the organization admins to this organization.
        replace_existing: Neutralise all other users/super admins.

    Returns:
        A :class:`ProvisionResult` with counts only.

    Raises:
        ClickException: On unknown slug or unique-key conflicts; nothing is committed then.
    """
    try:
        orgs = _select_orgs(org_slug)
        super_created = _upsert_super_admin(creds)
        created: list[str] = []
        updated: list[str] = []
        for org in orgs:
            (created if _upsert_org_admin(org, creds) else updated).append(org.slug)
        db.session.flush()

        others = _foreign_users(orgs, creds.org_admin_username)
        other_supers = SuperAdmin.query.filter(
            SuperAdmin.username.notin_(
                [creds.super_admin_username, SUPER_ADMIN_PERSONA.username]
            )
        ).all()
        if not replace_existing:
            db.session.commit()
            return ProvisionResult(
                super_created, created, updated, foreign_accounts=len(others) + len(other_supers)
            )
        # One UPDATE for all foreign users; the bcrypt hash of a discarded secret
        # is equally unusable for every row. revoke_user_tokens ends their sessions (AT-348).
        foreign_ids = [user.id for user in others]
        if foreign_ids:
            User.query.filter(User.id.in_(foreign_ids)).update(
                {User.is_active: False, User.password_hash: _unusable_hash()}, synchronize_session="fetch"
            )
            revoke_user_tokens(foreign_ids)
        for admin in other_supers:
            db.session.delete(admin)
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise
    return ProvisionResult(
        super_created, created, updated,
        deactivated_users=len(others), removed_super_admins=len(other_supers),
    )
