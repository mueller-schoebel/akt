"""Service for atomically bootstrapping a new organization.

See ``organization_deletion_service.py`` for the delete/restore/retention
half of the organization lifecycle.
"""

import uuid
from typing import cast

from babel.numbers import list_currencies
from sqlalchemy.exc import IntegrityError

from app import db
from app.core.shared.db.org_engine import drop_org_schema
from app.core.shared.db.org_migrations import apply_org_migrations
from app.core.shared.exceptions import (
    AlreadyExistsError,
    NotFoundError,
    ValidationError,
)
from app.core.shared.utils.user_validation import validate_username
from app.features.audit_broker.domain.audit_personas import is_reserved_audit_slug
from app.features.membership.auth.domain.user_model import User
from app.features.membership.auth.domain.user_service import UserService
from app.features.membership.organization.domain.organization_model import (
    Organization,
)


class OrganizationService:
    """Service class for organization lifecycle operations."""

    @staticmethod
    def create_organization(
        name: str,
        slug: str,
        admin_username: str,
        admin_email: str,
        admin_password: str,
        allow_reserved_slug: bool = False,
    ) -> tuple[Organization, User]:
        """Atomically create a new organization, its schema, and its first admin.

        Args:
            name: Display name of the new organization.
            slug: Public, URL-safe, globally-unique slug used to scope login
                to this organization.
            admin_username: Username for the org's first Org Admin.
            admin_email: Email for the org's first Org Admin.
            admin_password: Password for the org's first Org Admin.
            allow_reserved_slug: Only ``flask audit-accounts provision`` passes
                True; every other caller is refused ``audit-*`` slugs (AT-310).

        Returns:
            A tuple of the created (Organization, User).

        Raises:
            ValidationError: ``organization.slug_reserved`` for an ``audit-*``
                slug without ``allow_reserved_slug`` (AT-310).
            AlreadyExistsError: If `slug` is already taken by another
                organization — either caught by the pre-check, or (if two
                requests race past it for the same slug) by the DB's
                unique constraint on `slug` at ``flush()``, converted here
                the same way ``UserService.create_user`` handles a raced
                username/email. Same error_code either way
                (``"organization.slug_exists"``), since it's the same
                user-facing failure regardless of which check caught it.
            Exception: Any exception from schema provisioning or admin-user
                creation rolls back the (still-uncommitted, merely flushed)
                Organization row too — an organization row is never left
                committed without a working schema and an admin, since
                ``apply_org_migrations`` runs, and the admin user is
                created, strictly before the final ``db.session.commit()``.
                Schema provisioning happens BEFORE the admin user is created
                specifically so that a failure there (unlike a failure
                creating the admin) can never leave a *usable-looking*
                Organization+User pair behind with no schema to back it —
                ``apply_org_migrations`` uses a wholly separate
                Engine/connection from ``db.session``, so it never commits
                the flushed Organization row itself. This is still not
                perfectly atomic end-to-end: if ``apply_org_migrations``
                (or, later, admin creation) fails, an inert ``org_<uuid>``
                Postgres schema can be left behind with no corresponding
                Organization row to reference it — but that is a harmless,
                orphaned resource, not a broken-but-reachable organization.
        """
        if is_reserved_audit_slug(slug) and not allow_reserved_slug:
            raise ValidationError(f"Organization slug '{slug}' is reserved", error_code="organization.slug_reserved")
        if Organization.query.filter_by(slug=slug).first():
            raise AlreadyExistsError(f"Organization slug '{slug}' already exists", error_code="organization.slug_exists")

        # Validate the first admin before anything is written: the org schema is
        # created outside this session and would survive a later rollback.
        admin_username = validate_username(admin_username or "")
        User.validate_email_format(admin_email)
        organization = Organization(name=name, slug=slug)
        db.session.add(organization)
        try:
            db.session.flush()  # Assigns organization.id without committing yet
        except IntegrityError as e:
            db.session.rollback()
            raise AlreadyExistsError(f"Organization slug '{slug}' already exists", error_code="organization.slug_exists") from e

        try:
            apply_org_migrations(organization.id)
            admin = UserService.create_user(
                username=admin_username,
                email=admin_email,
                password=admin_password,
                organization_id=organization.id,
                role="admin",
            )
        except Exception:
            db.session.rollback()
            drop_org_schema(organization.id)
            raise

        db.session.commit()

        return organization, admin

    @staticmethod
    def is_slug_available(slug: str) -> bool:
        """Check whether `slug` is free to use for a new organization.

        A best-effort, point-in-time check for the create-organization
        form's live feedback — `create_organization` still re-checks and
        enforces uniqueness itself, since a slug can be taken by another
        request between this check and the actual submit.

        Args:
            slug: The candidate slug to check.

        Returns:
            True if no organization (active or soft-deleted) currently
            uses this slug.
        """
        if is_reserved_audit_slug(slug):
            return False
        return Organization.query.filter_by(slug=slug).first() is None

    @staticmethod
    def list_organizations() -> list[Organization]:
        """Return every organization, active and soft-deleted, newest first.

        Returns:
            All Organization rows ordered by created_at descending.
        """
        return cast(
            "list[Organization]",
            Organization.query.order_by(Organization.created_at.desc()).all(),
        )

    @staticmethod
    def set_pwa_enabled(organization_id: uuid.UUID, enabled: bool) -> tuple[Organization, bool]:
        """Enable or disable the customer-facing PWA for one organization (HAP-49).

        Args:
            organization_id: The organization's UUID.
            enabled: The new `pwa_enabled` value.

        Returns:
            tuple[Organization, bool]: The updated Organization and the flag's
            value before this call. The previous value exists only for the
            super-admin audit (``audit.super_admin_org_action`` with
            ``set_pwa_enabled``, #1076): reading it here, in the same session
            as the write, is the only way to log it without an extra query.

        Raises:
            NotFoundError: If no organization with this id exists.
        """
        organization = db.session.get(Organization, organization_id)
        if organization is None:
            raise NotFoundError("Organization not found", error_code="organization.not_found")

        previous = bool(organization.pwa_enabled)
        organization.pwa_enabled = enabled
        db.session.commit()
        return organization, previous

    @staticmethod
    def set_currency(organization_id: uuid.UUID, currency: str) -> Organization:
        """Set the ISO 4217 currency code used to label an organization's monetary amounts (AT-200).

        No conversion is ever performed — this only changes how existing
        stored amounts are labeled/formatted, never their numeric value.

        Args:
            organization_id: The organization's UUID.
            currency: A 3-letter ISO 4217 currency code (case-insensitive).

        Returns:
            The updated Organization.

        Raises:
            NotFoundError: If no organization with this id exists.
            ValidationError: If `currency` is not a recognized ISO 4217 code.
        """
        organization = db.session.get(Organization, organization_id)
        if organization is None:
            raise NotFoundError("Organization not found", error_code="organization.not_found")

        normalized = currency.strip().upper()
        if normalized not in list_currencies():
            raise ValidationError(f"'{currency}' is not a recognized ISO 4217 currency code", error_code="organization.invalid_currency")  # noqa: TRY003

        organization.currency = normalized
        db.session.commit()
        return organization
