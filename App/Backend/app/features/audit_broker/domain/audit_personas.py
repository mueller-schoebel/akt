"""The fixed audit test organizations and persona accounts (AT-310).

Everything here is a non-secret identifier. The accounts' passwords are
random, never stored anywhere but as a bcrypt hash and never printed: audit
agents get access tokens from the broker instead (see
Docs/documentation/ops/devops/audit-accounts.md).
"""

from dataclasses import dataclass

# Every slug with this prefix is reserved: normal org creation refuses it and
# password logins into such orgs are refused (AT-310 review finding 1/6).
AUDIT_SLUG_PREFIX = "audit-"
AUDIT_ORG_SLUGS: tuple[str, ...] = ("audit-org-a", "audit-org-b")
AUDIT_ORG_NAMES: dict[str, str] = {
    "audit-org-a": "Audit Test-Org A",
    "audit-org-b": "Audit Test-Org B",
}
# Reserved example domain (RFC 2606): mails to audit accounts go nowhere.
AUDIT_EMAIL_DOMAIN = "audit.example.org"

KIND_USER = "user"
KIND_SUPER_ADMIN = "super_admin"
KIND_CUSTOMER = "customer"


@dataclass(frozen=True)
class AuditPersona:
    """One persona of the persona UAT / audits and the account it maps to.

    Attributes:
        name: Persona key used by the broker API (``persona`` field).
        kind: ``user`` (org-scoped), ``super_admin`` or ``customer`` (PWA).
        username: Login name (the e-mail for a customer account).
        role: ``User.role`` for org-scoped personas.
        permissions: Feature grants (``UserPermission``) of a non-admin user.
        link_orgs: Organizations a customer account is linked to.
    """

    name: str
    kind: str
    username: str
    role: str | None = None
    permissions: tuple[str, ...] = ()
    link_orgs: tuple[str, ...] = ()

    @property
    def email(self) -> str:
        """Return the account's e-mail address (the username for customers)."""
        return self.username if "@" in self.username else f"{self.username}@{AUDIT_EMAIL_DOMAIN}"


PERSONAS: dict[str, AuditPersona] = {
    persona.name: persona
    for persona in (
        AuditPersona("organisator", KIND_USER, "audit-organisator", role="admin"),
        AuditPersona("helfer", KIND_USER, "audit-helfer", role="user", permissions=("customers",)),
        AuditPersona("super-admin", KIND_SUPER_ADMIN, "audit-superadmin"),
        AuditPersona(
            "kunde", KIND_CUSTOMER, f"audit-kunde@{AUDIT_EMAIL_DOMAIN}", link_orgs=("audit-org-a",)
        ),
    )
}
USER_PERSONAS: tuple[AuditPersona, ...] = tuple(p for p in PERSONAS.values() if p.kind == KIND_USER)
SUPER_ADMIN_PERSONA: AuditPersona = PERSONAS["super-admin"]
CUSTOMER_PERSONA: AuditPersona = PERSONAS["kunde"]


def is_reserved_audit_slug(slug: str | None) -> bool:
    """Return True for slugs reserved for audit organizations (prefix ``audit-``)."""
    return bool(slug) and str(slug).lower().startswith(AUDIT_SLUG_PREFIX)


def is_audit_login_identity(
    username: str | None, org_slug: str | None = None, *, customer: bool = False
) -> bool:
    """Return True if a password login targets an audit account (always refused).

    Audit accounts are reachable only through broker tokens. This covers every
    account in an audit org (personas and anything created there later), the
    audit super admin and the audit customer account.

    Args:
        username: Username or e-mail given at login.
        org_slug: Organization slug of an org-scoped login.
        customer: True for the customer-portal login.
    """
    if org_slug is not None:
        return is_reserved_audit_slug(org_slug)
    name = (username or "").strip().lower()
    if customer:
        return name == CUSTOMER_PERSONA.email
    return name in (SUPER_ADMIN_PERSONA.username, SUPER_ADMIN_PERSONA.email)
