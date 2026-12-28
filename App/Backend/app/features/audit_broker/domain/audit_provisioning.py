"""Idempotent provisioning and password rotation of the audit accounts (AT-310).

Creates the dedicated audit organizations (seeded with the fictitious demo
data set, so no personal data is involved) and one account per persona. All
passwords are random and discarded: nobody, not even the operator, knows
them. Agents get short-lived access tokens from the broker instead.
"""

import secrets
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import cast

from app import db
from app.core.shared.db.org_engine import get_org_session
from app.core.shared.exceptions import ValidationError
from app.core.shared.utils.user_validation import validate_username
from app.features.audit_broker.domain.audit_personas import (
    AUDIT_ORG_NAMES,
    AUDIT_ORG_SLUGS,
    CUSTOMER_PERSONA,
    SUPER_ADMIN_PERSONA,
    USER_PERSONAS,
    AuditPersona,
)
from app.features.audit_broker.domain.audit_store import (
    CUSTOMER_ID,
    SUPER_ADMIN_ID,
    audit_org_ids,
    remember_audit_org,
    remember_audit_principal,
)
from app.features.membership.auth.domain.user_model import User
from app.features.membership.auth.domain.user_permission_model import UserPermission
from app.features.membership.customer_account.domain.models import (
    CustomerAccount,
    CustomerAccountOrgLink,
)
from app.features.membership.organization.domain.demo_seed_data import seed_demo_data
from app.features.membership.organization.domain.organization_model import Organization
from app.features.membership.organization.domain.organization_service import (
    OrganizationService,
)
from app.features.membership.super_admin.domain.super_admin_model import SuperAdmin


@dataclass
class AuditProvisionResult:
    """What a provisioning run did (counts and slugs only, never a secret)."""

    orgs_created: list[str] = field(default_factory=list)
    orgs_existing: list[str] = field(default_factory=list)
    accounts: int = 0
    neutralised: int = 0


def _random_password() -> str:
    return secrets.token_urlsafe(32)


def _ensure_org(slug: str, result: AuditProvisionResult, seed: bool) -> Organization:
    org = Organization.query.filter_by(slug=slug).first()
    if org is not None:
        # Only ever reuse an org this command created (its id is remembered);
        # a foreign org that happens to carry the slug is never taken over.
        if org.deleted_at is not None or org.is_demo or str(org.id) not in audit_org_ids():
            raise ValidationError(
                f"Organization '{slug}' exists but was not created by audit provisioning",
                error_code="audit.org_unusable",
            )
        result.orgs_existing.append(slug)
        return cast(Organization, org)
    organizer = USER_PERSONAS[0]
    org, _admin = OrganizationService.create_organization(
        name=AUDIT_ORG_NAMES[slug],
        slug=slug,
        admin_username=organizer.username,
        admin_email=organizer.email,
        admin_password=_random_password(),
        allow_reserved_slug=True,
    )
    org.pwa_enabled = True
    remember_audit_org(org.id)
    db.session.commit()
    if seed:
        org_session = get_org_session(org.id)
        try:
            seed_demo_data(org_session, datetime.now(UTC).year)
        finally:
            org_session.close()
    result.orgs_created.append(slug)
    return org


def _ensure_user(org: Organization, persona: AuditPersona) -> None:
    username = validate_username(persona.username)  # same rules as UserService.create_user
    user = User.query.filter_by(organization_id=org.id, username=username).first()
    if user is None:
        user = User(organization_id=org.id, username=username, email=persona.email)
        db.session.add(user)
    user.role = persona.role or "user"
    user.is_active = True
    user.set_password(_random_password())
    db.session.flush()
    UserPermission.query.filter_by(user_id=user.id).delete()
    for feature in persona.permissions:
        db.session.add(UserPermission(user_id=user.id, feature=feature))


def _ensure_super_admin() -> None:
    admin = SuperAdmin.query.filter_by(username=SUPER_ADMIN_PERSONA.username).first()
    if admin is None:
        admin = SuperAdmin(username=SUPER_ADMIN_PERSONA.username, email=SUPER_ADMIN_PERSONA.email)
        db.session.add(admin)
    admin.set_password(_random_password())
    db.session.flush()
    remember_audit_principal(SUPER_ADMIN_ID, admin.id)


def _ensure_customer(orgs: dict[str, Organization]) -> None:
    account = CustomerAccount.query.filter_by(email=CUSTOMER_PERSONA.email).first()
    if account is None:
        account = CustomerAccount(email=CUSTOMER_PERSONA.email, first_name="Audit", last_name="Kunde")
        db.session.add(account)
    account.notify_on_win = False
    account.notify_on_door_open = False
    account.set_password(_random_password())
    db.session.flush()
    remember_audit_principal(CUSTOMER_ID, account.id)
    for slug in CUSTOMER_PERSONA.link_orgs:
        org_id = orgs[slug].id
        if not CustomerAccountOrgLink.query.filter_by(
            customer_account_id=account.id, organization_id=org_id
        ).first():
            db.session.add(CustomerAccountOrgLink(customer_account_id=account.id, organization_id=org_id))


def provision_audit_accounts(seed: bool = True) -> AuditProvisionResult:
    """Create or refresh the audit organizations and every persona account.

    Idempotent: re-running keeps existing orgs (no re-seed), re-applies the
    documented roles/permissions, reactivates and re-randomizes passwords.

    Args:
        seed: Seed newly created audit orgs with the fictitious demo data.

    Returns:
        An :class:`AuditProvisionResult`.
    """
    result = AuditProvisionResult()
    orgs = {slug: _ensure_org(slug, result, seed) for slug in AUDIT_ORG_SLUGS}
    try:
        for org in orgs.values():
            for persona in USER_PERSONAS:
                _ensure_user(org, persona)
        _ensure_super_admin()
        _ensure_customer(orgs)
        result.neutralised = _neutralise_foreign_users()
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise
    result.accounts = len(orgs) * len(USER_PERSONAS) + 2
    return result


def _neutralise_foreign_users() -> int:
    """Deactivate and scrub every non-persona user inside the audit orgs; return the count.

    Such users can only come from an audit token being misused (the broker
    guard refuses user creation, this is defence in depth); the caller commits.
    """
    org_ids = [org.id for org in Organization.query.filter(Organization.slug.in_(AUDIT_ORG_SLUGS))]
    usernames = [p.username for p in USER_PERSONAS]
    foreign = User.query.filter(User.organization_id.in_(org_ids), User.username.notin_(usernames)).all()
    for user in foreign:
        user.is_active = False
        user.set_password(_random_password())
    return len(foreign)


def neutralise_foreign_users() -> int:
    """Public, committing variant of :func:`_neutralise_foreign_users` (for rotate/disable)."""
    count = _neutralise_foreign_users()
    db.session.commit()
    return count


def rotate_audit_passwords() -> int:
    """Replace every existing audit account's password with a new random one.

    Returns:
        The number of accounts rotated.
    """
    org_ids = [org.id for org in Organization.query.filter(Organization.slug.in_(AUDIT_ORG_SLUGS))]
    usernames = [p.username for p in USER_PERSONAS]
    accounts: list = list(
        User.query.filter(User.organization_id.in_(org_ids), User.username.in_(usernames))
    )
    accounts += SuperAdmin.query.filter_by(username=SUPER_ADMIN_PERSONA.username).all()
    accounts += CustomerAccount.query.filter_by(email=CUSTOMER_PERSONA.email).all()
    for account in accounts:
        account.set_password(_random_password())
    _neutralise_foreign_users()
    db.session.commit()
    return len(accounts)
