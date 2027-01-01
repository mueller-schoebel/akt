"""Organization model for multi-tenant organization management."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import Index, Uuid, text

from app import Base, db


class Organization(Base):
    """Organization model representing a tenant in the multi-org system.

    Each organization owns a dedicated Postgres schema (``org_<id>``) that
    holds all of its business data (items, customers, donators, draws,
    etc.). See ``Docs/documentation/specs/platform/multi-org/multi-org-db-model.md`` for the
    full hybrid DB model design.

    Attributes:
        id: UUID primary key; also used to derive the org's Postgres schema name.
        name: Display name of the organization.
        slug: Public, URL-safe, globally-unique identifier used to scope
            login to a single organization (usernames/emails are only
            unique per-org, not globally) — distinct from ``id``, which
            stays the internal schema-name source.
        created_at: Timestamp when the organization was created.
        deleted_at: Soft-delete timestamp; NULL means active. Hard-deleted 30 days
            after this is set (see the APScheduler job in app/core/shared/jobs/org_retention.py).
        is_demo: True for the single, singleton demo organization (AT-152).
            Enforced at the database level by ``ix_one_active_demo_org``, a
            partial unique index scoped to ``is_demo = true AND deleted_at
            IS NULL`` — see ``Docs/documentation/specs/platform/demo-org.md`` §2.
        pwa_enabled: Whether the customer-facing PWA (``App/CustomerPWA``) is
            reachable for this organization (HAP-49). Defaults to False
            (opt-in rollout) — set by a Super-Admin per org. Enforced in
            ``resolve_public_org``, through which every slug-addressed
            PWA/customer-portal endpoint resolves its organization, except
            a customer's deletion of their own data.
        currency: ISO 4217 currency code used to label this organization's
            monetary amounts (AT-200). Defaults to "EUR". No conversion is
            ever performed — this only changes display/label, never a
            stored numeric value. Set by the org's own admin via
            ``PUT /api/organizations/me/currency``.
        customer_retention_months: Months after the end of a customer's last
            season until their personal data is anonymized (AT-208). NULL
            uses the platform default, 0 means never.
        donor_retention_months: Same, for donors (AT-208).
    """

    __tablename__ = "organizations"
    __table_args__ = (
        Index(
            "ix_one_active_demo_org",
            "is_demo",
            unique=True,
            postgresql_where=text("is_demo = true AND deleted_at IS NULL"),
        ),
    )

    id = db.Column(Uuid, primary_key=True, default=uuid.uuid4)
    name = db.Column(db.String(200), nullable=False)
    slug = db.Column(db.String(200), unique=True, nullable=False, index=True)
    created_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(UTC)
    )
    deleted_at = db.Column(
        db.DateTime,
        nullable=True,
        default=None,
        comment="Soft-delete timestamp; NULL means active. Hard-deleted 30 days after this is set (see the APScheduler job in app/core/shared/jobs/org_retention.py).",
    )
    is_demo = db.Column(
        db.Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
        comment="True for the single, singleton demo organization (AT-152). Never set by the Super-Admin create-org flow.",
    )
    pwa_enabled = db.Column(
        db.Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
        comment="Whether the customer-facing PWA is reachable for this organization (HAP-49). Opt-in, set by a Super-Admin per org.",
    )
    currency = db.Column(
        db.String(3),
        nullable=False,
        default="EUR",
        server_default=text("'EUR'"),
        comment="ISO 4217 currency code used to label monetary amounts for this org.",
    )
    customer_retention_months = db.Column(
        db.Integer,
        nullable=True,
        comment="Months after season end until customer data is anonymized (AT-208). NULL = platform default, 0 = never.",
    )
    donor_retention_months = db.Column(
        db.Integer,
        nullable=True,
        comment="Months after season end until donor data is anonymized (AT-208). NULL = platform default, 0 = never.",
    )

    @property
    def schema_name(self) -> str:
        """Return the Postgres schema name derived from this organization's id."""
        return f"org_{str(self.id).replace('-', '_')}"

    @classmethod
    def get_or_create_default(cls) -> "Organization":
        """Get the first organization, creating a default one if none exists.

        Used by dev/test seeding paths (``seed_default_admin``, ``flask
        seed``, the ``/api/auth/register`` endpoint) that need an
        organization to attach a ``User`` to before AT-149's proper
        ``create_organization`` bootstrapping service (see Plan B) exists.
        """
        org: Organization | None = cls.query.first()
        if org is None:
            # pwa_enabled=True: this is the seeded dev/test/E2E org, meant
            # to work out of the box — HAP-49's opt-in default shouldn't
            # apply to it any more than it does to the real demo org (see
            # DemoOrgService.get_or_create_demo_org).
            org = cls(name="Default Organization", slug="default", pwa_enabled=True)
            db.session.add(org)
            db.session.commit()
        return org

    def to_dict(self) -> dict:
        """Convert organization to dictionary.

        ``created_at``/``deleted_at`` are stored as naive ``DateTime``
        columns but always populated with UTC values (``datetime.now(UTC)``)
        — Postgres round-trips them back without tzinfo. Explicitly
        attaching ``UTC`` before serializing ensures the ISO string carries
        a ``+00:00`` offset, so a JS ``new Date(...)`` on the frontend
        parses it as UTC rather than misinterpreting the offset-less string
        as local time (a real bug found during AT-152's review, affecting
        every consumer of these fields, e.g. the org list's soft-delete
        restore-expiry countdown).
        """
        return {
            "id": str(self.id),
            "name": self.name,
            "slug": self.slug,
            "created_at": self.created_at.replace(tzinfo=UTC).isoformat()
            if self.created_at
            else None,
            "deleted_at": self.deleted_at.replace(tzinfo=UTC).isoformat()
            if self.deleted_at
            else None,
            "is_demo": self.is_demo,
            "pwa_enabled": self.pwa_enabled,
            "currency": self.currency,
        }

    def __repr__(self):
        """Return string representation of organization."""
        return f"<Organization {self.name}>"
